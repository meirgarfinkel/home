# HomePix folder settings (imports, slice 2) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A Settings page (☰ → Settings, on the computer and the phone) where the library's folders are added,
removed, and have folders inside them left out and brought back, instantly, with no file touched.

**Architecture:** Left-out folders are rows in a new `left_out` table; items under them keep their rows with
`hidden = 1`, and every visible-item query adds `AND hidden = 0` (the timeline's partial index too), so leaving
out and bringing back are one UPDATE each. The indexer doesn't read new files inside a left-out folder and
doesn't treat its rows as vanished. The old homepix's `excluded` folders are carried over once per library,
read only. The page gets a `/settings` route; Add folder and Remove move there from the ☰ menu.

**Tech Stack:** Python 3.13, FastAPI, SQLite (`apps/homepix/server`); React + Vite, `@home/design`, Vitest,
Playwright (`apps/homepix/web`).

**Spec:** `docs/superpowers/specs/2026-11-29-phase3-imports-design.md`, "Slice 2: folder settings" (points
6–8a). Layout mockup: `.superpowers/brainstorm/1948077-1795959691/content/settings-layout.html` (layout A).

**Branch:** `phase3/folder-settings`, from `quick/remove-folder` (Remove folder, tested, is folded in).

## Global Constraints

- Nothing on disk is ever touched by Remove, Leave out or Bring back; only the index changes.
- A left-out folder's photos leave the timeline "and everything else at once, and come back on Bring back
  without reading them again where they're still indexed."
- Choosing a folder needs the computer's own folder window: elsewhere those buttons are replaced by visible
  text, exactly "Choose folders on the computer". Remove and Bring back work from anywhere the gatekeeper lets
  in (ADR 0015), POSTs Origin-checked like Delete; Add and Leave out a folder… are `owner_only`.
- The old homepix's files (`settings.json` in the shared data folder) are only ever read, never written.
- No hover tooltips; information is visible text. Names follow `docs/GLOSSARY.md`.
- Visual checks use synthetic libraries only (`tests/synthetic.py`); never the owner's photos.
- Index version goes from 2 to 3, with a migration from 2 (and from 1, which already chains via the journal).

## Review Focus

1. A photo put back by Undo (or moved by a change) into a left-out folder must stay hidden. Test in Task 2.
2. Leaving out `2015` must not hide `2015-trip/…` (prefix match on whole path segments, never `LIKE`). Test in
   Task 1.
3. Leaving out a folder inside one already left out answers "already"; leaving out one that holds left-out
   folders replaces them (the old homepix's rule). Test in Task 1.
4. A left-out folder whose files are later deleted or unplugged keeps its rows until Bring back; the next pass
   after Bring back removes what's gone. Test in Task 2.
5. A visitor (tailnet) can Bring back and Remove but gets 403 for Add and Leave out a folder…. Test in Task 3.

---

### Task 1: Index: left-out folders and the hidden flag

**Files:**
- Modify: `apps/homepix/server/homepix_server/db.py` (schema, migration, queries, new methods)
- Test: `apps/homepix/server/tests/test_db.py`

**Interfaces:**
- Produces, in `db.py`:
  - `VERSION = 3`; `items.hidden INTEGER NOT NULL DEFAULT 0`; `left_out (library_id INTEGER NOT NULL
    REFERENCES libraries(id) ON DELETE CASCADE, rel_dir TEXT NOT NULL, PRIMARY KEY (library_id, rel_dir))`;
    `kv (key TEXT PRIMARY KEY, value TEXT NOT NULL)`; `items_timeline` rebuilt `WHERE error IS NULL AND
    hidden = 0`.
  - `def apply_left_out(db: sqlite3.Connection, library_id: int, rel_path: str | None = None) -> None`:
    recomputes `hidden` for one item, or for the whole library when `rel_path` is None. Hidden when some
    `rel_dir` of that library equals the item's folder or is a whole-segment prefix:
    `substr(rel_path, 1, length(rel_dir) + 1) = rel_dir || '/'`.
  - `Index.left_out(library_id: int) -> list[str]` (sorted rel_dirs);
    `Index.leave_out(library_id: int, rel_dir: str) -> str`, returning `"left-out"`, `"already"` (it or a
    folder above it is left out) — replaces left-out folders inside it;
    `Index.bring_back(library_id: int, rel_dir: str) -> bool` (False when it wasn't left out);
    `Index.hidden_count(library_id: int, rel_dir: str) -> int`;
    `Index.get_kv(key: str) -> str | None`, `Index.set_kv(key: str, value: str) -> None`.
  - `months`, `month_items`, `item`, `count` add `AND hidden = 0`. `known`, `link_motion`, `movies`,
    `unreadable_count` don't.
  - `upsert` calls `apply_left_out` for each row it writes, in its transaction.

- [ ] **Step 1: Write the failing tests** in `test_db.py`:
  - `test_leaving_out_a_folder_hides_its_items_at_once_and_bring_back_shows_them`: library with items
    `2015/a.jpg`, `2015/x/b.jpg`, `2016/c.jpg` (months 201501, 201501, 201601);
    `leave_out(lib, "2015") == "left-out"` → `months() == [(201601, 1)]`, `count(lib) == 1`,
    `item(id_of_a) is None`, `hidden_count(lib, "2015") == 2`; `bring_back(lib, "2015") is True` → three
    items visible again, same ids.
  - `test_a_left_out_folder_is_matched_by_whole_folder_names`: items `2015/a.jpg`, `2015-trip/b.jpg`;
    leave out `2015` → `2015-trip/b.jpg` still visible.
  - `test_leaving_out_inside_or_around_a_left_out_folder`: leave out `2015`; `leave_out(lib, "2015/x") ==
    "already"`; `leave_out(lib, "") ` is not allowed (raises `ValueError`); leave out `2015/x`, then `2015`
    → `left_out(lib) == ["2015"]`.
  - `test_rows_written_into_a_left_out_folder_are_hidden`: leave out `2015`, then `upsert` a new
    `2015/new.jpg` → not in `month_items`.
  - `test_version_2_index_is_migrated`: create a version-2 file with one item (use the version-2 SCHEMA text
    kept in the test), open with `Index` → `user_version == 3`, item visible, `left_out` empty.
  - `test_kv_keeps_a_value`: `set_kv("k", "v")`; `get_kv("k") == "v"`; `get_kv("other") is None`.

- [ ] **Step 2: Run them to see them fail**

  Run: `uv run pytest -q apps/homepix/server/tests/test_db.py`
  Expected: the six new tests fail (`AttributeError: 'Index' object has no attribute 'leave_out'` and so on).

- [ ] **Step 3: Implement** the schema, the 2→3 migration (`ALTER TABLE items ADD COLUMN hidden …`, the two
  tables, `DROP INDEX items_timeline` and re-create it), `apply_left_out`, the methods and the query changes
  above. Leave out and bring back write through `self.tx()` so the in-memory months refresh.

- [ ] **Step 4: Run all server tests**

  Run: `uv run pytest -q && uv run ruff check .`
  Expected: all pass.

- [ ] **Step 5: Commit** — `homepix: left-out folders in the index (hidden, instant; index version 3)`

### Task 2: Indexer and file changes respect left-out folders

**Files:**
- Modify: `apps/homepix/server/homepix_server/indexer.py` (`_plan_library`)
- Modify: `apps/homepix/server/homepix_server/fileops.py` (`_move_row`, `_put`)
- Test: `apps/homepix/server/tests/test_indexer.py`, `apps/homepix/server/tests/test_fileops.py`

**Interfaces:**
- Consumes: `Index.left_out`, `Index.leave_out`, `Index.bring_back`, `db.apply_left_out` (Task 1).
- Produces: no new names.

- [ ] **Step 1: Write the failing tests:**
  - `test_indexer.py::test_a_left_out_folder_is_not_read_and_not_forgotten`: index a synthetic library;
    leave out its first year folder (`index.leave_out(lib_id, year)`); add a new photo there
    (`synthetic.write_photo`) and delete an old one there; `run_pass()` → `index.hidden_count(lib_id, year)`
    unchanged (the deleted one's row kept, the new one not read); `bring_back`; `run_pass()` → the new photo
    is in the timeline, the deleted one is gone.
  - `test_fileops.py::test_undo_into_a_left_out_folder_keeps_the_photo_hidden`: trash `2015/a.jpg`
    (the existing trash helpers in that file), leave out `2015`, undo → the file is back on disk and
    `index.item(id)` is None and `hidden_count(lib, "2015")` counts it.

- [ ] **Step 2: Run them to see them fail**

  Run: `uv run pytest -q apps/homepix/server/tests/test_indexer.py apps/homepix/server/tests/test_fileops.py`
  Expected: the two new tests fail.

- [ ] **Step 3: Implement.** In `_plan_library`, take `left = self.index.left_out(library_id)` under the held
  lock; drop groups whose rel path is inside a left-out folder from `todo` and keep known rows inside one out
  of `vanished`. In `fileops._move_row` and `_put`, call `apply_left_out(db, lib_id, rel_path)` for the place
  written.

- [ ] **Step 4: Run all server tests** — `uv run pytest -q && uv run ruff check .`, all pass.

- [ ] **Step 5: Commit** — `homepix: indexing and Undo keep left-out folders left out`

### Task 3: API for Settings

**Files:**
- Modify: `apps/homepix/server/homepix_server/app.py` (`_libraries`)
- Create: `apps/homepix/server/homepix_server/oldapp.py`
- Modify: `apps/homepix/server/homepix_server/__main__.py` (carry over at start)
- Modify: `apps/homepix/server/homepix_server/indexer.py` (`add_folder` carries over for the new library)
- Test: `apps/homepix/server/tests/test_remove_folder.py` (rename to `test_api_folders.py`),
  `apps/homepix/server/tests/test_oldapp.py`

**Interfaces:**
- Consumes: Task 1's `Index` methods; `drives.identify(path) -> DriveRef`, `drives.locate(drive_id,
  rel_root) -> Path | None`; the `pick: Picker` already passed to `_libraries`.
- Produces (JSON, camelCase as the page's other types):
  - `GET /api/libraries` → `[{id, label, path: str | null (where it is now; null when unplugged), online,
    count (visible), leftOut: [{path: rel_dir, count}]}]`.
  - `POST /api/libraries/{id}/remove` → `{ok: true}`; no longer `owner_only` (Origin-checked POST, like
    Delete); 404 for an unknown id.
  - `POST /api/libraries/{id}/leave-out` (`owner_only`; the folder window, titled "Leave out a folder") →
    `{result: "left-out" | "cancelled" | "already" | "outside" | "unavailable", label?: str, message?: str}`.
    `outside`: not inside this library folder (or the folder itself); `label` is the chosen folder's name.
    Holds `indexer.held` while writing.
  - `POST /api/libraries/{id}/bring-back` with JSON `{path: rel_dir}` → `{ok: true}`; 404 when that folder
    isn't left out; then `indexer.rescan()`.
  - `oldapp.carry_over_left_out(index: Index, settings_json: Path) -> int` (folders left out): once per
    library (`kv` key `oldapp-left-out:<library_id>`); reads `{"excluded": [absolute paths]}`; a missing,
    unreadable or damaged file counts as no folders (and the library is still marked done); each path that exists and is inside a library becomes `leave_out(lib, rel_dir)`; never writes the file.

- [ ] **Step 1: Write the failing tests:**
  - `test_api_folders.py`: keep the four Remove tests but change
    `test_removing_a_folder_is_for_the_owner_only` into `test_a_visitor_can_remove_a_folder` (VISITOR with
    `Origin: https://<TAILNET>` → 200); add
    `test_libraries_list_says_where_each_folder_is_and_what_is_left_out` (after `index.leave_out(lib, "2011")`
    the entry has `path == str(lib)` and `leftOut == [{"path": "2011", "count": <its items>}]`, `count`
    excludes them);
    `test_leave_out_answers` with `pick` returning `None` → cancelled, `lib / "2011"` → left-out (label
    "2011"), again → already, `tmp_path / "Other"` → outside, `lib` itself → outside, `PickerUnavailable(…)`
    → unavailable with its message;
    `test_leave_out_is_for_the_owner_only` (VISITOR → 403);
    `test_bring_back_from_anywhere` (VISITOR → 200, photos visible again; an unknown path → 404).
  - `test_oldapp.py`: `test_old_excluded_folders_are_carried_over_once` (a `settings.json` with
    `{"excluded": [str(lib / "2011"), "/nowhere/x"]}`, mtime noted → one folder left out; the file's bytes and
    mtime unchanged; after `bring_back`, a second call leaves nothing out);
    `test_a_damaged_old_settings_file_is_left_alone` (garbage bytes → 0, no exception, file unchanged).

- [ ] **Step 2: Run them to see them fail**

  Run: `uv run pytest -q apps/homepix/server/tests/test_api_folders.py apps/homepix/server/tests/test_oldapp.py`
  Expected: the new tests fail (404 for the new routes, `ModuleNotFoundError: oldapp`).

- [ ] **Step 3: Implement** the routes, `oldapp.py`, the call in `__main__.py` after the index opens
  (`ctx.places.data_dir / "settings.json"`) and in `Indexer.add_folder` after `add_library` (the indexer
  gets the settings path as an optional constructor argument, default None = no carry-over).

- [ ] **Step 4: Run all server tests** — `uv run pytest -q && uv run ruff check .`, all pass.

- [ ] **Step 5: Commit** — `homepix: the folders API for Settings; the old homepix's left-out folders carried over`

### Task 4: The Settings page

**Files:**
- Create: `apps/homepix/web/src/settings/Settings.tsx`, `apps/homepix/web/src/settings/settings.css`,
  `apps/homepix/web/src/settings/leaveOut.ts` (messages, like `timeline/addFolder.ts`)
- Modify: `apps/homepix/web/src/api.ts`, `apps/homepix/web/src/App.tsx`,
  `apps/homepix/web/src/timeline/AppMenu.tsx`
- Test: `apps/homepix/web/test/settings.test.tsx`, `apps/homepix/web/test/app.test.tsx`,
  `apps/homepix/web/e2e/timeline.spec.ts`

**Interfaces:**
- Consumes: Task 3's API.
- Produces in `api.ts`: `LibraryFolder = {id: number; label: string; path: string | null; online: boolean;
  count: number; leftOut: {path: string; count: number}[]}`; `getLibraries()`, `removeLibrary(id)`,
  `leaveOut(id): Promise<LeaveOutResult>`, `bringBack(id, path)`.
- `Settings({ me: Me, onChanged: () => void })` at path `/settings`; the bar shows a Back button there, as on
  `/phone`.

Page (layout A, without its Imports section, which slice 3 adds): heading "Settings"; section "Library folders"; one card per folder: its label, then on the
line below its path (or "Not connected") and `photos(count)`; actions **Leave out a folder…** and
**Remove**; under it each left-out folder: "Left out: <path> · <photos(count)>" with **Bring back**. After the
cards, **Add folder**. For `me.kind !== "owner"`, Add folder and Leave out a folder… are replaced by the text
"Choose folders on the computer" (once, under the section heading). Remove keeps the confirmation dialog
from `quick/remove-folder` (moved here from `App.tsx`). Messages for Leave out a folder…: cancelled says
nothing; "already" → "That folder is already left out."; "outside" → "Choose a folder inside <label>.";
"unavailable" → its message.

☰ menu: **Settings** for everyone, then **Use on your phone** (owner). Add folder and the Remove items leave
the menu (Add folder's own messages and dialog move with it into Settings).

- [ ] **Step 1: Write the failing tests:**
  - `settings.test.tsx`: `the owner sees each folder with its place, count and left-out folders` (mock
    `/api/libraries` with one folder, `leftOut: [{path: "2015", count: 12}]` → texts "Pictures",
    `/home/x/Pictures`, "1,234 photos", "Left out: 2015 · 12 photos", buttons Leave out a folder…, Remove,
    Bring back, Add folder); `a visitor sees Choose folders on the computer instead of the folder buttons`
    (no Add folder, no Leave out a folder… buttons; Remove and Bring back present);
    `Bring back sends the folder and reloads` (POST `/api/libraries/1/bring-back` with body
    `{"path":"2015"}`); `Leave out a folder… explains a folder outside` (answer `{result: "outside", label:
    "Desktop"}` → dialog text "Choose a folder inside Pictures."); `an unplugged folder says Not connected`.
  - `app.test.tsx`: move the three Remove tests to `settings.test.tsx` (same assertions, rendered through
    Settings); change `the menu has Add folder and Use on your phone for the owner` into `the menu has
    Settings for everyone and Use on your phone for the owner`; the Add folder message test now goes through
    Settings.
  - `e2e/timeline.spec.ts`: `☰ → Settings shows the library folder and its count; Back returns` (the e2e
    library's folder name and its item count from the server's `INFO`).

- [ ] **Step 2: Run them to see them fail**

  Run: `pnpm --filter @home/homepix-web test`
  Expected: the new and changed tests fail.

- [ ] **Step 3: Implement** the page, its CSS with the design system's tokens and components (`Button`,
  `Dialog`, the card surface as in the mockup), the route and the menu.

- [ ] **Step 4: Run the page's tests and the browser tests**

  Run: `pnpm --filter @home/homepix-web test && pnpm --filter @home/homepix-web exec playwright test && pnpm lint`
  Expected: all pass.

- [ ] **Step 5: Commit** — `homepix: the Settings page (library folders: add, remove, leave out, bring back)`

### Task 5: Docs and the owner's check

**Files:**
- Modify: `docs/apps/homepix/REQUIREMENTS.md` (left-out folders, if PIX-1.x needs the wording), `docs/TODO.md`,
  `docs/SESSION-LOG.md`, `docs/GLOSSARY.md` (add "left out" if missing), `CLAUDE.md` status line.

- [ ] **Step 1:** Update the docs to say what's true now: slice 2 built; Remove folder lives in Settings; the
  old homepix's left-out folders carried over; deferred minors from the final review in TODO.
- [ ] **Step 2:** Run every suite from `CLAUDE.md` ("Tests"); all pass.
- [ ] **Step 3: Commit** — `docs: folder settings (imports, slice 2)`
- [ ] **Step 4:** Final review of the branch; then the owner's check on their computer (Settings from ☰; leave
  out a folder, see its photos go and come back; Remove and Add again), and on the phone (the text instead of
  the folder buttons). PR and squash-merge only after the owner approves.
