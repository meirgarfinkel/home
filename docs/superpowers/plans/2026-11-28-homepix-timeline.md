# homepix Timeline (Phase 3, First Slice) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a library folder with the computer's own folder window, index it in the background, and browse it as a fast Balanced timeline (− / + sizes, scrubber) on the computer and the phone.

**Architecture:** The old homepix's photo core is copied into `apps/homepix/server/homepix_server/media/`. A fresh SQLite index (`db.py`) stores libraries by drive identity and items by month; an indexer thread fills it and makes two square thumbnails per item. The API serves a months-and-counts index, per-month compact lists and immutable thumbnails. The page lays out rows by arithmetic and renders only what's near the screen with TanStack Virtual; a custom scrubber maps years to scroll positions. A shared `pick_folder()` in `packages/core` opens the system folder window.

**Tech Stack:** Python 3.13 (FastAPI, Pillow 13.0.0, pillow-heif 1.8.1, opencv-python-headless 4.14.0.94, numpy 2.5.4, jeepney 0.9.0); React 19 + `@tanstack/react-virtual` 3.14.26; Vitest; Playwright.

**Spec:** `docs/superpowers/specs/2026-11-28-phase3-timeline-design.md` (and REQUIREMENTS PIX-G1–G6, 1.1–1.4, 2.1, 3.3; ADR 0008, 0016)

## Global Constraints

- **Never read the owner's photos.** Every test and check by Claude uses the synthetic library in a temp folder. Never touch `~/Pictures/.p`.
- **Hidden folders and files (`.` names) are never entered, listed, opened or counted; folder links are never followed.** Tested with a synthetic hidden folder.
- **Read-only on the library:** indexing and thumbnails never write inside a library folder (PIX-G2).
- **Unplugged is not deleted:** a library whose drive or folder is missing marks its items offline and removes nothing (PIX-G4).
- The tiles have no styling: a plain image in a square cell; only the video length is drawn over a tile (ADR 0008).
- No hover tooltips; the − and + pebbles have `aria-label`s "Smaller tiles" / "Bigger tiles" and no `title`.
- Licences: `apps/**` AGPL-3.0-or-later (copied old homepix files say "Adapted from homepix (GPL-3.0, same author)" under the SPDX line); `packages/**` Apache-2.0.
- Dates: `taken` is local wall-clock ISO (`YYYY-MM-DDTHH:MM:SS`), PIX-3.3 rules from the old `dates.py` unchanged.
- Copy: "Add folder"; "Add folders on the computer homepix runs on."; "Indexing 312 of 1,204"; "<label> is unplugged: 1,204 photos offline"; "12 files couldn't be read"; month heading "March 2026" with "23 photos" (or "1 photo").
- Grid steps (tiles across): `[9, 7, 5, 4, 3, 2]`; default 5 when the window is ≥ 900 px wide, else 3.
- Speed targets (ADR 0008, starting targets owned by Claude): first screen of thumbnails ≤ 1 s, scrubber jump ≤ 0.3 s, fast scroll without blank tiles after 0.3 s — measured on the 250,000 fixture, laptop profile.
- Work on branch `phase3/timeline`; commit per task; PR and squash-merge after the owner's approval (CLAUDE.md).

## Review Focus

1. **A library that contains hidden folders** (the owner's `~/Pictures` has `.p`): nothing under a `.` folder is ever opened — assert by checking no path containing `/.` reaches `os.stat`/`open` during a scan.
2. **A drive unplugged mid-scan or before start-up:** nothing is deleted; items show offline; replugged (even at another mount point or letter) they're back without reindexing.
3. **Odd dates:** no date at all, a `PXL_` UTC name, a video's UTC clock, a date far in the future or 1970: placed by the old rules; none crash the month index.
4. **Unreadable or truncated files, zero-byte files, a HEIC without pillow-heif support:** counted as unreadable, never crash the indexer, never block other items.
5. **A huge month (10,000 photos in one month) and a window resized mid-scroll:** rows stay arithmetic, the top month stays at the top, no layout jump.

---

### Task 1: The photo core, copied in, and the synthetic library

**Files:**
- Create: `apps/homepix/server/homepix_server/media/__init__.py`, `dates.py`, `video.py`, `photos.py` (from old `media.py`), `fingerprint.py` (`quick_hash`), `scan.py` (from old `library.scan_folder` + Live Photo/sidecar pairing)
- Create: `apps/homepix/server/tests/synthetic.py` (generator), `tests/test_dates.py` (copied from old `tests/test_dates.py`, imports adapted), `tests/test_scan.py`, `tests/test_photos.py`
- Modify: `apps/homepix/server/pyproject.toml` (Pillow, pillow-heif, opencv-python-headless, numpy, pinned as in Tech Stack)

**Interfaces:**
- `dates.best_date(path, found, mtime) -> tuple[str, str]` and `dates.quick_file_date(path, kind, mtime) -> tuple[str, str, str | None]` as in the old module.
- `video.VIDEO_EXTS`, `video.video_meta(path) -> dict` (keys as old: date, duration, …), `video.video_frame(path, max_side) -> PIL.Image | None`.
- `photos.IMAGE_EXTS`, `photos.load_photo(path, max_side) -> PIL.Image` (EXIF-rotated; HEIC via pillow-heif; DNG preview).
- `fingerprint.quick_hash(path, size) -> str`.
- `scan.scan(root: Path, should_stop) -> ScanResult | None` with `ScanResult(files: dict[str, os.stat_result], unreadable: set[str], seen: set[str], empty: set[str])`; skips `.` names and doesn't follow links.
- `scan.group(paths: list[str]) -> list[Group]`, `Group(main: str, kind: Literal["photo","video","live"], movie: str | None, sidecars: list[str])` — a HEIC/JPEG + same-stem MOV is one `live` group; `.aae/.xmp/.json` sidecars attach to their photo.
- `synthetic.make_library(root: Path, n: int, *, start_year=2011, seed=1, videos=0.05, live=0.03, heic=0.05, hidden=True) -> SyntheticInfo` — writes 64–320 px generated JPEG/HEIC with EXIF `DateTimeOriginal` spread over 15 years, short MP4s (cv2 `VideoWriter`), Live Photo pairs, some `PXL_YYYYMMDD_HHMMSSmmm.jpg` names, one unreadable (truncated) file, and (if `hidden`) a `.private/` folder with photos that must never be found. `SyntheticInfo` lists what it wrote by kind and which paths are hidden.

- [ ] **Step 1: Write the failing tests.** Copy `~/dev/homepix/tests/test_dates.py` (keep every case; fix imports). `test_scan.py`: on a synthetic library, `scan` finds every visible photo/video; nothing under `.private/` appears in `files`, `seen` or `unreadable`, and a monkeypatched `os.stat`/`os.scandir` records no path containing `/.`; a symlinked folder isn't followed; `group` pairs Live Photos and sidecars. `test_photos.py`: `load_photo` opens JPEG, HEIC and a rotated JPEG the right way up; `video_meta`/`video_frame` read a synthetic MP4; `quick_hash` is stable and changes with content.
- [ ] **Step 2: Run** `uv run pytest apps/homepix/server -q`. Expected: FAIL (modules missing).
- [ ] **Step 3: Copy and adapt** the old modules (drop Qt, AI, settings and old-db imports; keep logic). Write the generator.
- [ ] **Step 4: Run** `uv run pytest apps/homepix/server -q && uv run ruff check .`. Expected: PASS.
- [ ] **Step 5: Commit** `feat(homepix): photo core from the old homepix, and a synthetic library`.

### Task 2: The index database and drive identity

**Files:**
- Create: `apps/homepix/server/homepix_server/db.py`, `drives.py`
- Test: `tests/test_db.py`, `tests/test_drives.py`

**Interfaces:**
- `db.open_db(path: Path) -> sqlite3.Connection` (WAL, foreign keys, creates schema `VERSION = 1` via `user_version`).
- Tables as in the spec: `libraries(id, drive_id, rel_root, label, added)`, `items(id, library_id, rel_path UNIQUE per library, kind, size, mtime, fingerprint, taken, taken_source, month INTEGER, duration, width, height, movie_rel_path, error)`, index `items_timeline(month DESC, taken DESC, id DESC)`.
- `class Index` (thread-safe wrapper): `add_library(drive_id, rel_root, label) -> int`; `libraries() -> list[Library]`; `upsert(library_id, rows: list[ItemRow])`; `remove(library_id, rel_paths)`; `months() -> list[tuple[int, int]]` (month, count; newest first; excludes `error` rows; cached in memory, invalidated on change); `month_items(month) -> MonthItems` (`ids: list[int]`, `kinds: str` one letter each `p/v/l`, `durations: dict[int, float]`, `fingerprints: list[str]`), ordered `taken DESC, id DESC`; `unreadable_count() -> int`.
- `drives.identify(path: Path) -> DriveRef(drive_id: str, rel_root: str, mount: Path, label: str)` — Linux: the mount from `/proc/self/mountinfo`, its filesystem UUID from `/dev/disk/by-uuid`; Windows: `GetVolumeNameForVolumeMountPointW` GUID. `drives.locate(drive_id, rel_root) -> Path | None` — the folder's current path, or `None` when unplugged.

- [ ] **Step 1: Write the failing tests:** schema created once and re-opened; `months()` counts and order for items across three months, excluding errors; `month_items` order and compact shape; a 10,000-item month returns in < 50 ms; `identify`/`locate` round-trip for a temp folder (its root filesystem); `locate` returns `None` for an unknown drive id; Windows parts `skipif` not win32.
- [ ] **Step 2: Run** `uv run pytest apps/homepix/server/tests/test_db.py apps/homepix/server/tests/test_drives.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** the tests and ruff. Expected: PASS.
- [ ] **Step 5: Commit** `feat(homepix): the index database and drive identity`.

### Task 3: Thumbnails and the indexer

**Files:**
- Create: `apps/homepix/server/homepix_server/thumbs.py`, `indexer.py`
- Test: `tests/test_thumbs.py`, `tests/test_indexer.py`

**Interfaces:**
- `thumbs.SIZES = (256, 640)`; `thumbs.FORMAT` (`"webp"` until Task 8 measures); `thumbs.make(source_image, fingerprint, folder) -> None` (center-cropped squares, both sizes); `thumbs.path(folder, fingerprint, size) -> Path` (`<folder>/<fp[:2]>/<fp>-<size>.<FORMAT>`).
- `class Indexer(index: Index, thumbs_dir: Path)`: `start()`, `stop()`, `rescan()` (wakes the thread), `add_folder(path: Path) -> AddResult` (`added`, or `already` with the library's label, or `overlaps` with it); `status -> IndexStatus(state: "idle"|"indexing", done: int, total: int, offline: list[OfflineLibrary(label, count)], unreadable: int)`. Rescans at start, after `add_folder`, and every 600 s.
- Per library pass: `drives.locate` → if `None`: offline, remove nothing. Else `scan`; if the scan's root is empty or unreadable: treat as offline. New/changed (size, mtime, then fingerprint) → date, kind, size, thumbnails, `upsert` in batches of 100 (so the timeline fills in); vanished files → `remove` only when the library root was read successfully.

- [ ] **Step 1: Write the failing tests** (synthetic library in `tmp_path`, `HOME_DATA_DIR` set): after `add_folder` + a pass, `months()` matches `SyntheticInfo` (visible items only; hidden folder's photos absent; truncated file counted in `unreadable`); each item has both thumbnails, 256/640 square; a Live Photo is one `live` item; renaming the library folder away → status lists it offline and `months()` is unchanged; restoring it → back, nothing re-made (thumbnail mtimes unchanged); deleting one file → removed on the next pass; adding a subfolder of a library → `overlaps`; the same folder → `already`; no file under the library changes (tree hash before == after).
- [ ] **Step 2: Run** `uv run pytest apps/homepix/server/tests/test_thumbs.py apps/homepix/server/tests/test_indexer.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement.** One worker thread; thumbnails decoded once per item at 640 and scaled to 256.
- [ ] **Step 4: Run** the tests and ruff. Expected: PASS.
- [ ] **Step 5: Commit** `feat(homepix): thumbnails and the background indexer`.

### Task 4: `pick_folder()` in `packages/core`

**Files:**
- Create: `packages/core/home_core/folders.py`
- Modify: `packages/core/pyproject.toml` (`jeepney==0.9.0; sys_platform == 'linux'`)
- Test: `packages/core/tests/test_folders.py`

**Interfaces:**
- `pick_folder(title: str) -> Path | None | PickerUnavailable` — Linux: `org.freedesktop.portal.FileChooser.OpenFile` with `directory: true` over the session bus (jeepney), waiting for the `Response` signal; else `zenity --file-selection --directory --title`; else `kdialog --getexistingdirectory`; Windows: the system folder dialog (`IFileOpenDialog` with `FOS_PICKFOLDERS` via `ctypes`/`comtypes`, or tkinter's `askdirectory` if bundled). `None` = cancelled; `PickerUnavailable(reason)` = nothing could be shown.
- Each backend is a function taking a runner, so tests replace the subprocess/D-Bus call.

- [ ] **Step 1: Write the failing tests:** portal response 0 with a `file://` URI (percent-encoded, non-ASCII) → that `Path`; response 1 → `None`; portal missing → falls back to zenity (stub returns a path) → that path; zenity exit 1 → `None`; nothing available → `PickerUnavailable`. Windows backend `skipif` not win32.
- [ ] **Step 2: Run** `uv run pytest packages/core/tests/test_folders.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** the tests and ruff; then by hand on the owner's desktop only if the owner is present (the portal window opens). Expected: PASS.
- [ ] **Step 5: Commit** `feat(core): open the system's folder window`.

### Task 5: The API

**Files:**
- Modify: `apps/homepix/server/homepix_server/app.py`, `__main__.py` (start the indexer with the server; stop it on quit)
- Test: `apps/homepix/server/tests/test_api_timeline.py`

**Interfaces:**
- `create_app(ctx, web_dir, *, index: Index, indexer: Indexer, thumbs_dir: Path, pick=pick_folder)`.
- `GET /api/timeline` → `{"months": [{"month": "2026-03", "count": 23}], "status": {state, done, total, offline: [{label, count}], unreadable}}`.
- `GET /api/timeline/{YYYY-MM}` → `{"ids": [...], "kinds": "ppvl…", "durations": {"id": seconds}, "fingerprints": [...]}`; 404 for a month with nothing.
- `GET /thumbs/{fingerprint}-{size}.{ext}` → file, `Cache-Control: public, max-age=31536000, immutable`; 404 otherwise; fingerprint validated as hex.
- `POST /api/libraries/pick` (owner only) → `{"result": "added"|"already"|"overlaps"|"cancelled"|"unavailable", "label"?, "message"?}`; `GET /api/libraries` → `[{label, online, count}]`.

- [ ] **Step 1: Write the failing tests** with a stub `pick` and a pre-filled `Index`: shapes above; owner-only pick (403 for tailnet); thumbnail headers; bad fingerprint (`../x`) → 404; months newest first.
- [ ] **Step 2: Run** `uv run pytest apps/homepix/server -q`. Expected: FAIL.
- [ ] **Step 3: Implement.** `pick` runs in a thread (it blocks while the window is open).
- [ ] **Step 4: Run** all Python tests and ruff. Expected: PASS.
- [ ] **Step 5: Commit** `feat(homepix): timeline, thumbnail and library API`.

### Task 6: The timeline page: grid, sizes, status

**Files:**
- Create: `apps/homepix/web/src/timeline/layout.ts` (pure arithmetic), `useTimeline.ts` (months + month cache), `Timeline.tsx`, `Tile.tsx`, `SizeButtons.tsx`, `StatusLines.tsx`, `EmptyState.tsx`, `timeline.css`
- Modify: `apps/homepix/web/src/App.tsx` (Timeline as `/`; Who moves into the bar as the signed-in name; Use on your phone stays), `api.ts`, `package.json` (`@tanstack/react-virtual` 3.14.26)
- Test: `apps/homepix/web/test/layout.test.ts`, `test/timeline.test.tsx`

**Interfaces:**
- `layout.rows(months: {month: string; count: number}[], cols: number, tile: number, gap: number, headH: number) -> Row[]` where `Row = {kind: "head"; month: string; top: number; height: number} | {kind: "tiles"; month: string; first: number; count: number; top: number; height: number}`; `layout.monthAt(rows, offset) -> string`; `layout.offsetOf(rows, month) -> number`; `layout.tileSize(width, cols, gap)`; `STEPS = [9,7,5,4,3,2]`.
- `useTimeline()` → `{months, status, items(month) -> MonthItems | undefined, want(month)}`; fetches a month when asked, nearest first, keeps the last 24 months.
- `Timeline` renders `useVirtualizer({count: rows.length, estimateSize: i => rows[i].height, overscan: rows for 1.5 screens})`; tiles are `<img src="/thumbs/{fp}-{256|640}.{ext}" loading="lazy" decoding="async" alt="">` sized by `tile × devicePixelRatio` (> 256 → 640); video length as text in the tile's corner.
- Size: `SizeButtons` (− / + pebbles), Ctrl+wheel, Ctrl+= / Ctrl+-, pinch (two pointers' distance); stored in `localStorage["homepix.cols"]` (try/catch); on change, keep `monthAt(top)` at the top.

- [ ] **Step 1: Write the failing tests:** `layout` — row tops are prefix sums; 23 photos at 5 cols → 5 tile rows; `monthAt(offsetOf(m)) === m` for every month; a 10,000-photo month has `ceil(10000/cols)` rows; resizing cols keeps the top month. `timeline.test.tsx` (mocked fetch) — headings "March 2026" and "23 photos"; "1 photo" singular; − and + change cols through STEPS and stop at the ends (button disabled); empty state shows Add folder for the owner and the phone text for a tailnet visitor; status lines show "Indexing 312 of 1,204", "Photos backup is unplugged: 1,204 photos offline", "12 files couldn't be read"; no `[title]`.
- [ ] **Step 2: Run** `pnpm --filter @home/homepix-web test`. Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** test, typecheck, build. Expected: PASS.
- [ ] **Step 5: Commit** `feat(homepix): the timeline grid, sizes and status`.

### Task 7: The scrubber

**Files:**
- Create: `apps/homepix/web/src/timeline/Scrubber.tsx`, `scrubber.css`
- Test: `apps/homepix/web/test/scrubber.test.tsx`

**Interfaces:**
- `<Scrubber rows months scrollTo(offset) current />`: year labels as visible text, spaced by their share of the timeline (each year at least one label line; crowded years drop labels, never overlap); pointer/touch drag maps y → offset → month; the month shows as a label beside the pointer while dragging; release scrolls to that offset; keyboard: the rail is a `slider` (`aria-valuetext` = the month), arrows move a month, PageUp/PageDown a year.

- [ ] **Step 1: Write the failing tests:** labels for each year present in order; dragging to a y shows the right month text and calls `scrollTo` with `offsetOf(month)` on release; keyboard arrows move by a month and announce it; no overlapping labels with 15 years in 300 px.
- [ ] **Step 2: Run** `pnpm --filter @home/homepix-web test`. Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** test, typecheck. Expected: PASS.
- [ ] **Step 5: Commit** `feat(homepix): the scrubber`.

### Task 8: Speed on 250,000, thumbnail format, end to end

**Files:**
- Create: `apps/homepix/server/tests/fixture_250k.py` (fills an `Index` and thumbnails directly: 250,000 rows over 15 years, thumbnails as a few hundred generated files hard-linked/copied under each fingerprint), `apps/homepix/server/tests/measure_thumbs.py` (WebP vs AVIF: bytes and encode ms on 200 synthetic photos; prints a table)
- Modify: `apps/homepix/server/tests/serve_for_e2e.py` (choose fixture: small synthetic library, or the 250k fixture), `apps/homepix/web/playwright.config.ts` (two projects: `e2e`, `speed`)
- Create: `apps/homepix/web/e2e/timeline.spec.ts`, `apps/homepix/web/e2e/speed.spec.ts`
- Modify: `.github/workflows/homepix.yml` (speed project runs; thresholds ×2 on CI runners, noted)

- [ ] **Step 1: Measure** WebP vs AVIF; record the table in the design doc's "Left to the builder" answer and set `thumbs.FORMAT` (ruling in the ledger).
- [ ] **Step 2: Write the failing e2e tests:** small library — months and headings show, − / + change columns, the scrubber jumps to a year, a hidden-folder photo never appears; the network tab never requests a `/thumbs` URL twice after scrolling back. Speed (250k, laptop viewport) — first screen of thumbnails ≤ 1000 ms from navigation; scrubber jump to the oldest year with thumbnails ≤ 300 ms; a 3 s fast scroll leaves no blank visible tile for more than 300 ms.
- [ ] **Step 3: Run** `pnpm --filter @home/homepix-web exec playwright test`. Expected: FAIL until wiring and tuning are done.
- [ ] **Step 4: Wire and tune** until PASS; any target not met → stop and report numbers (never loosen a target silently).
- [ ] **Step 5: Commit** `test(homepix): timeline end to end and speed on 250,000 photos`.

### Task 9: Docs, then the owner's check

**Files:**
- Modify: `CLAUDE.md` (status, how to run), `docs/ARCHITECTURE.md` (index, thumbnails, API), `docs/apps/homepix/REQUIREMENTS.md` (mark PIX-2.1 built), `docs/ROADMAP.md`, `docs/TODO.md`, `docs/SESSION-LOG.md`
- Commit `docs: homepix timeline`.

**Owner's check (by hand):** homepix from source; Add folder → the real library; watch it index; browse on the computer and the phone; − / +, pinch, scrubber; unplug and replug a drive if the library has one. Claude never looks at the screen's photos; the owner reports. Done when it feels quick; then PR and squash-merge.
