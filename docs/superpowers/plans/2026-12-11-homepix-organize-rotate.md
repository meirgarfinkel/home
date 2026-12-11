# homepix: Organize library, and Rotate — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans (native, the owner's standing choice).
> Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** ☰ → Organize library (previewed, one undoable change) and Rotate (a quarter turn clockwise, lossless,
undoable) in the viewer.

**Architecture:** Organize is a planner (`organize.py`) that returns move steps for `fileops.run()` through the
change queue, with sidecars added by `fileops.with_sidecars`. Rotate is a `meta` step (ExifTool) whose `before`
carries `"orientation": [old, new]`; the index step that rereads the file then swaps width/height, turns face
boxes, and the media follow writes turned thumbnails and previews under the new fingerprint.

**Tech Stack:** Python 3.13, FastAPI, SQLite, Pillow, ExifTool; React + TypeScript, `@home/design`.

**Spec:** `docs/superpowers/specs/2026-12-11-homepix-organize-rotate-design.md`

## Global Constraints

- Names: `YYYY_MM_DD_HH_MM_SS.ext` (`dates.FORMAT`), then `_1`, `_2`; `<library>/<year>/`; no real date →
  `<library>/Unsorted/` (`incoming.UNSORTED`), own name. No real date = `taken_source` in `("file-modified",
  "placeholder")` or `taken` NULL.
- Rotate: clockwise only, photos only; HEIC through `QuickTime:Rotation`.
- No hover tooltips; visible text. Generic names in tests. Synthetic images only.
- Every file change through `changes.submit` / `fileops.run`.

## Review Focus

- A Live Photo whose photo and clip both need numbering: both get the same `_n`.
- Two files taken in the same second in one plan: `_1` for the second; a file already named `…_1` and in place
  is left alone (no churn on a second organize: running it twice plans nothing).
- A name already taken on disk by a file not moving: the next free number.
- Undo of a rotate: the orientation, dimensions, face boxes and thumbnails all come back.
- A photo with no orientation tag (treated as 1) and a PNG: Rotate writes `IFD0:Orientation` = 6.

---

### Task 1: The organize planner

**Files:**
- Create: `apps/homepix/server/homepix_server/organize.py`
- Test: `apps/homepix/server/tests/test_organize.py`

**Interfaces:**
- Produces: `plan(index: Index) -> Plan`; `@dataclass Plan: steps: list[dict]; renamed: int; moved: int;
  unsorted: int; examples: list[tuple[str, str]]` (library-relative paths, up to 10, by date);
  `summary(p: Plan) -> str` ("Organized 412 files").
- Port the old planner (`~/dev/homepix/homepix/core/organize.py`: `_destination`, groups, `_with_free_names`)
  onto `items` (library roots from `fileops.Places`; `error IS NULL`; a `live` item's `movie_rel_path` is a
  member; `.lower()` extensions as the importer does). Steps through `fileops.with_sidecars`.

- [ ] Tests first (synthetic library via the existing `conftest` fixtures, rows put straight into `items`):
  `test_dated_file_goes_to_its_year`, `test_no_date_goes_to_unsorted_with_its_name`,
  `test_in_year_subfolder_renamed_in_place`, `test_already_organized_left_alone` (incl. `_1`),
  `test_same_second_numbered`, `test_taken_name_on_disk_skipped`, `test_live_photo_clip_shares_number`,
  `test_sidecar_follows`, `test_second_plan_is_empty_after_run` (run through `fileops.run`), `test_counts_and_examples`.
- [ ] Run: `uv run pytest -q apps/homepix/server/tests/test_organize.py` → FAIL, then implement, then PASS.
- [ ] Commit.

### Task 2: Organize API and page

**Files:**
- Modify: `apps/homepix/server/homepix_server/app.py` (in `_changes`)
- Test: `apps/homepix/server/tests/test_changes_api.py`
- Modify: `apps/homepix/web/src/api.ts`, `apps/homepix/web/src/timeline/AppMenu.tsx`
- Create: `apps/homepix/web/src/timeline/OrganizeDialog.tsx`

**Interfaces:**
- `POST /api/organize/preview` → `{files, renamed, moved, unsorted, examples: [{from, to}]}`.
- `POST /api/organize` → `changes.submit("move", summary, lambda: organize.plan(index).steps)`;
  `{ok, done}` as delete does; 409 "Nothing to organize." when the plan is empty.
- Web: `previewOrganize()`, `organizeLibrary()`; ☰ item `{id: "organize", label: "Organize library"}` after
  Declutter; dialog "Organize library": lines "N renamed", "N moved to year folders", "N moved to Unsorted",
  examples as "from → to", buttons Cancel / "Organize N files"; nothing to do: "Everything is already organized."
  Done → timeline refresh, as delete does.

- [ ] Tests: `test_organize_preview_counts`, `test_organize_runs_and_undoes` (files on disk move, Undo puts them back).
- [ ] FAIL → implement → PASS; `pnpm --filter @home/homepix-web typecheck` (or `test`) passes.
- [ ] Commit.

### Task 3: Rotate in metadata and fileops

**Files:**
- Modify: `apps/homepix/server/homepix_server/media/metadata.py` (orientation: port `_MAPS`, `turned` for
  "right" only, `move_box`, HEIC rotation helpers; `ORIENTATION` tags added to `ALL`/`NUMERIC`;
  `Details.orientation`; `rotate_changes(d: Details) -> dict` raising `CantChange` for video / non-writable)
- Modify: `apps/homepix/server/homepix_server/fileops.py` (`_update_index` passes the step to `_reread`; when
  `before` has `orientation` [old, new] and it's a quarter-turn change: swap `width`/`height`, faces boxes
  through `metadata.move_box`; `_media_follow` writes turned copies (Pillow `transpose`) instead of links;
  `inverse` swaps `orientation`)
- Create: `plan_rotate(index, path) -> list[dict]` in `fileops.py`
- Test: `apps/homepix/server/tests/test_rotate.py`

- [ ] Tests (synthetic JPEG 40×20 with a red left half, needs ExifTool like `test_fileops_meta.py`):
  `test_turned_cycle` (1→6→3→8→1), `test_move_box_quarter_turn` ((0.1,0.2,0.3,0.4) at 1→6 is (0.4,0.1,0.4,0.3)),
  `test_rotate_writes_orientation_6`, `test_rotate_swaps_size_and_turns_faces`,
  `test_rotate_turns_thumbnails` (new fingerprint's thumb is 20 wide × 40 high), `test_undo_rotate_restores_all`,
  `test_video_cant_rotate`.
- [ ] FAIL → implement → PASS.
- [ ] Commit.

### Task 4: Rotate API and viewer

**Files:**
- Modify: `apps/homepix/server/homepix_server/app.py` (`POST /api/item/{id}/rotate`, like delete; 409 with the
  `CantChange` reason)
- Modify: `apps/homepix/server/homepix_server/info.py` (`canRotate: bool` in item info: photo, ExifTool there,
  writable type)
- Modify: `apps/homepix/web/src/api.ts` (`rotateItem`, `ItemInfo.canRotate`), `viewer/ViewerChrome.tsx`
  (menu "Rotate" before Download when `info.canRotate`), `viewer/Viewer.tsx` (R key; after rotate: the info
  cache entry dropped and fetched again, `timeline.refresh()`)
- Test: `test_changes_api.py::test_rotate_endpoint`, a Vitest for the menu item if the viewer has tests.

- [ ] FAIL → implement → PASS; web tests and typecheck.
- [ ] Check in a browser on the e2e library (synthetic): rotate, picture turns, Undo.
- [ ] Commit.

### Task 5: Docs

- REQUIREMENTS PIX-3.2 (whole library from ☰; one folder later), PIX-6.1 (clockwise only, no flip, viewer and
  R); GLOSSARY if a new name; TODO, SESSION-LOG; CLAUDE.md status line.
- [ ] Full test runs: `uv run pytest -q && uv run ruff check .`, `pnpm --filter @home/homepix-web test`.
- [ ] Commit.
