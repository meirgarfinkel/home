# homepix duplicates Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** the old homepix's duplicates (exact and near copies, same rules and numbers) in the new app, with the best
copy kept automatically, the extras' details carried into it through ExifTool (undoable), and one "Move all extras
to Trash" with one preview and one Undo.

**Architecture:** a `duplicates/` package on the server (perceptual hash, a background reader, finding groups,
planning Move all, the API) on top of the existing index and journal. ExifTool comes in as `media/exiftool.py` and
`media/metadata.py` (ported from the old app) and a new journal step `meta`; "Not duplicates" is a journal step
`apart`, as `people` is (index only). The page is a new `/duplicates` page beside People, and the viewer walks one
group's copies with `useGroups`, as it walks someone's photos.

**Tech Stack:** Python 3.13, FastAPI, SQLite, NumPy, Pillow; ExifTool 13 (`-stay_open`); React 19, `@home/design`,
Vitest, Playwright.

**Spec:** `docs/superpowers/specs/2026-12-07-homepix-duplicates-design.md` (approved 2026-12-07).

## Global Constraints

- The old app's numbers, unchanged: `NEAR_BITS = 4`, `NEAR_LOOK = 0.95`, `BURST_WINDOW = 3600`, `RAW = (".dng",)`,
  the "two shots" file-size ratio `< 1.5`, the near check in blocks of `1024`.
- The keeper order: most pixels; then format rank `.dng` 0 < `.heic`/`.heif` 1 < `.jpg`/`.jpeg` 2 < everything else
  3; then the bigger file; then an organized name (`dates.ORGANIZED`); then the shorter path; then the path.
- A real date: `taken_source` not in `(None, "file-modified", "placeholder")`.
- ExifTool: `HOMEPIX_EXIFTOOL`, else `exiftool` on PATH; missing → Move all still works without details, and the
  preview says exactly: "ExifTool isn't installed: the kept copies won't take the extras' details."
- Copy (exact text): head "Duplicates"; "N groups, M extra copies" (+ ", K skipped"); "Still checking N photos.";
  "The marked copy is kept. Tap another to keep it instead."; per group "Same file" / "Looks the same", "Skip for
  now" / "Decide now", "Not duplicates"; labels "Keep" / "Extra"; under a copy "4,032 × 3,024 · 3.2 MB ·
  2024/IMG_1.jpg"; the dock "Move all M extras to Trash…"; the dialog "M files will move to the Trash, from N groups
  of duplicates." and "Each group keeps its marked copy.", lines like "Date and location from IMG_2.jpg", buttons
  Cancel and "Move M files to Trash"; a stale preview: "The duplicates changed since you looked: here they are
  again." Numbers with thousands separators; singulars for 1 ("1 group", "1 extra copy", "1 file").
- No hover tooltips; everything visible text. Open to everyone the gatekeeper lets in (as Delete); POSTs from the
  page only (the gatekeeper's Origin check).
- Never the owner's photos in tests: synthetic images only. The real index is touched only by running the app.
- Code in `apps/` (AGPL-3.0) with SPDX headers; adapted from the old homepix, which stays untouched.
- Index migration: version 7 → 8, appended to `upgrades` in `db.open_db`.

## Review Focus

1. **Exact copies share a fingerprint:** writing details into one exact copy changes only its fingerprint; faces,
   search reading, `faces_read`, phash and apart pairs must be *copied*, not moved, while another item still has
   the old fingerprint (and Undo must not delete what the other copy still uses). Test in Task 6.
2. **A file changed or gone between preview and Move:** nothing runs, a 409 with the new preview (Task 8).
3. **ExifTool failing on one file** (read-only, a format it can't write): that keeper's `meta` step is skipped with
   ExifTool's reason; its extras still go to the Trash (the details are a bonus), and the skipped step shows in
   the result. Test in Task 7.
4. **A crash during a `meta` write:** recovery checks whether the file holds the new values (finished) or not
   (skipped), removes ExifTool's `_exiftool_tmp`, and the fingerprint-keyed data matches the file (Task 6).
5. **A Live Photo whose photo is an extra:** its clip goes too, unless the kept copy is the same photo
   (`with_companions`); a clip is never shown as a copy of its own (Task 4, Task 7).

---

### Task 1: The index: perceptual hashes, "not duplicates" pairs, remembered choices

**Files:**
- Modify: `apps/homepix/server/homepix_server/db.py` (a `DUPLICATES` upgrade, `VERSION = 8`, Index methods)
- Test: `apps/homepix/server/tests/test_duplicates_db.py`

**Interfaces:**
- Produces (SQL): `items.phash INTEGER`; `dup_apart (a TEXT, b TEXT, PRIMARY KEY (a, b)) WITHOUT ROWID` with
  `a <= b` (fingerprints; `a = b` allowed: exact copies); `dup_choices (key TEXT PRIMARY KEY, keep INTEGER,
  skipped INTEGER NOT NULL DEFAULT 0)` where `key` = `group_key(fingerprints)`.
- Produces (Index): `put_phashes(pairs: list[tuple[str, int]]) -> None` (by fingerprint, every item with it);
  `unhashed_photos(limit: int) -> list[str]` (distinct fingerprints of photos/live with `phash IS NULL`,
  `error IS NULL`, `hidden = 0`); `unhashed_count() -> int`; `apart_pairs() -> set[tuple[str, str]]`;
  `choices() -> dict[str, tuple[int | None, bool]]`; `set_keep(key: str, item_id: int | None)`;
  `set_skipped(key: str, skipped: bool)`; `dups_changed() -> int` and `dups_were_changed()` (a counter in `kv`
  `dups-version`, bumped by any change that can alter groups: as `vectors_changed`).
- Produces (module function): `db.group_key(fingerprints: list[str]) -> str` = first 16 hex chars of SHA-1 of the
  sorted fingerprints joined by `,` (multiplicity kept: two exact copies give `fp,fp`).

- [ ] **Step 1: Write the failing tests**: `test_upgrade_from_7_adds_phash_and_tables` (an index made at
  version 7 opens at 8 with the column and both tables); `test_put_phashes_sets_every_item_with_the_fingerprint`;
  `test_unhashed_photos_skips_videos_errors_hidden_and_hashed`; `test_apart_pairs_round_trip`;
  `test_choices_keep_and_skip_round_trip`; `test_group_key_is_order_free_and_counts_repeats`
  (`group_key(["b","a"]) == group_key(["a","b"])`, `group_key(["a","a"]) != group_key(["a"])`).
- [ ] **Step 2: Run** `uv run pytest -q apps/homepix/server/tests/test_duplicates_db.py` — Expected: FAIL.
- [ ] **Step 3: Implement** the upgrade and methods. Bump `dups_were_changed()` from `upsert`, `remove`,
  `put_phashes`, `put_vectors` and from the journal (Task 6) so found groups are worked out again.
- [ ] **Step 4: Run** the test file and `uv run pytest -q apps/homepix/server/tests/test_db.py` — Expected: PASS.
- [ ] **Step 5: Commit** `homepix: the index keeps perceptual hashes and duplicates' choices`.

### Task 2: The perceptual hash and its reader

**Files:**
- Create: `apps/homepix/server/homepix_server/duplicates/__init__.py`, `duplicates/phash.py`,
  `duplicates/reader.py`
- Modify: `apps/homepix/server/homepix_server/app.py` (start/stop/wake the reader beside search's; a `dups` param
  to `create_app` for tests); `apps/homepix/server/tests/serve_for_e2e.py` (pass it)
- Test: `apps/homepix/server/tests/test_duplicates_phash.py`, `test_duplicates_reader.py`

**Interfaces:**
- Produces: `phash.phash(img: PIL.Image.Image) -> int` (the old app's, verbatim algorithm: 32×32 LANCZOS greyscale,
  DCT, 8×8 low against median, packbits `>u8`, signed int64); `phash.from_preview(path: Path) -> int` (open, 
  `thumbnail((320, 320))`, `phash`); `reader.DupReader(index: Index, views_dir: Path)` with `read_some(limit=200)
  -> int`, `start()`, `wake()`, `stop()`, like `search/reader.Reader`. It hashes the 480 px preview
  (`views.screen_path(views_dir, fp, views.PREVIEW)`); a missing preview is made with `views.screen(...)` from
  the library file (via `info.resolve`); a failure is remembered for the session and skipped.

- [ ] **Step 1: Write the failing tests**:
  - `test_phash_matches_the_old_apps_values`: two fixed synthetic images (seeded `synthetic._picture`) give the
    same ints as the old algorithm copied into the test as the reference.
  - `test_preview_hash_is_within_4_bits_of_the_old_thumbnail_hash` — **the spec's measurement**: for 40 seeded
    synthetic photos at 4:3, 3:4 and 16:9, make the old app's thumbnail (Pillow `thumbnail((THUMB, THUMB))`, JPEG
    85, `THUMB = 640`, the old `THUMB_SIZE`) and
    the new preview (`views.save_preview`), hash both the old way and the new way; assert every pair differs in
    ≤ 4 bits (`NEAR_BITS`) and record the largest seen in the test's docstring.
  - `test_reader_hashes_unhashed_photos_from_their_previews` and `test_reader_skips_a_broken_preview_once`.
- [ ] **Step 2: Run** them — Expected: FAIL (no module).
- [ ] **Step 3: Implement.** Low priority: the reader's loop sleeps 2 s between batches while the indexer or a
  change runs (`indexer.held`/`changes.held` locked), as search's does.
- [ ] **Step 4: Run** — Expected: PASS. If the measurement fails (> 4 bits), stop and record a ruling: the old
  hashes are not brought in (Task 3's phash import is dropped; every photo is hashed again).
- [ ] **Step 5: Commit** `homepix: perceptual hashes, read in the background`.

### Task 3: Bring in the old app's hashes and "not duplicates" pairs

**Files:**
- Modify: `apps/homepix/server/homepix_server/search/oldlibrary.py` (a `bring_in_duplicates(index) -> dict[int,
  int]` beside `bring_in`, its own `kv` key `oldapp-dups:<lib id>`); `app.py`'s `after_pass` calls it.
- Test: `apps/homepix/server/tests/test_search_oldlibrary.py` (new tests there; reuse its old-db builder)

**Interfaces:**
- Consumes: `Index.put_phashes`, the `dup_apart` table.
- Produces: old `photos.phash` → `items.phash` by `qhash` = fingerprint (only where `items.phash IS NULL`); old
  `apart (a, b)` photo-id pairs → `dup_apart` fingerprint pairs (sorted), skipped when either photo isn't in this
  index. Old db opened `mode=ro`.

- [ ] **Step 1: Write the failing tests** `test_old_phashes_come_in_by_fingerprint`,
  `test_old_apart_pairs_come_in_as_fingerprint_pairs`, `test_old_duplicates_brought_in_once`.
- [ ] **Step 2: Run** — Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** — Expected: PASS.
- [ ] **Step 5: Commit** `homepix: the old app's duplicates knowledge comes across`.

### Task 4: Finding the groups

**Files:**
- Create: `apps/homepix/server/homepix_server/duplicates/find.py`
- Test: `apps/homepix/server/tests/test_duplicates_find.py`

**Interfaces:**
- Consumes: `Index.vectors()`, `apart_pairs()`, `choices()`, `item_sha256`, `dups_changed()`, `group_key`.
- Produces:
  - `@dataclass Copy(id: int, fingerprint: str, rel_path: str, path: str, kind: str, size: int, width: int|None,
    height: int|None, taken: str|None)` with `pixels`.
  - `@dataclass Group(key: str, how: Literal["exact","near"], copies: list[Copy], skipped: bool)` — keeper first;
    `keeper`, `extras`.
  - `keeper_order(c: Copy) -> tuple` (the Global Constraints order).
  - `two_shots(a: Copy-like row, b) -> bool` (the old rule).
  - `find(index: Index) -> list[Group]`: the old `find()` (no chains, exact preferred, newest first by keeper's
    `taken`), with `apart` pairs dropped (by fingerprint pair; `(fp, fp)` drops exact copies of fp), then each
    group's remembered keep applied (if that item is still in it) and its skipped flag; skipped groups last.
  - `Finder(index)` with `groups() -> list[Group]` cached until `index.dups_changed()` moves on, and
    `unchecked() -> int` (= `index.unhashed_count()`).
- Candidates: items with `error IS NULL`, `hidden = 0`, kind photo/live/video, not a Live Photo's movie (rows
  whose `rel_path` is another item's `movie_rel_path` in the same library), path resolved with `info.resolve`;
  items in an offline library are left out. Near: photo/live only, both with phash and a search vector, neither
  `.dng`.

- [ ] **Step 1: Write the failing tests** (rows put straight into an Index; sha256 given through files written in
  `tmp_path`):
  - `test_same_bytes_are_one_exact_group`; `test_same_fingerprint_other_bytes_are_not_a_group`.
  - `test_near_needs_both_hash_and_look` (3 bits + 0.96 → group; 5 bits + 0.99 → none; 2 bits + 0.94 → none).
  - `test_two_shots_within_an_hour_are_not_copies`; `test_same_pixels_and_similar_size_are_not_copies`.
  - `test_dng_is_only_an_exact_copy`.
  - `test_keeper_most_pixels_then_heic_over_bigger_jpeg_then_bigger_file` (HEIC 4032×3024 1.5 MB vs JPEG
    4032×3024 3 MB → HEIC kept; JPEG 4032×3024 vs HEIC 2016×1512 → JPEG kept).
  - `test_no_chains` (the old app's burst case: A~a', B~b', a'~b' stay two groups).
  - `test_apart_pair_drops_the_group`; `test_remembered_keep_applies_and_is_forgotten_when_the_group_changes`;
  - `test_skipped_group_goes_last`; `test_live_photo_movie_is_never_a_copy`; `test_hidden_and_errors_left_out`.
  - `test_finder_caches_until_the_index_changes`.
  - `test_speed_60000_photos_under_3_seconds` (random phashes/vectors, marked `@pytest.mark.slow` only if the
    suite has such a mark; else kept, at 60,000 rows).
- [ ] **Step 2: Run** — Expected: FAIL.
- [ ] **Step 3: Implement**, porting `_near_pairs` (NumPy `bitwise_count`, blocks of 1024) and `find()`.
- [ ] **Step 4: Run** — Expected: PASS.
- [ ] **Step 5: Commit** `homepix: duplicates are found with the old app's rules`.

### Task 5: ExifTool and details

**Files:**
- Create: `apps/homepix/server/homepix_server/media/exiftool.py` (port of the old `core/exiftool.py` without the
  bundled copy), `media/metadata.py` (port of the old `core/metadata.py`: `Details`, `parse_details`, `read`,
  `Edit` with `description`, `add_keywords`, `date`, `gps` only, `changes`, `values_before`, `write`,
  `holds_values`, `exiftool_temp_file`, `MetadataError`, `CantChange`; no turning, no shifting)
- Create: `docs/adr/0025-exiftool.md` (what it's for, found by `HOMEPIX_EXIFTOOL` or PATH, `-stay_open`, bundling
  left for the downloads)
- Modify: `.github/workflows/homepix.yml` (the Python job: `sudo apt-get install -y libimage-exiftool-perl` before
  pytest; the browser job too)
- Test: `apps/homepix/server/tests/test_metadata.py`

**Interfaces:**
- Produces: `exiftool.available() -> bool`; `exiftool.shared() -> ExifTool` (one process, a lock around each
  command); `exiftool.close_shared()` (called from `shut_down`); `metadata.read(paths) -> dict[str, Details]`
  (absolute paths); `metadata.changes(path, d, edit, shown) -> dict`; `metadata.write(path, values) -> None`
  (keeps mtime: `-P`); `metadata.holds_values(path, values) -> bool`.

- [ ] **Step 1: Write the failing tests** on synthetic JPEG and HEIC (`synthetic.write_photo` with `gps`):
  `test_reads_date_gps_description_keywords`; `test_write_keeps_mtime_and_undo_values_restore_the_file_details`;
  `test_keywords_added_case_free`; `test_date_written_to_every_date_tag_the_file_has`;
  `test_write_failure_raises_with_exiftools_reason` (a read-only file); `test_missing_exiftool_is_reported`
  (`HOMEPIX_EXIFTOOL=/nonexistent` → `available()` False). Skip the module with a clear reason only when
  ExifTool isn't on the machine (`pytest.importorskip` style, `shutil.which`).
- [ ] **Step 2: Run** — Expected: FAIL.
- [ ] **Step 3: Implement** (port; keep the old tag lists and `_JUNK`).
- [ ] **Step 4: Run** — Expected: PASS.
- [ ] **Step 5: Commit** `homepix: details are read and written through ExifTool (ADR 0025)`.

### Task 6: The journal's `meta` and `apart` steps

**Files:**
- Modify: `apps/homepix/server/homepix_server/fileops.py` (do, index, inverse, recover for both; the docstring's
  list of steps); `changes.py` (keep the exception a job raised: `job["error"]`, and `error(ticket) ->
  Exception | None`)
- Create: `apps/homepix/server/homepix_server/duplicates/keyed.py` — moving fingerprint-keyed data
- Test: `apps/homepix/server/tests/test_fileops_meta.py`, `test_changes.py` (one new test)

**Interfaces:**
- Produces:
  - Step `{"action": "meta", "src": p, "dst": p, "before": {"old": {tag: v}, "new": {tag: v}}}`. Done in
    `_do_step` by `metadata.write(src, new)`; a step whose file was renamed earlier in the same operation follows
    it (the old `_follow_rename`). In `_update_index` for `meta`: re-read the item's row (size, mtime, fingerprint
    by `quick_hash`, taken/taken_source/month by `dates.quick_file_date`; width/height kept; `sha256 = NULL`), then
    `keyed.follow(db, old_fp, new_fp)`; the old fingerprint is recorded in the step's `after`
    (`{"fp": [old, new]}`). Thumbnails and previews for the new fingerprint: hard-linked (or copied) from the old
    ones in `_update_index`'s caller after commit, failures ignored (made again on demand).
  - `keyed.follow(db, old: str, new: str) -> None`: for `faces`, `faces_read`, `search_vectors`, `items.phash`
    (the item's own row), `dup_apart` (both columns, kept sorted): **copy** to `new` when some other item still
    has `old`, else **move**. `INSERT OR IGNORE` where `new` already has rows.
  - Inverse of `meta`: `{"old": new, "new": old}` on the same path.
  - Recover of `meta`: delete `metadata.exiftool_temp_file(src)`; finished if `holds_values(src, new)`, else
    skipped "interrupted before it was done"; when finished, the index follows (as `_update_index`).
  - Step `{"action": "apart", "src": None, "dst": None, "before": {"old": {"pairs": P, "apart": False}, "new":
    {"pairs": P, "apart": True}}}` with P fingerprint pairs; index only, like `people`; inverse swaps.
  - Every finished `meta`/`apart` step calls `index.dups_were_changed()`.

- [ ] **Step 1: Write the failing tests**: `test_meta_writes_and_undo_restores_details_and_fingerprint`;
  `test_meta_moves_faces_vectors_and_read_mark_to_the_new_fingerprint_and_back_on_undo`;
  `test_meta_copies_keyed_data_when_an_exact_copy_keeps_the_old_fingerprint` (Review Focus 1: after the write
  both fingerprints have the faces; after Undo the exact copy's are untouched);
  `test_meta_on_a_missing_file_is_skipped`; `test_recover_meta_finished_and_not` (a planned step + the file
  already holding the new values → finished; not → skipped and the tmp file removed — Review Focus 4);
  `test_apart_step_and_its_undo`; `test_changes_keeps_a_plans_exception`.
- [ ] **Step 2: Run** — Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** the new tests and `uv run pytest -q apps/homepix/server/tests/test_fileops.py
  apps/homepix/server/tests/test_changes.py` — Expected: PASS.
- [ ] **Step 5: Commit** `homepix: details written into a file are journaled and undoable`.

### Task 7: Planning Move all (details first, then the extras)

**Files:**
- Create: `apps/homepix/server/homepix_server/duplicates/plan.py`
- Test: `apps/homepix/server/tests/test_duplicates_plan.py`

**Interfaces:**
- Consumes: `find.Group`, `metadata`, `fileops.plan_moves`, `plan_trash`, `with_companions`, `with_sidecars`.
- Produces:
  - `@dataclass Preview(groups: int, files: int, details: list[dict], renamed: list[dict], exiftool: bool,
    token: str, steps: list[dict])` where `details` items are `{"keeper": rel_path, "text": "Date and location from
    IMG_2.jpg"}` and `renamed` `{"from": rel_path, "to": rel_path}`.
  - `fill(index, groups) -> tuple[list[dict], dict[str, str]]`: the old `plan_fill` (near groups whose keeper is
    a photo; date when the keeper has no real date or a midnight filler and an extra has a real time; gps;
    description; keywords added) through `plan_details`.
  - `plan_details(index, paths, edit) -> list[dict]`: the old one minus turning/shifting: `meta` steps, and for a
    new date a file named `YYYY_MM_DD_HH_MM_SS` is renamed to its new date (in its new year's folder if it was in
    its old year's: the old `_year_folder`), its move first.
  - `preview(index, groups) -> Preview`: skipped groups left out; `steps = fill + plan_trash(with_companions(
    extras))`; `token` = SHA-1 of the JSON of every step's `(action, src, dst)` plus each involved file's `(size,
    mtime)` and each group's key.
  - `class Stale(Exception)` carrying the new `Preview`; `check(index, groups, token) -> Preview` raises `Stale`
    when the token differs.
  - Summary text for the journal: `"Moved M duplicates to the Trash"` (singular "1 duplicate").

- [ ] **Step 1: Write the failing tests** (synthetic photos with ExifTool):
  `test_keeper_takes_date_location_description_keywords_from_extras`;
  `test_nothing_the_keeper_has_is_replaced`; `test_midnight_filler_takes_an_extras_real_time`;
  `test_exact_groups_take_no_details`; `test_organized_name_is_renamed_to_the_new_date_and_year`;
  `test_live_photo_clip_goes_with_its_extra_unless_kept_copy_is_the_same_photo` (Review Focus 5);
  `test_skipped_groups_are_not_in_the_preview`; `test_preview_without_exiftool_has_no_details_and_says_so`
  (monkeypatched `available`); `test_token_changes_when_a_file_changes`;
  `test_a_meta_step_that_fails_still_trashes_the_extras` (Review Focus 3: a read-only keeper → its `meta` step
  skipped, the extras trashed); the copy of each detail line (`"Date and location from IMG_2.jpg"`).
- [ ] **Step 2: Run** — Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** — Expected: PASS.
- [ ] **Step 5: Commit** `homepix: Move all is planned, details first`.

### Task 8: The duplicates API

**Files:**
- Create: `apps/homepix/server/homepix_server/duplicates/api.py` (`register(api, index, changes, finder)`)
- Modify: `app.py` (register; the `Finder` made once)
- Test: `apps/homepix/server/tests/test_duplicates_api.py`

**Interfaces:**
- `GET /api/duplicates` → `{"groups": [{"key", "how", "skipped", "keep": item id, "copies": [{"id",
  "fingerprint", "kind", "width", "height", "size", "path" (rel to its library, with the library's label when
  there are several), "taken"}]}], "count": {"groups", "extras", "skipped"}, "unchecked": int}`; counts leave
  skipped groups out.
- `GET /api/duplicates/{key}/photos` → the search-result shape (one group, the copies in group order), for the
  viewer; 404 "No such group." when gone.
- `POST /api/duplicates/keep {key, item}` / `POST /api/duplicates/skip {key, skipped}` → `{"ok": true}`; 404 when
  the group or item isn't there.
- `POST /api/duplicates/apart {keys: [str]}` → a journal change "Marked N groups as not duplicates" (singular "1
  group"), as Delete: `{"ok", "done"}`.
- `POST /api/duplicates/preview` → `{"groups", "files", "details", "renamed", "exiftool", "token"}`.
- `POST /api/duplicates/trash {token}` → the plan callable re-finds the groups, `check`s the token and returns
  the preview's steps; on `Stale`: 409 `{"detail": {"message": "The duplicates changed since you looked: here
  they are again.", "preview": {...}}}` (read via `changes.error(ticket)`); else `{"ok", "done"}`.

- [ ] **Step 1: Write the failing tests** (TestClient, a synthetic library with an exact pair, a near pair with
  planted vectors/phashes, and a skipped group): `test_list_counts_and_keeper`; `test_keep_changes_the_keeper`;
  `test_skip_moves_group_last_and_out_of_counts`; `test_apart_hides_the_group_and_undo_brings_it_back`;
  `test_preview_then_trash_moves_extras_and_one_undo_restores_everything` (files back, details back, fingerprints
  back); `test_trash_with_a_stale_token_does_nothing_and_returns_the_new_preview` (Review Focus 2: a file touched
  between the two calls); `test_group_photos_for_the_viewer`.
- [ ] **Step 2: Run** — Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** the file and the whole server suite `uv run pytest -q && uv run ruff check .` — Expected:
  PASS.
- [ ] **Step 5: Commit** `homepix: the duplicates API`.

### Task 9: The Duplicates page

**Files:**
- Modify: `apps/homepix/web/src/api.ts` (types `Duplicates`, `DupGroup`, `DupCopy`, `DupPreview`; `getDuplicates`,
  `getDuplicatePhotos(key)`, `keepCopy`, `skipGroup`, `notDuplicates`, `previewDuplicates`, `trashDuplicates`
  — the last rejects with a `StaleDuplicates` error holding the new preview on 409)
- Create: `apps/homepix/web/src/duplicates/DuplicatesPage.tsx`, `duplicates/MoveAllDialog.tsx`,
  `duplicates/duplicates.css`
- Modify: `web/src/timeline/AppMenu.tsx` (Duplicates after People), `web/src/App.tsx` (`/duplicates` as an aside
  page titled "Duplicates"; a copy opened from it: `go(/photo/id, {from: "/duplicates", dup: key, month})`, the
  viewer walks `useGroups(dupKey, getDuplicatePhotos)`, Back returns to the page as it was, scroll kept; the page
  asks again after each change via `version`)
- Test: `apps/homepix/web/test/duplicates.test.tsx`, `web/test/app-menu.test.tsx` (the item)

**Interfaces:**
- Consumes: Task 8's JSON; `FacePicture`-style thumbnails via the existing thumbnail URL helper in `api.ts`.
- Produces: `DuplicatesPage({version, changed, onOpen})`; `onOpen(copy, groupKey)`.
- Layout: the People pages' head, scroll area and bottom bar (`.hp-people`, `.hp-people-scroll` patterns); copies
  side by side, wrapping on a phone; the keeper ringed (design token ring) with "Keep", others "Extra"; a tap
  (single click) keeps; a double click / double tap (two taps within 300 ms on the same copy) opens. The dock
  button is the design's primary `Button`, disabled at 0.

- [ ] **Step 1: Write the failing tests** (mockApi): `shows the head counts and the keep line`;
  `shows "Still checking N photos." while unchecked`; `a tap keeps that copy` (calls `keepCopy`, the ring moves);
  `double click opens the copy`; `Skip for now moves the group under Skipped for now and Decide now brings it
  back`; `Not duplicates calls notDuplicates and refreshes`; `Move all opens the preview with its lines and
  buttons`; `the ExifTool line shows when exiftool is false`; `confirming trashes and the page asks again`;
  `a stale preview shows the message and the new preview`; `the dock button is disabled with nothing to move`;
  `the menu has Duplicates after People`; `no title attributes on the page` (no tooltips).
- [ ] **Step 2: Run** `pnpm --filter @home/homepix-web test duplicates app-menu` — Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** `pnpm --filter @home/homepix-web test && pnpm --filter @home/homepix-web typecheck` —
  Expected: PASS.
- [ ] **Step 5: Commit** `homepix: the Duplicates page`.

### Task 10: In a real browser, and the docs

**Files:**
- Modify: `apps/homepix/server/tests/serve_for_e2e.py` (plant, after indexing: an exact copy of a photo in
  `Copies/`, and a near copy — the same photo saved smaller with a different date over an hour away from no one,
  the extra with a GPS the keeper lacks — with phashes/vectors planted so they're found; their ids in E2E_INFO
  `dups`)
- Create: `apps/homepix/web/e2e/duplicates-changes.spec.ts`; `playwright.config.ts`: a "dups-changes" project
  after "faces-changes" (it uses Undo too)
- Modify: `docs/apps/homepix/REQUIREMENTS.md` (PIX-8.3 to the new keeper rule; PIX-8.4 "Move all"), the spec's
  `Status:` (built, waiting for the owner's check), `docs/ARCHITECTURE.md` (the duplicates package, ExifTool),
  `docs/TODO.md`, `docs/ROADMAP.md`, `docs/GLOSSARY.md` if it lacks keeper/extra
- Test: the spec file

- [ ] **Step 1: Write the e2e test**: ☰ → Duplicates shows 2 groups and "1 extra copy" counts right; tapping the
  extra of the exact pair makes it Keep; Move all → the dialog lists "Location from …" for the near pair's keeper
  → Move 2 files to Trash → the page says no duplicates and the timeline has 2 fewer; ☰ → Undo brings both back;
  at a phone size (390×844) the copies wrap and the dock is reachable.
- [ ] **Step 2: Run** `pnpm --filter @home/homepix-web exec playwright test` — Expected: FAIL first (no planting),
  then PASS after the planting and any fixes. Look at a screenshot of the page at both sizes (synthetic
  library only).
- [ ] **Step 3: Update the docs** listed above.
- [ ] **Step 4: Run** all suites: `uv run pytest -q && uv run ruff check .`, `pnpm --filter @home/homepix-web
  test`, typecheck, Playwright, `pnpm lint` — Expected: PASS.
- [ ] **Step 5: Commit** `homepix: duplicates, checked in a browser; docs`.
