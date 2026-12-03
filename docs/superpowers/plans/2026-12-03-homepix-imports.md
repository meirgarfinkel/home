# HomePix Imports (slice 3) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Imports from a folder another app fills: set up in Settings, checked by themselves, brought into the
library as one undoable change, indexed at once; the old homepix's import rules and memory carried over.

**Architecture:** Imports and what they've dealt with live in the index (version 4). `incoming.py` (ported
from the old `autoimport.py`) finds what's new in a Comes from folder and plans the steps; `importer.py` is a
thread that checks every minute/hour and hands each batch to the existing `Changes` queue, which runs it
through `fileops` and indexes what came in before the change counts as done. The journal stops depending on
mount points first (the TODO's fix), since imports move files between drives.

**Tech Stack:** Python 3.13, FastAPI, SQLite; React + Vite, `@home/design`; pytest, Vitest, Playwright.

**Spec:** `docs/superpowers/specs/2026-11-29-phase3-imports-design.md`, "Slice 3: import automations" (points
9–15 and 13a, 13b) and "The design"; requirements PIX-9.1–9.12 in `docs/apps/homepix/REQUIREMENTS.md`.
Reference implementation: `~/dev/homepix/homepix/core/autoimport.py`, `organize.py` (`_destination`,
`_numbered_base`) and `tests/test_autoimport.py` (read only; never change the old repo).

## Global Constraints

- Anti-goals, verbatim: "a file lost or overwritten, ever; the index disagreeing with the disk; anything on the
  tailnet able to write outside a paired phone's own folder; an import acting on a folder the owner didn't set
  up; hover tooltips; Claude looking at the owner's real photos (synthetic libraries only)."
- Every file change goes through `fileops.run` (journaled, never overwrites; names get `_1`, `_2`).
- A file is taken once unchanged for **120 s** (`SETTLE`); a time later than now doesn't hold it back. Ignored:
  names starting with `.`, and `*.part`, `*.partial`, `*.tmp`, `*.crdownload`, `~$*` (case-insensitive).
- Checked at start; Comes from folders listed every **60 s** (names and stat only, no reading), checked when the
  listing changed; fully every **3600 s**; Check now.
- Tidy naming: `<library root>/<year>/<%Y_%m_%d_%H_%M_%S><ext>`; no real date → `<library root>/Unsorted/`
  keeping its name. Off by default. Empty that folder after importing: on by default. Ask first: off.
- Add and Choose… (folder windows) are the computer's only (`owner_only`); Pause, Check now, Remove, Review,
  Undo work from anywhere (spec 8a).
- The old homepix's files (`homepix.db`, `settings.json`) are only ever read (open SQLite read-only:
  `file:...?mode=ro` with `uri=True`).
- Words in the UI: "Comes from", "Goes into", "Rename and organize into year folders", "Empty that folder after
  importing", "Ask me before importing", "Pause", "Check now". No hover tooltips.

## Review Focus

1. A file still being written (size or time changing within 120 s, or a part-file renamed at the end) is never
   taken half-copied. Test in Task 4.
2. A Comes from or Goes into folder on an unplugged drive: nothing moves, nothing is forgotten or marked seen,
   the import's line says why. Test in Task 5.
3. An undone import's files left in Comes from are not imported again at the next check (they weren't
   wanted), but a new file with other content is. Test in Task 5.
4. Two files with the same name in different subfolders of Comes from, or a name already in Goes into: neither
   overwrites (`_1`), and a Live Photo pair keeps one shared stem. Test in Task 4.
5. A crash or stop partway through a batch: what finished is remembered as seen, the rest is tried again next
   time and nothing is lost. Test in Task 5.

---

### Task 1: The journal survives a drive coming back at another place

**Files:**
- Modify: `apps/homepix/server/homepix_server/db.py` (journal columns, version 4 begins here), `fileops.py`
  (`_journal`, `inverse`, `recover`)
- Test: `apps/homepix/server/tests/test_fileops.py`

**Interfaces:**
- Produces: `op_steps.src_ref`, `op_steps.dst_ref` (TEXT, JSON `[drive_id, rel_path]` or NULL);
  `fileops.where_now(path: str | None, ref: str | None) -> str | None` (the path today: `drives.locate` of the
  ref's drive joined with its rel path when the drive is found, else `path`).

- [ ] **Step 1: Write the failing test** `test_undo_after_the_drive_comes_back_elsewhere`: move a file inside a
  synthetic library on a fake drive, then monkeypatch `drives.locate` (and the library's root) so the drive is
  at a new mount point, move the folder there on disk, Undo; assert the file is back at its original name under
  the new mount point and `fileops.can_undo` is None afterwards.
- [ ] **Step 2: Run it** — `uv run pytest -q apps/homepix/server/tests/test_fileops.py -k elsewhere`. Expected:
  FAIL (the step is skipped: source missing).
- [ ] **Step 3: Implement.** Schema: `ALTER TABLE op_steps ADD COLUMN src_ref TEXT; ... dst_ref TEXT` as part
  of the version-4 script `IMPORTS` (Task 2 adds to the same script; `VERSION = 4`, migrations 0/1/2/3 each end
  with it). `_journal` stores each step's refs from `drives.identify(parent)` (cached per parent folder for the
  operation; NULL when identify raises). `inverse`, `recover` and the step runner read paths through
  `where_now(path, ref)`; steps they write carry refs too.
- [ ] **Step 4: Run** `uv run pytest -q`. Expected: all pass (migration test asserts VERSION == 4).
- [ ] **Step 5: Commit** `homepix: Undo finds files on a drive that came back at another place`; remove that
  line from `docs/TODO.md` ("Before imports (slice 3): journal paths are absolute…").

### Task 2: Imports in the index

**Files:**
- Modify: `apps/homepix/server/homepix_server/db.py`
- Test: `apps/homepix/server/tests/test_db.py`

**Interfaces:**
- Produces (in `IMPORTS`):
  - `imports(id INTEGER PK, name TEXT, from_drive TEXT, from_rel TEXT, from_label TEXT, into_lib INTEGER
    REFERENCES libraries ON DELETE CASCADE, into_rel TEXT, tidy INT DEFAULT 0, empty_after INT DEFAULT 1,
    ask_first INT DEFAULT 0, paused INT DEFAULT 0, checked TEXT, imported TEXT, imported_count INT,
    waiting TEXT)`
  - `import_seen(id INTEGER PK, import_id INTEGER REFERENCES imports ON DELETE SET NULL, rel_path TEXT, size
    INT, mtime REAL, sha256 TEXT NOT NULL, op_id INTEGER, item_id INTEGER, seen TEXT, UNIQUE(import_id,
    rel_path))`, index on `sha256`
  - `items.sha256 TEXT` (NULL until first needed; a re-read row gets NULL)
  - `@dataclass(frozen=True) class ImportRow` with those `imports` columns; `Index.imports() ->
    list[ImportRow]`, `Index.import_(id) -> ImportRow | None`, `Index.save_import(row: ImportRow) -> int`
    (insert when `id` is None), `Index.remove_import(id)`, `Index.set_import_status(id, **cols)`,
    `Index.item_sha256(item_id, compute: Callable[[], str]) -> str` (computes and stores once).

- [ ] **Step 1: Failing tests** `test_imports_are_kept_and_removed`, `test_an_items_sha256_is_computed_once`
  (compute called once across two calls; re-upserting the item clears it), `test_version_3_index_is_migrated`
  (a v3 file with an item and a journal step keeps both; new tables exist).
- [ ] **Step 2: Run** `uv run pytest -q apps/homepix/server/tests/test_db.py`. Expected: the three FAIL.
- [ ] **Step 3: Implement** in `db.py`. `upsert` sets `sha256 = NULL` on conflict.
- [ ] **Step 4: Run** `uv run pytest -q`. Expected: all pass.
- [ ] **Step 5: Commit** `homepix: imports in the index (index version 4)`.

### Task 3: Import rules: what can be saved, and why one waits

**Files:**
- Create: `apps/homepix/server/homepix_server/imports.py`
- Test: `apps/homepix/server/tests/test_imports.py`

**Interfaces:**
- Consumes: `ImportRow`, `Index.libraries()`, `drives.identify/locate`, `Places`.
- Produces: `problem(index, row: ImportRow, data_dir: Path) -> str | None`; `inside_library(index, row) ->
  tuple[int, str] | None` (Comes from inside a library folder: that library and the folder's rel path);
  `comes_from(row) -> Path | None`, `goes_into(index, row) -> Path | None` (today's paths, None when not
  connected; with `tidy`, Goes into is the library folder's root); `waiting(index, row) -> str | None`.

- [ ] **Step 1: Failing tests** in `test_imports.py`, one per message, exact copy:
  - `"Give it a name."` (blank name)
  - `'Choose a "Comes from" folder that exists.'`
  - `"That's where HomePix keeps its own files."` (inside or containing `data_dir`)
  - `"That's a whole library folder. Choose a folder inside it, or one outside your library."`
  - `'The "Comes from" folder can\'t contain a library folder.'`
  - `'"<other name>" already imports from that folder.'` (same, inside or containing another import's)
  - `'Choose a "Goes into" folder inside your library.'` (Goes into's library missing)
  - waiting: `'The "Comes from" folder isn\'t connected.'`, `'The "Goes into" folder isn\'t connected.'`
  - `test_a_comes_from_inside_the_library_is_reported` → `inside_library` gives `(lib_id, "Inbox")`.
- [ ] **Step 2: Run** `uv run pytest -q apps/homepix/server/tests/test_imports.py`. Expected: FAIL (no module).
- [ ] **Step 3: Implement** `imports.py` (port of the old `problem`/`waiting`/`destination_root`, on drive refs).
- [ ] **Step 4: Run** it. Expected: PASS.
- [ ] **Step 5: Commit** `homepix: import rules and their checks`.

### Task 4: Finding what's new, and where it goes

**Files:**
- Create: `apps/homepix/server/homepix_server/incoming.py`
- Test: `apps/homepix/server/tests/test_incoming.py`

**Interfaces:**
- Consumes: Task 2's index methods, Task 3's `comes_from`/`goes_into`, `fileops.with_sidecars`,
  `media.dates.quick_file_date`, `media.fingerprint.quick_hash`, `scan` (media extensions).
- Produces: `SETTLE = 120`, `PART_FILES`; `settled(folder: Path, now: float) -> list[tuple[Path,
  os.stat_result]]`; `looks(index, rows, now) -> tuple` (listing only); `@dataclass Incoming(path, rel, size,
  mtime, sha256, op_id=None)`; `@dataclass Batch(row, imports: list[tuple[Incoming, str]], updates:
  list[tuple[Incoming, str]], already, unwanted, cant, steps)` with `counts() -> (photos, videos)`,
  `without(paths) -> Batch`; `check(index, row, now, should_stop) -> Batch` (plans; changes nothing);
  `summary(batches) -> str`.

Rules ported from the old `check`: a file whose (rel, size, mtime) is in `import_seen` for this import is
skipped unread; content seen only in undone imports → `unwanted`; content seen before or already in the library
(quick fingerprint finds candidate items, `Index.item_sha256` confirms; the Comes from folder's own items don't
count) → `already`; a changed file at a rel path that came in before, whose item still exists and
`_same_photo` (same pixels, or same date taken) → `updates` (trash the old, put the new at its place); else
→ `imports`. Destinations as the old `_destinations` (Live Photo pairs share a stem; `_1`, `_2` never
overwrite; with tidy, `_destination` naming). Steps: `move` when `empty_after`, else `copy`; `already` goes to
the Trash only when `empty_after`. Summary, past tense: `"Imported 37 photos from iCloud photos"`,
`"Imported 40 photos and 2 videos from A and B"`, `"Imported 3 photos and updated 1 from A"`, `"Updated 2
photos from A"`, `"Cleared 5 already imported from A"`; three or more imports: `"from 3 imports"`.

- [ ] **Step 1: Failing tests** (synthetic files, `now` passed explicitly):
  `test_a_file_is_taken_only_once_still_for_two_minutes` (119 s → not; 121 s → yes; mtime in the future → yes),
  `test_hidden_and_part_files_are_ignored`, `test_already_in_the_library_is_not_imported_again`,
  `test_names_never_overwrite_and_live_photos_share_a_stem` (Review Focus 4),
  `test_tidy_names_by_date_and_undated_go_to_unsorted`, `test_a_changed_file_is_a_new_version_only_when_same_photo`,
  `test_summary_wording` (each wording above), `test_check_changes_nothing_on_disk`.
- [ ] **Step 2: Run** `uv run pytest -q apps/homepix/server/tests/test_incoming.py`. Expected: FAIL.
- [ ] **Step 3: Implement** `incoming.py`, porting from the old module (adapted to items/library ids).
- [ ] **Step 4: Run** it, then `uv run pytest -q`. Expected: PASS.
- [ ] **Step 5: Commit** `homepix: finding what's new in an import's folder`.

### Task 5: Importing: the checker, the change, indexing at once

**Files:**
- Create: `apps/homepix/server/homepix_server/importer.py`
- Modify: `changes.py` (`add(summary, work) -> int` public; the failure wording), `indexer.py`
  (`index_now(library_id: int, rel_paths: list[str]) -> None`, called while `held` is held), `app.py` /
  `__main__.py` (start and stop the importer)
- Test: `apps/homepix/server/tests/test_importer.py`, `test_changes.py`

**Interfaces:**
- Consumes: Tasks 2–4; `Changes`, `fileops.run`, `Indexer`.
- Produces: `class Importer(index, changes, indexer, data_dir)` with `start()`, `stop()`, `check_now()`,
  `pending(import_id) -> Batch | None` (ask-first batches waiting for Review), `run_review(import_id, unticked:
  list[str]) -> int` (ticket), `cancel_review(import_id)`; `run_batches(batches) -> fileops.Result | None`
  (one operation; remembers in `import_seen` only what finished, with `op_id` and the `item_id` it became;
  indexes what came in with `index_now` before returning).

- [ ] **Step 1: Failing tests:**
  `test_an_import_moves_new_files_in_and_they_are_in_the_timeline_at_once` (months() counts them right after
  the change's ticket is done, before any indexing pass),
  `test_undo_puts_them_back_and_they_are_not_imported_again` (Review Focus 3),
  `test_a_new_file_after_an_undo_is_imported`,
  `test_unplugged_comes_from_or_goes_into_waits_and_forgets_nothing` (Review Focus 2: status `waiting` set,
  `import_seen` empty, files where they were),
  `test_a_stopped_batch_remembers_only_what_finished` (Review Focus 5: `should_stop` after the first file),
  `test_ask_first_waits_for_review_and_unticked_stay` (pending count; run_review with one unticked → that one
  stays and is offered again),
  `test_paused_imports_are_not_checked`,
  `test_the_status_line_says_imported_and_undo_names_it` (`Changes.last()["summary"] == "Imported 2 photos from
  Inbox"`, `canUndo` True), and in `test_changes.py` `test_a_failed_import_says_couldnt_import`
  ("Couldn't import 2 photos from Inbox: …").
- [ ] **Step 2: Run** `uv run pytest -q apps/homepix/server/tests/test_importer.py
  apps/homepix/server/tests/test_changes.py`. Expected: FAIL.
- [ ] **Step 3: Implement.** The thread: check all at start; every 60 s compare `looks()` with the last and
  check when it changed; every 3600 s check fully; `check_now()` wakes it. Auto imports' batches go into one
  `changes.add(summary, work)`; ask-first ones are kept as pending (status `pending` count). Statuses:
  `checked`, `waiting`, `imported`, `imported_count`.
- [ ] **Step 4: Run** `uv run pytest -q`. Expected: all pass.
- [ ] **Step 5: Commit** `homepix: imports run by themselves, one undoable change each`.

### Task 6: The imports API

**Files:**
- Modify: `apps/homepix/server/homepix_server/app.py`
- Test: `apps/homepix/server/tests/test_api_imports.py`

**Interfaces:**
- Produces:
  - `GET /api/imports` → `[{id, name, comesFrom: path|null, comesFromLabel, goesInto: "Pictures/iCloud",
    tidy, emptyAfter, askFirst, paused, checked, imported, importedCount, waiting, pending}]`
  - `POST /api/imports/pick-from` and `POST /api/imports/pick-into` (owner only; the folder window titled
    "Comes from" / "Goes into"; `{result: "chosen", path} | {result: "cancelled"} | {result: "unavailable",
    message}`)
  - `POST /api/imports` and `PUT /api/imports/{id}` (owner only) with `{name, comesFrom, goesInto, tidy,
    emptyAfter, askFirst, confirmLeaveOut?}` → `{ok: true, id}` | `{problem: "<message>"}` |
    `{confirm: "That folder is inside Pictures. HomePix will leave it out of the library, so its photos show
    once they're imported."}` (resent with `confirmLeaveOut: true`, the folder is left out and the import saved)
  - `POST /api/imports/{id}/pause` `{paused: bool}`, `POST /api/imports/{id}/check`, `DELETE
    /api/imports/{id}` (anyone; Origin-checked like every POST)
  - `GET /api/imports/{id}/review` → `{files: [{path, goesTo, kind}]}`; `GET
    /api/imports/{id}/review/thumb?path=` (a small JPEG made on the fly, only for a path in that pending batch);
    `POST /api/imports/{id}/review` `{unticked: [path]}` → `{ok}`; `POST /api/imports/{id}/review/cancel`
- [ ] **Step 1: Failing tests:** each route's answers; `test_review_thumb_only_for_pending_files` (any other
  path → 404, Review Focus for the tailnet anti-goal); visitor gets 403 on new/edit/pick and 200 on pause,
  check, delete.
- [ ] **Step 2: Run** `uv run pytest -q apps/homepix/server/tests/test_api_imports.py`. Expected: FAIL.
- [ ] **Step 3: Implement** the routes in a `_imports(api, ...)` section like `_libraries`.
- [ ] **Step 4: Run** `uv run pytest -q && uv run ruff check .`. Expected: pass.
- [ ] **Step 5: Commit** `homepix: the imports API`.

### Task 7: Switching over from the old homepix

**Files:**
- Modify: `apps/homepix/server/homepix_server/oldapp.py`, `__main__.py`
- Test: `apps/homepix/server/tests/test_oldapp.py`

**Interfaces:**
- Produces: `carry_over_imports(index, settings_json: Path, old_db: Path) -> int` — once (kv
  `oldapp-imports`): each `import_rules` entry (`name, watch, dest, tidy, after, auto`) becomes an import,
  **paused**, `askFirst = not auto`, `emptyAfter = after == "move"`, Goes into from `dest` (with tidy, the
  library folder); one whose folders aren't in a library is skipped. Each `import_seen` row (`path, size,
  mtime, sha256`) is carried over with `op_id` NULL (so it counts as dealt with) and `import_id`/`rel_path` set
  when its path is inside a carried rule's watch folder. Both files only read.
- [ ] **Step 1: Failing tests:** `test_old_import_rules_come_over_paused`, `test_what_the_old_app_imported_is_not_imported_again`
  (a file in Comes from whose sha256 the old db had → `already`), `test_the_old_files_are_only_read` (bytes and
  mtime unchanged), `test_carried_over_once`.
- [ ] **Step 2: Run** `uv run pytest -q apps/homepix/server/tests/test_oldapp.py`. Expected: FAIL.
- [ ] **Step 3: Implement**; call it in `make_server` after the left-out carry-over (old db at
  `data_dir / "homepix.db"`).
- [ ] **Step 4: Run** `uv run pytest -q`. Expected: pass.
- [ ] **Step 5: Commit** `homepix: the old homepix's imports carried over, paused`.

### Task 8: Imports in Settings

**Files:**
- Create: `apps/homepix/web/src/settings/Imports.tsx`, `ImportForm.tsx`, `Review.tsx`, `imports.ts` (wording)
- Modify: `src/settings/Settings.tsx` (Imports after Library folders), `src/api.ts`, `settings.css`
- Test: `apps/homepix/web/test/imports.test.tsx`, `apps/homepix/web/e2e/imports.spec.ts`

**Interfaces:**
- Consumes: Task 6's routes.
- Produces: the page as the mockup `import-form-v2.html` (folder variant): each import's card shows its name,
  `"<comes from> → <goes into>"`, a status line (`"Waiting: The \"Comes from\" folder isn't connected."`,
  `"Checked 10:42 · last imported 37 on 3 Dec"`, `"Paused"`, `"12 new — Review"`), and buttons Edit (computer
  only), Pause/Resume, Check now. New import (computer only) and Edit open `ImportForm` as a dialog: Name;
  Comes from (path + Choose…); Goes into (path + Choose…); three switches with their helper lines from the
  mockup, including the iCloud warning under Empty; Remove (in the form), Cancel, Save; a `problem` shown in the
  dialog; a `confirm` asks with Leave out and save / Cancel. Review: a grid of thumbnails, each ticked, a line
  under each with where it goes; Import and Cancel. On a phone: "Set up imports on the computer" instead of New
  import and Edit.
- [ ] **Step 1: Failing tests** (Vitest): the card lines for each status; New import → form → Save posts the
  body; a problem shows in the dialog; confirm flow; Review untick posts `unticked`; a visitor sees "Set up
  imports on the computer" and no Edit. Playwright: an import made through the API on the e2e library shows in
  Settings with its line.
- [ ] **Step 2: Run** `pnpm --filter @home/homepix-web test`. Expected: FAIL.
- [ ] **Step 3: Implement.** Look at it at 1100 and 390 px wide with synthetic data (screenshots, as slice 2).
- [ ] **Step 4: Run** the web tests, typecheck, and Playwright. Expected: pass.
- [ ] **Step 5: Commit** `homepix: imports in Settings`.

### Task 9: Docs and the owner's check

**Files:** `docs/TODO.md`, `docs/SESSION-LOG.md`, `docs/ROADMAP.md`, `CLAUDE.md` (status),
`docs/GLOSSARY.md` ("import", "Comes from", "Goes into"), `docs/apps/homepix/REQUIREMENTS.md` (PIX-9 names:
"Import from" → "Comes from", "Import to" → "Goes into", as the spec renamed them).

- [ ] **Step 1:** Update the docs to what's true; the next step written as after the merge (slice 4).
- [ ] **Step 2:** Run every suite in `CLAUDE.md` ("Tests"). Expected: all pass.
- [ ] **Step 3: Commit** `docs: imports (slice 3)`.
- [ ] **Step 4:** Final review; then the owner's check on the computer with a test folder (not their real
  photos): make an import, drop files in, see them arrive and Undo; ask first and Review; the carried-over old
  rules shown paused. PR and squash-merge after approval.
