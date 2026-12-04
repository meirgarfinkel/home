# homepix people, slice 1: faces in new photos — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Faces are found in every photo the old homepix never read, and recognized as the people already named,
in the background, so search finds named people in new photos too.

**Architecture:** The old homepix's face finder (`core/ai/faces.py`) and recognizing (`core/people.py`:
`load_faces` … `auto_assign`) ported into a new `homepix_server/people/` package over the new index (faces keyed by
fingerprint). A background `FaceReader` (shaped like search's `Reader`) reads unread photos from their originals
at 1,024 px and recognizes after each batch. The old app's "already read" marks and face sizes come in once.

**Tech Stack:** Python 3.13, OpenCV (`opencv-python-headless`) YuNet + SFace, numpy, SQLite.

**Spec:** `docs/superpowers/specs/2026-12-04-homepix-people-design.md`

## Global Constraints

- The old app's numbers, unchanged: FACE_SCORE 0.85, MIN_FACE_PX 36 (at WORK_SIZE 1,024), FACE_READ_PX 112,
  FACE_READ_MAX 4,096, ASSIGN_SIM 0.55, ASSIGN_MARGIN 0.08, ASSIGN_MIN_PX 80, SMALL_ASSIGN_SIM 0.65,
  SMALL_ASSIGN_MARGIN 0.15, RECOGNIZE_K 3, NOT_THEM_OTHERS 200, CLUSTER_SIM 0.40, MAYBE_SIM 0.40,
  BACKGROUND_SHARE 1/3.
- Model files: `face_detect.onnx` (232,589 bytes, sha256 8f2383e4…2552fa4) and `face_embed.onnx` (38,696,353 bytes,
  sha256 0ba9fbfa…7c34e79) from the old app's pinned URLs, in `<data dir>/models/`.
- Videos are not read for faces; Live Photos are (their still).
- Licences: `apps/` AGPL-3.0, adapted from the old homepix (GPL-3.0, same author) with the header note.
- Never the owner's photos in tests: synthetic images and synthetic face prints.
- The timeline stays quick: the reader's queries are short and use the index lock briefly.

## Review Focus

1. A library drive unplugged while faces are being read: its photos are skipped, not marked read, and read once
   it's back.
2. A photo that can't be decoded: marked read (no faces) so it isn't tried at every pass; the rest go on.
3. The same photo in two places (one fingerprint): read once, its faces stored once.
4. The model files missing and no network: the app runs, the reader says why and tries again later.
5. Recognizing while the owner is using the app: the timeline and search stay quick (the 75,000-face recognize
   doesn't hold the index lock for seconds).

---

### Task 1: The index keeps which photos were read for faces, and each face's size

**Files:**
- Modify: `apps/homepix/server/homepix_server/db.py` (VERSION 7, a FACES_READ migration; new Index methods)
- Modify: `apps/homepix/server/homepix_server/search/oldlibrary.py` (a second, once-per-folder import of marks)
- Test: `apps/homepix/server/tests/test_faces_db.py`, `tests/test_search_oldlibrary.py`, `tests/test_db.py`

**Interfaces:**
- Produces: `FaceRow` gains `px: float | None = None` (last field, default None).
  `Index.unread_for_faces(limit: int) -> list[tuple[int, str]]` (item id, fingerprint; photos and Live Photos,
  readable, not left out, not in `faces_read`, newest first, one per fingerprint).
  `Index.put_faces(fingerprint: str, faces: list[FaceRow]) -> None` (adds them and marks the fingerprint read, one
  transaction, `items=False`). `Index.faces_changed() -> int` (a counter bumped by put_faces and by any face
  write). `oldlibrary.bring_in_face_marks(index) -> dict[int, int]` (library id → photos marked read).

- [ ] **Step 1: Write the failing tests**
  - `test_photos_not_read_for_faces_come_newest_first_once_per_fingerprint`: three photo items (two sharing a
    fingerprint) and a video → `unread_for_faces(10)` has the two fingerprints, newest first, no video.
  - `test_putting_faces_marks_the_photo_read`: `put_faces("f1", [FaceRow(..., px=120.0)])` → not in unread,
    `SELECT px FROM faces` is 120.0; `put_faces("f2", [])` also marks f2 read.
  - `test_the_old_apps_read_marks_and_face_sizes_come_in_once` (oldlibrary): old db with `faces_done` 1 for q1
    and 0 for q2, faces with `px`; after `bring_in(index)` then `bring_in_face_marks(index)`: q1 is read, q2 isn't,
    the face's px matches; a second call returns `{}`. The old schema in the test gains `faces_done` (it has it) and
    the faces rows a px value.
  - `test_db.py`: version expectations become 7.
- [ ] **Step 2: Run them, see them fail** (`uv run pytest -q tests/test_faces_db.py tests/test_search_oldlibrary.py tests/test_db.py`)
- [ ] **Step 3: Implement**: migration `ALTER TABLE faces ADD COLUMN px REAL; CREATE TABLE faces_read
  (fingerprint TEXT PRIMARY KEY) WITHOUT ROWID;`. `unread_for_faces` walks `items INDEXED BY items_timeline`
  with `kind IN ('photo','live')`, `error IS NULL`, `hidden = 0`, `NOT EXISTS` in faces_read, LIMIT (as
  `unread_fingerprints`). `bring_in_face_marks` uses kv `oldapp-faces:{lib id}`, opens the old file read-only,
  sets px by `(fingerprint, x, y, w, h)` and inserts faces_read for `faces_done = 1` fingerprints known to the
  index, marking done in the same transaction; an unplugged library is left for later.
- [ ] **Step 4: Run them, see them pass**; whole server suite green.
- [ ] **Step 5: Commit** `homepix: the index keeps which photos were read for faces`

### Task 2: The face finder

**Files:**
- Create: `apps/homepix/server/homepix_server/people/__init__.py`, `people/finder.py`, `people/rules.py`
- Modify: `search/model.py` (MODELS gains the two face files), `pyproject.toml` + `uv.lock`
  (`opencv-python-headless`, pinned), `docs/adr/0024-faces-with-opencv.md`
- Test: `apps/homepix/server/tests/test_people_finder.py`

**Interfaces:**
- Produces: `rules.py` holds the Global Constraints' numbers by the old names. `class Finder` with
  `Finder(models_dir: Path)` (ensures both files, raises `ModelMissing`) and
  `find(img: Image.Image, path: Path | None) -> list[Found]`, `Found = (x, y, w, h, score, emb: np.ndarray[128],
  px: float)` (box as fractions, emb unit length, px the size read at).

- [ ] **Step 1: Write the failing tests**
  - `test_small_faces_are_read_from_a_bigger_decode`: the old test, ported (fake detector and recognizer on a
    synthetic 4,096 × 3,072 grey JPEG): the 40 px face read from the bigger decode with its box scaled, the 200 px
    one from the 1,024 image; px values; boxes as fractions.
  - `test_faces_under_36_px_are_ignored`: a fake detector giving a 30 px and a 50 px face → one found.
  - `test_a_photo_with_no_face_has_none` (real models, skipped unless present): a synthetic gradient → `[]`.
- [ ] **Step 2: Run, see them fail.**
- [ ] **Step 3: Implement** by porting `Faces.find`/`_bigger`/`_bgr` (the mirror-averaged print,
  `unit_vectors`), with `load_photo` from `media/photos.py`.
- [ ] **Step 4: Run, see them pass**; `uv run ruff check .`.
- [ ] **Step 5: Commit** `homepix: finding faces (the old homepix's finder)`

### Task 3: Recognizing

**Files:**
- Create: `apps/homepix/server/homepix_server/people/recognize.py`
- Test: `apps/homepix/server/tests/test_people_recognize.py`

**Interfaces:**
- Consumes: Task 1's faces table (with px), `rules.py`.
- Produces: `load_faces(db, where, params, should_stop) -> (rows, embs)` (rows as dicts with id, fingerprint,
  x, y, w, h, score, person_id, locked, not_person, px), `reference_faces(db)`, `likeness_to(...)`,
  `auto_assign(index, write=True, should_stop=...) -> int | list[tuple[int, int]]`,
  `auto_assign_if_changed(index, should_stop=...) -> int`. "One person once per photo" is once per fingerprint.
  Reads under the index lock in one go, computes without it, writes in one short `tx(items=False)` (only faces
  still unnamed and unlocked are written, so a naming meanwhile wins).

- [ ] **Step 1: Write the failing tests** (ported, with faces put straight into the table and names given by
  setting `person_id` and `locked = 1`):
  - `test_recognizing_compares_with_named_faces_only_and_small_ones_only_when_clear` (the old test's vectors and
    expectations).
  - `test_one_person_once_per_photo`: two unnamed faces in one fingerprint both like Ann → only the more alike one.
  - `test_not_them_marks_keep_a_face_from_being_recognized` (a face with `not_person` = Ann stays unnamed).
  - `test_recognizing_again_only_when_faces_or_names_changed` and
    `test_recognizing_stopped_partway_tags_nothing_and_runs_again` (ported).
  - `test_forty_thousand_faces_recognized_quickly`: 42,000 synthetic faces, 100 people with 200 named each →
    `auto_assign` under 10 s, and the index lock held under 0.3 s at a time (measure by a thread timing
    `index.months()` calls meanwhile).
- [ ] **Step 2: Run, see them fail.**
- [ ] **Step 3: Implement** by porting `load_faces`, `reference_faces`, `likeness_to`, `_train_classifier`,
  `_not_them_model`, `_doubtful` (for slice 2), `faces_state`, `auto_assign`, `_auto_assign`.
- [ ] **Step 4: Run, see them pass.**
- [ ] **Step 5: Commit** `homepix: recognizing named people in more faces`

### Task 4: Reading faces in the background

**Files:**
- Create: `apps/homepix/server/homepix_server/people/reader.py`
- Modify: `apps/homepix/server/homepix_server/app.py` (create_app gains `faces: FaceReader | None`; built by
  default with `Finder(models_dir)`; started in lifespan; `after_pass` also brings in the face marks and wakes it)
- Test: `apps/homepix/server/tests/test_people_reader.py`

**Interfaces:**
- Consumes: Tasks 1–3.
- Produces: `FaceReader(index, finder: Callable[[], Finder])` with `read_some(limit=16) -> int`, `start()`,
  `stop()`, `wake()`, `problem: str | None`; after a batch that added faces, `auto_assign_if_changed`.

- [ ] **Step 1: Write the failing tests** (a fake finder returning set faces per file name; synthetic JPEGs):
  - `test_new_photos_get_their_faces_and_named_people_are_recognized` (an Ann named in one photo; a new photo
    with a face like hers is read and becomes Ann; search for Ann finds it).
  - `test_an_unplugged_library_is_left_for_later` (its photos stay unread; read once the folder is back).
  - `test_a_photo_that_cant_be_decoded_is_marked_read_and_the_rest_go_on`.
  - `test_a_missing_model_is_said_and_tried_again_later` (`problem` set, nothing marked read).
- [ ] **Step 2: Run, see them fail.**
- [ ] **Step 3: Implement** like `search/reader.py` (os.nice(10), RETRY 600 s, woken after each pass); each photo
  resolved through `info.resolve` (never outside its library), decoded with `load_photo(path, 1024)`.
- [ ] **Step 4: Run, see them pass**; the whole server suite, then the e2e and speed Playwright suites.
- [ ] **Step 5: Commit** `homepix: faces in new photos are found in the background`

### Task 5: The docs

- [ ] ARCHITECTURE (the people package, tables, the reader), REQUIREMENTS "Built so far" (faces found in new
  photos, PIX-7.3's start), the spec's Status, TODO, SESSION-LOG; `pnpm lint`; commit `docs: faces in new photos`.
