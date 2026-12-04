# homepix search Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** One search box in homepix that finds photos by people, taken date and description, combined, with the
old homepix's people, faces and search readings brought in.

**Architecture:** The server gets a `search/` package: reading the words (rules), the image/text model (MobileCLIP
S0 via onnxruntime, adapted from the old app), a background reader that reads photos from their 256 px
thumbnails, the in-memory matrix that scores a phrase, and one-time import of the old app's
`<library>/.homepix/library.db`. New tables are keyed by fingerprint. `GET /api/search?q=` returns groups in the
timeline's item shape; the page shows them with the timeline's grid and walks them in the viewer.

**Tech Stack:** Python 3.13, FastAPI, SQLite, NumPy, onnxruntime (new), Pillow; React + Vite, Vitest, Playwright.

**Spec:** `docs/superpowers/specs/2026-12-04-homepix-search-design.md`

## Global Constraints

- Everything typed must hold: every named person in the photo, taken on that date, looks like the description.
- Taken date = `items.taken` (`media/dates.py`); stand-in dates count like any other (the owner's call).
- "5/4/2026" is May 4 (month first, US order).
- Photos dated `file-modified` match a date only in their own group, last: "Date guessed from when the file changed".
- A photo with no date never matches a date. Hidden items (`hidden = 1`) and unreadable ones (`error`) are never found.
- Description matches are judged against the whole library's scores for the phrase: clear ≥ median + 2.0 × spread,
  possibly related ≥ median + 1.0 × spread, at most 8 possibly related; spread = max(1.4826 × MAD, 0.005); under
  8 readings in the library, everything scored is a clear match, best first.
- The phrase vector = unit(embed(text) + embed("a photo of " + text)).
- Under 200 ms per search on the server for 60,000 photos; bounded memory (vectors held as float16, scored in chunks).
- The old app's database is opened read-only (`file:...?mode=ro`, `uri=True`); never written.
- Never open the owner's real photos; tests use synthetic images and a synthetic old database.
- Copy adapted from the old homepix carries `# Adapted from homepix (GPL-3.0, same author).` under the AGPL SPDX line;
  all code in `apps/homepix/` (AGPL-3.0), nothing in `packages/`.
- Model files in `<data_dir>/models/` with the old app's names, URLs, sizes and SHA-256 (`~/dev/homepix/homepix/core/ai/models.py`).
- No hover tooltips; the phone's search icon is named for screen readers only (the icon-only exception).
- Names follow `docs/GLOSSARY.md`; user-facing copy below is exact.

## Review Focus

1. A first name shared by two people ("Which Meir?") must not silently pick one — test in Task 3.
2. A search typed while photos are still being read: results cover what's read, with the progress line — test in Task 6.
3. The search model files missing and no network: names and dates still work alone; a description gives the
   problem text, never unfiltered results — test in Task 6.
4. A photo moved or renamed after the import keeps its readings and faces (fingerprint keys) — test in Task 1.
5. An old database from a library whose photos aren't all in the new index: unmatched ones skipped, counted,
   nothing fails; a second start doesn't import twice — test in Task 2.

---

### Task 1: The tables and the index's methods for search

**Files:**
- Modify: `apps/homepix/server/homepix_server/db.py` (a `SEARCH` migration, `VERSION = 6`, `Index` methods)
- Test: `apps/homepix/server/tests/test_search_db.py`

**Interfaces:**
- Produces (on `Index`):
  - `put_vectors(pairs: list[tuple[str, bytes]]) -> None` — fingerprint, 512 float16 bytes; replaces.
  - `vectors() -> tuple[list[str], np.ndarray]` — fingerprints and an (n, 512) float16 matrix.
  - `vectors_changed() -> int` — a counter bumped by every `put_vectors` (in memory), for reloading.
  - `unread_fingerprints(limit: int) -> list[str]` — fingerprints of readable, not hidden items without a vector, newest first, distinct.
  - `reading_progress() -> tuple[int, int]` — (readable not-hidden items with a vector, all readable not-hidden items).
  - `person_id(name: str) -> int` — the person with that name, created if new.
  - `people() -> list[tuple[int, str]]`.
  - `add_faces(rows: list[FaceRow]) -> None`; `FaceRow` dataclass: `fingerprint, x, y, w, h, score, emb: bytes | None, person_id: int | None, locked: int, hidden: int, not_person: int | None`.
  - `search_candidates(person_ids: list[int], where: str, args: list) -> list[Candidate]` — readable not-hidden items whose fingerprint has a face (not hidden) of every person in `person_ids`, and matching the extra SQL `where` on `items` (from Task 3's `DateFilter.sql()`); `Candidate` dataclass: `id, fingerprint, taken, taken_source, month`.
  - `items_in_order(ids: list[int]) -> MonthItems` — the timeline's shape, in the order given.

- [ ] **Step 1: Write the failing tests** (a temp index; items upserted with `ItemRow` as `test_db.py` does)

```python
def test_a_fresh_index_and_a_version_5_one_both_have_the_search_tables(tmp_path): ...
    # user_version == 6; tables search_vectors, people, faces exist after opening a v5 file made with the v5 SCRIPT
def test_vectors_are_kept_by_fingerprint_so_a_moved_photo_keeps_them(tmp_path):
    # put_vectors([("f1", v)]); move the item (delete row, upsert same fingerprint at a new rel_path)
    # unread_fingerprints(10) == []; vectors()[0] == ["f1"]
def test_unread_fingerprints_skip_hidden_and_unreadable_items(tmp_path): ...
def test_reading_progress_counts_read_and_all(tmp_path):  # (1, 3) with one of three read
def test_person_id_is_one_per_name(tmp_path):  # person_id("Ann") twice → same id
def test_candidates_need_every_person(tmp_path):
    # photo A has Ann and Bo, B has Ann only → search_candidates([ann, bo], "1", []) ids == [A]
def test_hidden_faces_dont_count_for_a_person(tmp_path): ...
def test_items_in_order_keeps_the_order_given(tmp_path):  # ids [3, 1, 2] → .ids == [3, 1, 2], fingerprints match
```

- [ ] **Step 2: Run them; they fail** — `cd apps/homepix/server && uv run pytest tests/test_search_db.py -q` → FAIL (no tables / no methods).

- [ ] **Step 3: Implement.** Migration text (added to every `open_db` branch, and a `version == 5` branch):

```sql
CREATE TABLE search_vectors (fingerprint TEXT PRIMARY KEY, vec BLOB NOT NULL);
CREATE TABLE people (id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE);
CREATE TABLE faces (
    id INTEGER PRIMARY KEY, fingerprint TEXT NOT NULL, x REAL, y REAL, w REAL, h REAL, score REAL, emb BLOB,
    person_id INTEGER REFERENCES people(id) ON DELETE SET NULL,
    locked INTEGER NOT NULL DEFAULT 0, hidden INTEGER NOT NULL DEFAULT 0, not_person INTEGER
);
CREATE INDEX faces_fingerprint ON faces (fingerprint);
CREATE INDEX faces_person ON faces (person_id) WHERE person_id IS NOT NULL;
```

`remove_library` also deletes the kv key `oldapp-search:{library_id}`.

- [ ] **Step 4: Run them; they pass**, then `uv run pytest -q` → all pass.
- [ ] **Step 5: Commit** — `git commit -m "homepix: tables for search readings, people and faces"`

### Task 2: Bringing in the old app's people, faces and readings

**Files:**
- Create: `apps/homepix/server/homepix_server/search/__init__.py` (empty), `apps/homepix/server/homepix_server/search/oldlibrary.py`
- Modify: `apps/homepix/server/homepix_server/__main__.py` (call it on a background thread at start)
- Test: `apps/homepix/server/tests/test_search_oldlibrary.py`

**Interfaces:**
- Consumes: Task 1's `Index.put_vectors`, `person_id`, `add_faces`, `FaceRow`; `drives.locate(drive_id, rel_root)`.
- Produces: `bring_in(index: Index) -> dict[int, ImportCount]` — for each library folder not yet done (kv `oldapp-search:{id}` unset) whose `<root>/.homepix/library.db` exists; marks it done. `ImportCount` dataclass: `readings, people, faces, unmatched`. A library whose drive is unplugged is left for the next start (not marked).

- [ ] **Step 1: Write the failing tests.** A helper `old_library_db(path, photos, people, faces)` makes a file with the old schema (columns: photos `id, path, size, mtime, qhash, kind, taken, taken_source, moment, duration, clip, faces_done, error, error_reader, keywords, description, details_done, sha256, phash, width, height`; people `id, name`; faces `id, photo_id, x, y, w, h, score, emb, px, person_id, locked, hidden, not_person`).

```python
def test_readings_people_and_faces_come_in_by_fingerprint(tmp_path):
    # old photo qhash == the new item's fingerprint; clip = 512 float16
    # counts == ImportCount(readings=1, people=1, faces=2, unmatched=0); a named and an unnamed face both in
def test_photos_not_in_the_new_index_are_skipped_and_counted(tmp_path):  # unmatched == 1, nothing raised
def test_it_runs_once_per_library_folder(tmp_path):  # second bring_in(index) == {}; faces not doubled
def test_the_same_name_in_two_library_folders_is_one_person(tmp_path): ...
def test_the_old_file_is_not_changed(tmp_path):  # bytes and mtime of library.db unchanged afterwards
def test_a_library_without_an_old_database_is_marked_done(tmp_path): ...
```

- [ ] **Step 2: Run; they fail** (`No module named homepix_server.search`).
- [ ] **Step 3: Implement `bring_in`.** Open read-only; map `photos.id → qhash` for rows whose qhash is an indexed fingerprint; copy `clip` (skip NULL) via `put_vectors`; people by name via `person_id`; faces with `person_id` mapped (old id → new id), `emb` and flags as they are. One transaction per library; log `"brought in from the old homepix: %d readings, %d people, %d faces (%d photos not in the library)"`. In `__main__.py`, after the index is opened, run it on a daemon thread named `"old-search"` (search works meanwhile).
- [ ] **Step 4: Run; they pass**; whole suite passes.
- [ ] **Step 5: Commit** — `"homepix: bring in the old app's people, faces and search readings"`

### Task 3: Reading the words

**Files:**
- Create: `apps/homepix/server/homepix_server/search/words.py`
- Test: `apps/homepix/server/tests/test_search_words.py`

**Interfaces:**
- Produces:
  - `read(text: str, names: list[str], today: dt.date) -> Reading`
  - `Reading` dataclass: `people: list[str]` (full names, in typed order), `which: list[Which]`, `dates: DateFilter | None`, `words: str` (the description, filler dropped, "" if none), `parts: list[str]` (for the line: names, the date as typed but tidied, `'"on a boat"'`).
  - `Which` dataclass: `word: str, names: list[str]`.
  - `DateFilter` dataclass: `text: str` (tidied, e.g. "May 4, 2026", "2023 to 2025"), `ranges: list[tuple[str, str]]` (half-open `taken` bounds 'YYYY-MM-DD HH:MM:SS'), `yearly: list[tuple[str, str]]` (half-open 'MM-DD' bounds for a date without a year); `sql() -> tuple[str, list]` — a condition on `items.taken` (absolute: `taken >= ? AND taken < ?` OR'd; yearly: `substr(taken, 6, 5) >= ? AND substr(taken, 6, 5) < ?`).

- [ ] **Step 1: Write the failing tests** (names = `["Meir Garfinkel", "Yedida Garfinkel", "Meir Cohen", "Ann Lee", "May Stone"]` unless said)

```python
def test_full_names_any_case_and_the_rest_is_the_description():
    r = read("meir garfinkel and yedida garfinkel on a boat in 2026", NAMES, TODAY)
    assert r.people == ["Meir Garfinkel", "Yedida Garfinkel"]
    assert r.words == "boat"
    assert r.dates.text == "2026" and r.dates.ranges == [("2026-01-01 00:00:00", "2027-01-01 00:00:00")]
    assert r.parts == ["Meir Garfinkel", "Yedida Garfinkel", "2026", '"boat"']
def test_a_first_name_alone_when_only_one_has_it():  # "yedida" → ["Yedida Garfinkel"]
def test_a_shared_first_name_asks_which():  # "meir" → people == [], which == [Which("meir", ["Meir Garfinkel", "Meir Cohen"])]
def test_one_letter_off_is_forgiven_in_names_of_five_letters_or_more():  # "yedidah garfinkel" → Yedida; "an lee" → no person
def test_joiners_between_names(): # "ann lee & yedida", "ann lee, yedida", "ann lee with yedida" → both
@pytest.mark.parametrize("text, ranges", [
    ("may 4, 2026", [("2026-05-04 00:00:00", "2026-05-05 00:00:00")]),
    ("May 4 2026", ...same), ("4 May 2026", ...same), ("2026-05-04", ...same), ("5/4/2026", ...same),
    ("may 2026", [("2026-05-01 00:00:00", "2026-06-01 00:00:00")]), ("5/2026", ...same), ("2026-05", ...same),
    ("in 2026", [("2026-01-01 00:00:00", "2027-01-01 00:00:00")]),
    ("2023 to 2025", [("2023-01-01 00:00:00", "2026-01-01 00:00:00")]), ("2023-2025", ...same),
    ("between 2020 and 2022", [("2020-01-01 00:00:00", "2023-01-01 00:00:00")]),
    ("may to july 2026", [("2026-05-01 00:00:00", "2026-08-01 00:00:00")]),
])
def test_dates(text, ranges): assert read(text, NAMES, TODAY).dates.ranges == ranges
def test_a_day_without_a_year_is_every_years():  # "may 4" → ranges [], yearly [("05-04", "05-05")]
def test_a_month_without_a_year_is_every_years():  # "july" → yearly [("07-01", "08-01")]
def test_may_followed_by_a_year_is_a_date_even_with_a_may_among_the_names():  # "may 2026" → people [], dates set
def test_a_name_that_is_a_month_alone_is_the_person():  # "may stone" → ["May Stone"], dates None
def test_a_bad_date_is_left_as_words():  # "2/30/2026" → dates None, words "2/30/2026"
def test_only_filler_leaves_no_description():  # "photos of ann lee" → words ""
def test_sql_for_a_yearly_date():  # DateFilter.sql() → ("(substr(taken, 6, 5) >= ? AND substr(taken, 6, 5) < ?)", ["05-04", "05-05"])
```

- [ ] **Step 2: Run; they fail.**
- [ ] **Step 3: Implement.** Order: dates first only where a month word is followed by a day or a year, or the token is numeric (so "May Stone" stays a name); then names, longest first over word sequences (full names, then a unique first name, then one-edit matches for words of ≥ 5 letters); joiners `and & , with` between names are dropped; the rest minus filler (`on in at a an the of photos pictures photo picture with and`) is the description. Filler list and typo check are the builder's (spec).
- [ ] **Step 4: Run; they pass.**
- [ ] **Step 5: Commit** — `"homepix: reading a search's names, dates and description"`

### Task 4: The search model

**Files:**
- Create: `apps/homepix/server/homepix_server/search/model.py` (adapted from old `core/ai/models.py` + `clip.py`), `apps/homepix/server/homepix_server/search/tokens.py` (adapted from old `core/ai/clip_tokens.py`)
- Modify: `apps/homepix/server/pyproject.toml` (`onnxruntime`, pinned, via `uv add`)
- Test: `apps/homepix/server/tests/test_search_model.py`

**Interfaces:**
- Produces:
  - `ensure_models(folder: Path, names: list[str]) -> None` — raises `ModelMissing(str)` (message: the plain reason) when a file can't be had; downloads with size and SHA-256 checks into `name + ".part"`, then renames.
  - `class ImageModel: __init__(folder: Path); embed(img: PIL.Image.Image) -> np.ndarray` (512 float32, unit length; input expected 256×256, else centre-cropped and resized as the old code).
  - `class TextModel: __init__(folder: Path); phrase(text: str) -> np.ndarray` (unit(embed(text) + embed("a photo of " + text))).
  - Session options as the old `_ort_session` (half the CPUs, telemetry off).

- [ ] **Step 1: Write the failing tests**

```python
def test_a_file_with_the_wrong_checksum_is_refused(tmp_path, monkeypatch):  # urlopen faked; ModelMissing; no .part left
def test_present_files_are_not_downloaded_again(tmp_path, monkeypatch):  # right size already → urlopen never called
def test_the_tokenizer_matches_the_old_apps(tmp_path):  # skipif the old models folder is absent: same ids for "a photo of a boat"
@pytest.mark.skipif(not REAL_MODELS.exists(), reason="the model files aren't on this computer")
def test_a_red_square_is_closer_to_red_than_to_a_dog():  # synthetic 256 px red image; phrase("red") · v > phrase("a dog") · v
```

`REAL_MODELS = Path(platformdirs.user_data_dir("homepix")) / "models"`.

- [ ] **Step 2: Run; they fail.**
- [ ] **Step 3: Implement** by adapting the old code (headers per Global Constraints); `uv add onnxruntime` in `apps/homepix/server`.
- [ ] **Step 4: Run; they pass** (the real-model test runs here: the files are present).
- [ ] **Step 5: Commit** — `"homepix: the search model (MobileCLIP S0), adapted from the old app"`

### Task 5: Reading photos for search in the background

**Files:**
- Create: `apps/homepix/server/homepix_server/search/reader.py`
- Modify: `apps/homepix/server/homepix_server/app.py` (start/stop with the indexer in `lifespan`), `apps/homepix/server/homepix_server/indexer.py` (wake the reader after a pass)
- Test: `apps/homepix/server/tests/test_search_reader.py`

**Interfaces:**
- Consumes: `Index.unread_fingerprints`, `Index.put_vectors`; `thumbs.path(folder, fingerprint, 256)`; an image model with `embed(img) -> np.ndarray`.
- Produces: `class Reader: __init__(index: Index, thumbs_dir: Path, model: Callable[[], ImageModelLike]); start(); stop(); wake(); read_some(limit: int = 64) -> int` (how many read; a fingerprint whose thumbnail isn't made yet is skipped this round). The model is made on first need (so a missing model doesn't stop the app; the reader then waits and retries on the next wake). Runs at lowered priority (`os.nice(10)` on its thread where supported, as the old `lower_priority`). `Indexer` gets an optional `on_pass: Callable[[], None]` it calls after each pass.

- [ ] **Step 1: Write the failing tests** (a fake model returning a fixed unit vector; synthetic items with thumbnails made by `thumbs.make`)

```python
def test_photos_with_thumbnails_are_read_and_stored(tmp_path):  # read_some() == 2; reading_progress() == (2, 2)
def test_a_photo_without_its_thumbnail_waits(tmp_path):  # read_some() == 0; progress (0, 1)
def test_a_broken_thumbnail_does_not_stop_the_others(tmp_path):  # one corrupt file: the other is read
def test_a_missing_model_leaves_the_app_running(tmp_path):  # model() raises ModelMissing → read_some() == 0, no raise
```

- [ ] **Step 2: Run; they fail.**
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run; they pass**; whole suite passes.
- [ ] **Step 5: Commit** — `"homepix: read photos for search from their thumbnails, in the background"`

### Task 6: Searching

**Files:**
- Create: `apps/homepix/server/homepix_server/search/engine.py`
- Test: `apps/homepix/server/tests/test_search_engine.py`

**Interfaces:**
- Consumes: Tasks 1, 3, 4.
- Produces:
  - `class Search: __init__(index: Index, text_model: Callable[[], TextModelLike]); run(text: str, today: dt.date | None = None) -> Found`
  - `Found` dataclass: `parts: list[str]`, `which: list[Which]`, `groups: list[Group]`, `total: int`, `reading: tuple[int, int]`, `problem: str | None`, `nothing: str | None`.
  - `Group` dataclass: `key: str` (`"matches"`, `"related"`, `"guessed"`, or a month `"YYYY-MM"`), `title: str | None`, `ids: list[int]`.
  - `nothing_found(r: Reading) -> str`.
- Behaviour:
  - Vectors loaded with `Index.vectors()`, reloaded when `vectors_changed()` moved; scored in chunks of 32,768 rows (float16 → float32).
  - Candidates = `search_candidates(person ids, *dates.sql())` (no people and no dates: all readable not-hidden items).
  - With a description: scores over every vector in the library → median and spread → thresholds (Global Constraints) → kept to candidates with a vector → groups `matches` (title None) and `related` (title "Possibly related"), best first; date-guessed candidates (`taken_source == 'file-modified'` and a date filter) go to `guessed` (title "Date guessed from when the file changed"), best first, only those over the related bar.
  - Without a description: candidates newest first, grouped by month (key "YYYY-MM", title None), guessed ones in `guessed` at the end.
  - `which` non-empty: no groups (the page asks first).
  - The model can't be had and there's a description: no groups; `problem = "Search by description isn't ready yet: " + reason`.
  - `total` = ids across groups; `nothing` set when `total == 0` and no `which`.

- [ ] **Step 1: Write the failing tests** (a fake text model: `phrase(t)` = one-hot at `hash(t) % 512` normalised; items' vectors planted with `put_vectors`; 40 items so the median is meaningful)

```python
def test_a_description_finds_the_photos_that_stand_out():  # 3 planted "boat" vectors among 37 random → matches ids == those 3
def test_people_and_a_date_narrow_a_description():  # 2 boat photos, one with Ann in 2026 → "ann lee on a boat in 2026" → [that one]
def test_the_bar_is_the_whole_librarys_not_the_narrowed_photos():  # Ann's 5 photos are all mediocre boats → no matches
def test_names_and_dates_alone_are_newest_first_by_month(): # groups keys ["2026-05", "2026-03"]
def test_a_date_guessed_from_the_file_comes_last_under_its_heading(): ...
def test_a_shared_first_name_returns_which_and_no_groups(): ...
def test_nothing_found_says_what_was_searched():
    assert nothing_found(read("meir garfinkel and yedida garfinkel in 2026", NAMES, TODAY)) == \
        "No photos of Meir Garfinkel and Yedida Garfinkel together in 2026."
    assert nothing_found(read("boat", NAMES, TODAY)) == 'No photos of "boat".'
    assert nothing_found(read("ann lee on a boat", NAMES, TODAY)) == 'No photos of Ann Lee with "boat".'
def test_while_reading_it_says_how_far_and_searches_what_is_read():  # 2 of 5 read → reading == (2, 5), results from those 2
def test_a_missing_model_still_finds_names_and_dates_but_not_descriptions(): ...
def test_hidden_items_are_never_found(): ...
def test_a_search_of_60000_readings_takes_under_200_ms():  # random float16 vectors; best of 3 runs of run("boat") < 0.2 s
```

- [ ] **Step 2: Run; they fail.**
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run; they pass.**
- [ ] **Step 5: Commit** — `"homepix: search by people, date and description"`

### Task 7: The API and starting it all

**Files:**
- Modify: `apps/homepix/server/homepix_server/app.py` (`GET /api/search`, the reader in `lifespan`), `apps/homepix/server/homepix_server/__main__.py` (models folder `ctx.places.data_dir / "models"`), `apps/homepix/server/tests/serve_for_e2e.py` (fake models; seed people, faces and vectors for the synthetic library; write them into `E2E_INFO` as `search: {person, boat_ids, dated: {"2026-05-04": [ids]}}`)
- Test: `apps/homepix/server/tests/test_api_search.py`

**Interfaces:**
- Consumes: Task 6's `Search.run`, `Index.items_in_order`.
- Produces: `GET /api/search?q=<text>` → JSON:

```json
{"parts": ["Ann Lee", "2026", "\"boat\""], "which": [{"word": "meir", "names": ["Meir Cohen", "Meir Garfinkel"]}],
 "groups": [{"key": "matches", "title": null, "ids": [..], "kinds": "pl", "durations": {}, "fingerprints": [..], "shapes": [..]}],
 "total": 2, "reading": {"done": 54878, "total": 60678}, "problem": null, "nothing": null}
```

  `create_app` gains keyword arguments `search: Search` and `reader: Reader | None`. Open to every visitor of the tailnet (like the timeline), not owner-only. Empty `q` → 400 "Type something to search for.".

- [ ] **Step 1: Write the failing tests** (the app built as `test_api_timeline.py` does, with a fake text model)

```python
def test_search_returns_groups_in_the_timelines_shape(): ...
def test_an_empty_search_is_refused(): # 400
def test_a_phone_visitor_can_search(): ...
```

- [ ] **Step 2: Run; they fail.**
- [ ] **Step 3: Implement**, including `serve_for_e2e.py`'s seeding.
- [ ] **Step 4: Run; they pass**; `uv run pytest -q && uv run ruff check .` pass.
- [ ] **Step 5: Commit** — `"homepix: the search API"`

### Task 8: The search box and the results page

**Files:**
- Modify: `apps/homepix/web/src/api.ts` (`SearchResult` type, `search(q)`), `apps/homepix/web/src/App.tsx` (the field in the bar, the `/search` route, the viewer over results), `apps/homepix/web/src/timeline/Timeline.tsx` (an optional `title(key) => string | null` for group headings, scrubber left out when given)
- Create: `apps/homepix/web/src/search/SearchBox.tsx`, `apps/homepix/web/src/search/SearchPage.tsx`, `apps/homepix/web/src/search/useSearch.ts`, `apps/homepix/web/src/search/search.css`
- Test: `apps/homepix/web/test/search.test.tsx`, `apps/homepix/web/e2e/search.spec.ts`

**Interfaces:**
- Consumes: Task 7's JSON.
- Produces: `useSearch(q: string)` returning the same shape as `useTimeline()` (`{ data, items, want, refresh }`), its "months" being the groups (`month` = group key, `count` = ids length) and `items(key)` the group's `MonthItems`, so `TimelineView` and `Viewer` work unchanged on results. The viewer over results: `/photo/<id>` with history state `{ month: groupKey, search: q }`; App picks `useSearch` for the viewer when `search` is in the state.
- Copy (exact): the line under the field joins `parts` with " · " and ends " · N photos" (" · 1 photo"); "Which {Word}?" with a button per name, which reruns the search with that full name in place of the word; `reading.done < reading.total` → "Still reading {total − done} of {total} photos for search" (numbers with `toLocaleString("en-US")`); `nothing` and `problem` shown as given.
- On the computer: a `TextField` (design system) in the bar between the logo and the size buttons, Enter goes to `/search?q=...`. On a phone (`useTouch`): a search icon button (`aria-label="Search"`) that turns the bar into the field with a back arrow. On `/search` the field holds the search and the logo/back goes to the timeline.

- [ ] **Step 1: Write the failing Vitest tests** (fetch faked as `test/fetch.ts` does)

```tsx
test("the line says how the search was read", ...)  // "Ann Lee · 2026 · "boat" · 2 photos"
test("a shared first name asks which, and a tap searches that name", ...)  // "Which Meir?" → q becomes "Meir Cohen on a boat"
test("while reading it says how many are left", ...)  // "Still reading 5,800 of 60,678 photos for search"
test("nothing found says so", ...)
test("Possibly related has its heading", ...)
test("on a phone the search icon opens the field", ...)  // aria-label Search, no title attribute
```

- [ ] **Step 2: Run; they fail** — `pnpm --filter @home/homepix-web test`.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Write `e2e/search.spec.ts`** (with `E2E_INFO.search`): typing the seeded person's name and "boat" shows exactly the seeded ids; opening one, the viewer's next goes to the second result, Escape/Back returns to the results with the search kept; reload of `/search?q=...` shows the same; a phone run (the `pixel` project as `viewer.spec.ts`) opens the field from the icon.
- [ ] **Step 5: Run all** — `pnpm --filter @home/homepix-web test`, `typecheck`, `build`, `exec playwright test` → all pass.
- [ ] **Step 6: Commit** — `"homepix: the search box and its results"`

### Task 9: The docs

**Files:**
- Create: `docs/adr/0023-search.md` (rules not a model to read the words; the old app's data brought in by fingerprint; readings from thumbnails; vectors keyed by fingerprint)
- Modify: `docs/ARCHITECTURE.md` (the search package, tables, API), `docs/apps/homepix/REQUIREMENTS.md` ("Built so far": PIX-2.4, PIX-7.1), `docs/GLOSSARY.md` (if "search reading" is new), `docs/superpowers/specs/2026-12-04-homepix-search-design.md` (Status), `docs/TODO.md`, `docs/SESSION-LOG.md`

- [ ] **Step 1:** Write them so they say what's true now.
- [ ] **Step 2:** `pnpm lint` passes.
- [ ] **Step 3: Commit** — `"docs: search"`

Then the owner's check on the real library (the dev server on the real index): the import's log line, then a
few searches of their own. Merge only on their approval.
