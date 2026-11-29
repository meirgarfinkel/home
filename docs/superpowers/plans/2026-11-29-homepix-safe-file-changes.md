# homepix safe file changes (imports, slice 1) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Every change HomePix makes to files is journaled, crash-safe, undoable, never overwrites and sends
deletions to the system Trash; tried by the owner through Delete in the viewer's ☰ menu and Undo in the ☰
menu's status.

**Architecture:** Port the old homepix's `safefs.py`, `trash.py` and `fileops.py` (journal in `ops` /
`op_steps`, two-phase moves, `recover()`, undo/redo) into `apps/homepix/server/homepix_server/`, adapted to
the new index (items keyed by library and relative path; no faces, no metadata steps, no Mac). A `Changes`
service runs one operation at a time on its own thread and holds the indexer off meanwhile. Routes for delete,
the last operation, undo and redo; the page adds Delete and Undo.

**Tech Stack:** Python 3.13, FastAPI, SQLite (the index), React 19 + the design system, Vitest, Playwright.

**Spec:** `docs/superpowers/specs/2026-11-29-phase3-imports-design.md` (slice 1, points 1–5, and the slice 1
note: Delete in the viewer's ☰ menu, Undo in the ☰ menu's status). Old code to port:
`~/dev/homepix/homepix/core/{fileops,trash,safefs}.py`, old tests `~/dev/homepix/tests/test_fileops.py`.

## Global Constraints

- **A file is never lost** (PIX-G3): delete goes to the system Trash; moves never overwrite; every change is
  journaled, undoable, and recoverable after a crash.
- **The index never drifts from the disk** (PIX-G4): the index changes in the same transaction that marks a
  step finished.
- Nothing is ever overwritten: a taken name gets `_1`, `_2`, … (old `safefs.free_name`).
- **One change to files at a time** (PIX-4.6); stopping the server waits for the change under way.
- Trash: freedesktop.org on Linux (home Trash, or the drive's own `.Trash-<uid>` / `.Trash/<uid>` at its top on
  another drive, never copied across drives); the Recycle Bin on Windows (`$R`/`$I` files). No Mac.
- **Tests never touch the owner's real Trash or photos**: every test and the e2e server set `XDG_DATA_HOME`
  (and on Windows the Recycle Bin root) to a temporary folder; synthetic files only.
- No hover tooltips (PIX-G6). SPDX headers: `AGPL-3.0-or-later` in `apps/`.
- The old app's files (`homepix.db`, `settings.json`) are never written.

## Review Focus

1. A file renamed, moved or deleted outside HomePix between planning and running: that step is skipped with
   a reason, the rest goes on, nothing crashes (Task 2 test `test_a_file_gone_since_planning_is_skipped`).
2. Delete of a photo whose drive is unplugged: refused with "This photo's drive is unplugged.", nothing
   journaled (Task 5 test `test_delete_on_an_unplugged_drive_says_so`).
3. A library on another drive (a different mount): the file goes to that drive's own Trash, never copied to
   the home one (Task 1 test `test_a_file_on_another_drive_goes_to_that_drives_trash`).
4. Undo after the file's folder was removed meanwhile: the folder is made again and the file comes back
   (Task 2 test `test_undo_remakes_a_folder_that_was_removed`).
5. The indexer running a pass while a change is under way: it waits; no row is lost or doubled (Task 4 test
   `test_the_indexer_waits_for_a_change`).

---

### Task 1: The safe filesystem and the Trash

**Files:**
- Create: `apps/homepix/server/homepix_server/safefs.py` (from old `safefs.py`)
- Create: `apps/homepix/server/homepix_server/trash.py` (from old `trash.py`, without the Mac part)
- Test: `apps/homepix/server/tests/test_trash.py`

**Interfaces:**
- Produces: `safefs.rename_noreplace(src, dst) -> None` (raises `FileExistsError`, never replaces),
  `safefs.copy_file(src, dst, partial) -> None`, `safefs.move_file(src, dst, partial) -> None` (across
  drives: copy to `partial`, check, rename, remove the source), `safefs.free_name(folder, name, taken=()) ->
  str`, `safefs.path_key(path) -> str`; `trash.reserve(path) -> str` (the name it will have in the Trash),
  `trash.unreserve(trashed) -> None`, `trash.send(path, reserved) -> str`, `trash.restore(trashed, dst) ->
  None`, `trash.TrashError(OSError)`.

- [ ] **Step 1: Port the tests** `test_safefs_never_replaces`, `test_trash_goes_to_the_desktop_trash_and_restores_with_everything`, `test_two_photos_with_the_same_name_in_the_trash`, `test_recycle_bin_records_say_where_a_file_came_from`, `test_windows_lists_and_restores_what_goes_to_the_recycle_bin`, `test_a_file_left_in_the_trash_doesnt_block_trashing_one_of_its_name` from the old `test_fileops.py` (their Trash parts), each with `monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))`, plus:

```python
def test_a_file_on_another_drive_goes_to_that_drives_trash(tmp_path, monkeypatch):
    # a fake mount point: trash._mount_point says the drive's top is tmp_path / "drive"
    ...
    reserved = trash.reserve(photo)
    assert Path(trash.send(photo, reserved)).is_relative_to(tmp_path / "drive" / f".Trash-{os.getuid()}")
    assert not any((tmp_path / "share" / "Trash").rglob("*.jpg"))
```

- [ ] **Step 2: Run them** — `uv run pytest -q apps/homepix/server/tests/test_trash.py` — Expected: FAIL (no module).
- [ ] **Step 3: Port the two modules** (drop `mac()` / `_mac_trash` and their branches; keep the module docstrings, updated).
- [ ] **Step 4: Run them** — Expected: PASS.
- [ ] **Step 5: Commit** `feat(homepix): the safe filesystem and the system Trash, from the old homepix`.

### Task 2: The journal: moves, copies, Trash, undo and redo

**Files:**
- Create: `apps/homepix/server/homepix_server/fileops.py` (from old `fileops.py`: journal, plans, `_Op`,
  `recover`, `inverse`, `undo`, `redo`; without faces, metadata, snapshots of the old schema, pattern names)
- Modify: `apps/homepix/server/homepix_server/db.py` (the `ops` and `op_steps` tables in `SCHEMA` and a
  migration for an existing index; `Index.tx()` made public for fileops; `Index.item_at(library_id, rel_path)
  -> ItemRef | None`; `Index.row(item_id) -> ItemRow` and `Index.put_row(library_id, row) -> int`)
- Test: `apps/homepix/server/tests/test_fileops.py`

**Interfaces:**
- Consumes: Task 1's `safefs` and `trash`.
- Produces:
  - Paths in steps are absolute; `fileops` finds an item by `(library, rel_path)` through
    `drives.locate` of each library (an absolute path outside every library is a plain file: moved but not
    indexed).
  - `plan_moves(pairs: list[tuple[str, str]]) -> list[dict]`, `plan_into(paths, folder, action: "move" |
    "copy") -> list[dict]`, `plan_trash(paths) -> list[dict]`.
  - `run(index: Index, kind: str, summary: str, steps: list[dict], should_stop=None) -> Result` (`Result.op_id`,
    `.finished`, `.skipped: list[tuple[str, str]]`, `.stopped`).
  - `recover(index) -> list[str]` (what it finished or left), `can_undo(index) -> dict | None` (`{"id",
    "summary"}`), `can_redo(index) -> dict | None`, `undo(index) -> Result | None`, `redo(index) -> Result |
    None`.
  - A trashed item's row is kept in its step's `before` (all `ItemRow` fields plus `library_id`) and put back
    by restore, so undo brings it back to the timeline without reading the file again (its thumbnails and
    previews are still there, kept by fingerprint).
  - Op states: `running`, `done`, `interrupted`, `undone`; step `done`: 0 planned, 1 under way, 2 finished,
    3 skipped.

- [ ] **Step 1: Port the tests** `test_a_name_wanted_by_one_file_and_held_by_another_that_moves_on`, `test_two_files_swap_names`, `test_a_chain_of_five`, `test_a_taken_name_gets_a_number_and_nothing_is_replaced`, `test_two_files_wanting_the_same_name`, `test_a_name_taken_after_planning`, `test_copy_keeps_the_original_and_indexes_the_copy`, `test_undo_redo_and_new_work_clears_redo`, `test_undo_skips_a_file_moved_away_since`, `test_stopping_partway_keeps_what_was_done_and_undo_takes_it_back`, `test_killed_partway_loses_nothing` (a subprocess killed mid-run, then `recover`), `test_a_move_to_another_drive_copies_checks_and_removes`, `test_a_move_onto_a_name_the_index_still_holds`, `test_a_move_that_cant_finish_is_never_left_hidden`, `test_an_unexpected_error_skips_that_file_only`, `test_a_copy_that_fails_partway_leaves_nothing_hidden`, `test_indexing_afterwards_has_nothing_to_do` (a real `Indexer.run_pass` after the changes changes nothing), adapted to a synthetic library indexed by the new `Indexer`, plus:

```python
def test_trash_then_undo_puts_the_item_back_without_reading_it(lib, index, monkeypatch):
    item = index.item_at(lib.id, "2024/IMG_1.jpg")
    fileops.run(index, "trash", "Deleted IMG_1.jpg", fileops.plan_trash([str(lib.root / "2024/IMG_1.jpg")]))
    assert index.item_at(lib.id, "2024/IMG_1.jpg") is None and not (lib.root / "2024/IMG_1.jpg").exists()
    monkeypatch.setattr("homepix_server.media.photos.load_photo", boom)  # undo never decodes
    fileops.undo(index)
    back = index.item_at(lib.id, "2024/IMG_1.jpg")
    assert back.fingerprint == item.fingerprint and (lib.root / "2024/IMG_1.jpg").is_file()


def test_a_file_gone_since_planning_is_skipped(lib, index):
    steps = fileops.plan_trash([a, b])
    os.remove(a)  # outside HomePix
    result = fileops.run(index, "trash", "Deleted 2 photos", steps)
    assert result.finished == 1 and result.skipped[0][0] == a


def test_undo_remakes_a_folder_that_was_removed(lib, index):
    fileops.run(index, "trash", "…", fileops.plan_trash([str(lib.root / "Trip/IMG_9.jpg")]))
    (lib.root / "Trip").rmdir()
    fileops.undo(index)
    assert (lib.root / "Trip/IMG_9.jpg").is_file()
```

- [ ] **Step 2: Run them** — `uv run pytest -q apps/homepix/server/tests/test_fileops.py` — Expected: FAIL.
- [ ] **Step 3: Port `fileops.py`** and the `db.py` additions. The month list cache is cleared by every
  transaction (as `_tx` does now).
- [ ] **Step 4: Run them** — Expected: PASS; then the whole server suite `uv run pytest -q`.
- [ ] **Step 5: Commit** `feat(homepix): journaled file changes with undo, redo and crash recovery`.

### Task 3: What travels with a photo

**Files:**
- Modify: `apps/homepix/server/homepix_server/fileops.py` (`with_companions(index, paths) -> list[str]`: a
  Live Photo's movie (the item's `movie_rel_path`) and sidecars (`.aae`, `.xmp`, `.json` by the scanner's own
  rules, `media/scan.py`) added to a plan's paths)
- Test: `apps/homepix/server/tests/test_fileops.py`

**Interfaces:**
- Consumes: Task 2's plans; `media/scan.py`'s sidecar matching.
- Produces: `with_companions(index, paths: list[str]) -> list[str]`.

- [ ] **Step 1: Port the tests** `test_trash_takes_the_sidecars_and_undo_brings_them_back`, `test_a_sidecar_named_by_the_stem_stays_with_another_file_of_that_name`, `test_copy_takes_the_sidecars`, plus `test_trash_takes_a_live_photos_movie_and_undo_brings_it_back` (a HEIC + MOV Live Photo item: both go, both come back, still one item).
- [ ] **Step 2: Run them** — Expected: FAIL.
- [ ] **Step 3: Implement `with_companions`.**
- [ ] **Step 4: Run them** — Expected: PASS.
- [ ] **Step 5: Commit** `feat(homepix): a photo's movie and sidecars travel with it`.

### Task 4: One change at a time

**Files:**
- Create: `apps/homepix/server/homepix_server/changes.py`
- Modify: `apps/homepix/server/homepix_server/indexer.py` (each batch and each removal waits while a change runs)
- Modify: `apps/homepix/server/homepix_server/app.py` (lifespan: `recover()` before the indexer starts;
  `Changes.stop()` on shutdown, waiting for the change under way)
- Test: `apps/homepix/server/tests/test_changes.py`

**Interfaces:**
- Consumes: Task 2's `run`, `undo`, `redo`, `recover`.
- Produces: `Changes(index)` with `submit(kind: str, summary: str, plan: Callable[[], list[dict]]) -> int`
  (a ticket; the plan is made when its turn comes, so it sees the files as they are then), `undo() -> int`,
  `redo() -> int`, `busy() -> bool`, `last() -> dict | None` (`{"summary", "state", "canUndo", "canRedo"}`;
  state `waiting` / `running` / `done` / `interrupted` / `undone`), `wait(ticket, timeout) -> None`, `stop()`;
  `Changes.held` — a lock the indexer takes around each batch.

- [ ] **Step 1: Write the tests**

```python
def test_two_changes_asked_at_once_run_one_after_the_other(...):   # the second starts when the first ends
def test_a_change_asked_while_one_runs_isnt_lost(...):              # its state is "waiting", then done
def test_the_indexer_waits_for_a_change(...):                       # a pass started mid-change: no row lost or doubled
def test_stopping_waits_for_the_change_under_way(...):              # stop() returns after the op is done
def test_a_crash_partway_is_recovered_at_start(...):                # an op left "running" → recovered before indexing
```

- [ ] **Step 2: Run them** — `uv run pytest -q apps/homepix/server/tests/test_changes.py` — Expected: FAIL.
- [ ] **Step 3: Implement `changes.py`** (one worker thread and a queue) and the indexer/app wiring.
- [ ] **Step 4: Run them** — Expected: PASS; then `uv run pytest -q`.
- [ ] **Step 5: Commit** `feat(homepix): one change to files at a time, the indexer held off meanwhile`.

### Task 5: Delete, the last change, undo and redo (server)

**Files:**
- Modify: `apps/homepix/server/homepix_server/app.py` (a `_changes(api, index, changes)` group)
- Test: `apps/homepix/server/tests/test_changes_api.py`

**Interfaces:**
- Consumes: Task 4's `Changes`; Task 3's `with_companions`.
- Produces:
  - `POST /api/item/{id}/delete` → `{"ok": true}` (queued; the item and its companions to the Trash; summary
    `Deleted <file name>`); unplugged → 409 `This photo's drive is unplugged.`; unknown → 404.
  - `GET /api/changes/last` → `{"summary", "state", "canUndo", "canRedo"}` or `null`.
  - `POST /api/changes/undo`, `POST /api/changes/redo` → `{"ok": true}`, or 409 `Nothing to undo.` /
    `Nothing to redo.`.
  - Allowed to everyone the gatekeeper lets in (ADR 0015: one shared library, the same changes from any
    device); POSTs need the Origin check, as today.

- [ ] **Step 1: Write the tests** `test_delete_sends_the_photo_to_the_trash_and_out_of_the_timeline`, `test_delete_on_an_unplugged_drive_says_so`, `test_undo_brings_it_back_to_the_same_month`, `test_redo_deletes_it_again`, `test_last_says_what_was_done_and_what_can_be_undone`, `test_a_tailnet_visitor_can_delete_and_undo`, `test_a_delete_without_the_right_origin_is_refused`.
- [ ] **Step 2: Run them** — Expected: FAIL.
- [ ] **Step 3: Implement the routes.**
- [ ] **Step 4: Run them** — Expected: PASS; then `uv run pytest -q`.
- [ ] **Step 5: Commit** `feat(homepix): delete to the Trash, with undo and redo`.

### Task 6: Delete and Undo on the page

**Files:**
- Modify: `apps/homepix/web/src/api.ts` (`deleteItem(id)`, `lastChange()`, `undoChange()`, `redoChange()`,
  type `LastChange`)
- Modify: `apps/homepix/web/src/viewer/ViewerChrome.tsx` (the computer's ☰: **Delete**, last, for everyone)
- Modify: `apps/homepix/web/src/viewer/Viewer.tsx` (after Delete, the next photo shows (or the previous at
  the end; the viewer closes if it was the only one); the timeline refetches)
- Modify: `apps/homepix/web/src/timeline/AppMenu.tsx` (the status: the last change's summary as visible text, e.g.
  "Deleted IMG_1.jpg", with **Undo** (and **Redo** after an undo); polled while the menu is open)
- Modify: `apps/homepix/web/src/timeline/useTimeline.ts` (`refresh()` after a change: months and the shown
  months again)
- Test: `apps/homepix/web/test/changes.test.tsx`

**Interfaces:**
- Consumes: Task 5's routes.
- Produces: `useTimeline().refresh(): void`.

- [ ] **Step 1: Write the tests** `the viewer's menu has Delete, for the owner and a visitor`, `Delete moves on to the next photo and the timeline loses it`, `Delete on the last photo shows the one before`, `the menu's status says what was deleted, with Undo`, `Undo brings the photo back to the timeline`, `no tooltips` (no `title` attributes).
- [ ] **Step 2: Run them** — `timeout 250 pnpm exec vitest run test/changes.test.tsx` (in `apps/homepix/web`) — Expected: FAIL.
- [ ] **Step 3: Implement** (the phone's viewer has no ☰ by the owner's design: Delete on the phone comes later; noted in TODO).
- [ ] **Step 4: Run them** — Expected: PASS; then the page suite and `pnpm typecheck`.
- [ ] **Step 5: Commit** `feat(homepix): Delete in the viewer, Undo in the menu`.

### Task 7: In a real browser, and the docs

**Files:**
- Modify: `apps/homepix/server/tests/serve_for_e2e.py` (`XDG_DATA_HOME` set to the e2e folder, so its Trash
  is never the owner's)
- Create: `apps/homepix/web/e2e/changes.spec.ts`
- Modify: `CLAUDE.md`, `docs/ARCHITECTURE.md`, `docs/apps/homepix/REQUIREMENTS.md` (built: PIX-G3's Trash and
  journal, PIX-4.4's delete, PIX-4.6), `docs/ROADMAP.md`, `docs/TODO.md`, `docs/SESSION-LOG.md`

- [ ] **Step 1: Write** `e2e/changes.spec.ts`: Delete in the viewer → the next photo shows, the file is in the
  e2e Trash folder, the tile is gone from the timeline; the menu says "Deleted …" with Undo; Undo → the file is
  back where it was and the tile is back.
- [ ] **Step 2: Run** `E2E_SKIP_BUILD=1 timeout 800 pnpm exec playwright test` (after `pnpm exec vite build
  --bypass-lock` while the owner's `vite build --watch` runs) — Expected: all pass.
- [ ] **Step 3: Update the docs** (what's built, where; the TODO: Delete on the phone; the session log).
- [ ] **Step 4: Commit** `docs: safe file changes (imports slice 1)`.
