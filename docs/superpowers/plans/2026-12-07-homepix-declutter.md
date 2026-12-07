# homepix Declutter Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** ☰ → Declutter: photos that may be junk, by kind, selected like "Who is this?", kept (remembered,
undoable) or moved to the Trash (undoable); and Duplicates' Move all button at its own size on the right on a
desktop.

**Architecture:** A scorer (`declutter/find.py`) ports the old app's `junk.py` onto the in-memory search readings
that `Search` already holds. Keep is a new index-only journal step, `kept`, like `apart`; Trash is the existing
trash plan. The page reuses the faces grid's ticking, made generic.

**Tech Stack:** Python 3.13, FastAPI, SQLite, numpy (server); React + TypeScript, Vitest, Playwright (page).

**Spec:** `docs/superpowers/specs/2026-12-07-homepix-declutter-design.md`

## Global Constraints

- Descriptions copied verbatim from `~/dev/homepix/homepix/core/junk.py` (`JUNK`, `KEEP`); `SHARPNESS = 100.0`;
  `JUNK_MIN = 0.6`. Phrase vectors from `TextModel.phrase` (the old `ClipText.query`).
- Section titles (verbatim): "Ads and flyers", "Screenshots", "Documents and receipts", "Memes and forwarded
  images", "Accidental shots"; keys `ads`, `screenshots`, `documents`, `memes`, `accidental`.
- Page copy (verbatim): title "Declutter"; count "N photos"; "Still reading N photos for search."; hint "Select
  photos, then keep them or move them to the Trash."; buttons "Keep N" and "Move N to Trash"; empty "Nothing
  here looks like clutter."; unplugged "N photos are on a drive that isn't plugged in."
- Journal summaries: "Kept N photos" / "Kept 1 photo"; "Deleted N photos" / "Deleted <name>" for one.
- Never listed: errors, hidden (left-out) items, photos with a named person (a face with `person_id` not null,
  `hidden = 0`), photos without a reading, kept fingerprints.
- No hover tooltips. Never open real photos: synthetic photos and stand-in readings only.
- Licence header `SPDX-License-Identifier: AGPL-3.0-or-later` on new files under `apps/`.

## Review Focus

1. **Search model not downloaded yet** → the page says so in words (the search page's "isn't ready yet" message)
   instead of failing. Test in Task 3.
2. **A photo already trashed or kept by the time the button is pressed** (two devices) → skipped quietly, the
   rest still go. Test in Task 3.
3. **Same-bytes copies** → keeping one hides both; trashing one leaves the other listed. Test in Task 2/3.
4. **A kept photo's file changes (details written)** → still kept. Test in Task 2.
5. **Undo after Keep** → the photos are listed again. Test in Task 3.

---

### Task 1: Remembering kept photos (index + journal step)

**Files:**
- Modify: `apps/homepix/server/homepix_server/db.py` (new `DECLUTTER` upgrade, `VERSION = 10`, upgrades list and
  its comment; `Index.kept_fingerprints()`)
- Modify: `apps/homepix/server/homepix_server/fileops.py` (the `kept` action everywhere `apart` is handled: the
  apply branch ~l.226, the index-only branches ~l.531, 693, 759, 904, 918; module docstring l.23)
- Modify: `apps/homepix/server/homepix_server/duplicates/keyed.py` (`declutter_kept` follows like `faces_read`)
- Test: `apps/homepix/server/tests/test_declutter_db.py`

**Interfaces:**
- Produces: table `declutter_kept (fingerprint TEXT PRIMARY KEY) WITHOUT ROWID`;
  `Index.kept_fingerprints() -> set[str]`; journal step
  `{"action": "kept", "src": None, "dst": None, "before": {"old": {"fps": [...], "kept": False}, "new": {"fps": [...], "kept": True}}}`
  (applying `new`: `kept` true inserts, false deletes; undo swaps old/new as for `apart`).

- [ ] **Step 1: Write the failing tests** (`test_declutter_db.py`, using `test_db.row` and an `Index` in
  `tmp_path`, `Changes` as `test_changes.py` does):
  - `test_a_new_index_has_declutter_kept`: `PRAGMA user_version == 10`, table exists.
  - `test_version_9_upgrades`: create at 9 (as `test_duplicates_db` does for 8), reopen, table exists.
  - `test_kept_step_keeps_and_undo_forgets`: submit a `kept` change for `["fpA"]`; `kept_fingerprints() == {"fpA"}`;
    undo → `set()`; redo → `{"fpA"}`.
  - `test_kept_follows_a_new_fingerprint`: kept `fpA`, item's fingerprint becomes `fpB`, `keyed.follow(db, "fpA",
    "fpB")` → `{"fpB"}`; with a second item still on `fpA` → `{"fpA", "fpB"}`.
- [ ] **Step 2: Run** `uv run pytest -q apps/homepix/server/tests/test_declutter_db.py` → FAIL (no table).
- [ ] **Step 3: Implement** the migration, `kept_fingerprints`, the `kept` action (a `_kept(db, state)` beside
  `_apart`), and the `follow` lines.
- [ ] **Step 4: Run** the new tests and `uv run pytest -q apps/homepix/server/tests/test_fileops.py
  apps/homepix/server/tests/test_duplicates_db.py` → PASS.
- [ ] **Step 5: Commit** "homepix declutter: kept photos are remembered, undoably".

### Task 2: Finding clutter

**Files:**
- Create: `apps/homepix/server/homepix_server/declutter/__init__.py`, `declutter/find.py`
- Modify: `apps/homepix/server/homepix_server/search/engine.py` (public `phrase` and `likeness`)
- Test: `apps/homepix/server/tests/test_declutter_find.py`

**Interfaces:**
- Consumes: `Index.kept_fingerprints()` (Task 1); `Index.search_candidates([], "1", [])`; `Index.reading_progress()`.
- Produces:
  - `Search.phrase(text: str) -> np.ndarray` (the text model's `phrase`; raises `ModelMissing` as `run` sees it).
  - `Search.likeness(vecs: np.ndarray) -> tuple[dict[str, int], np.ndarray]`: each current reading's
    fingerprint → row, and an (n, k) float32 matrix of every reading's dot product with each of the k vectors,
    chunked like `_scores` (factor `_scores`'s take-in into a shared `_current()`).
  - `declutter.find`: `JUNK: list[tuple[str, str, list[str]]]` (key, title, phrases), `KEEP: list[str]`,
    `SHARPNESS`, `JUNK_MIN`; `@dataclass Section(key: str, title: str, ids: list[int], fingerprints: list[str])`;
    `class Declutter(index: Index, search: Search)` with
    `sections() -> list[Section]` (kinds in `JUNK` order, empty ones left out, most likely first) and
    `ids_of(key: str) -> list[int]`. The phrase vectors are worked out on first use and kept.

- [ ] **Step 1: Write the failing tests** with `FakeText` and `Lib` from `test_search_engine.py` (readings: small
  noise, plus a strong slot for a phrase, e.g. `noise_toward("a screenshot of a phone", 0.5)`):
  - `test_a_screenshot_is_listed_under_screenshots`
  - `test_a_photo_of_people_is_not_listed` (strong on "people")
  - `test_most_likely_first` (two screenshots, 0.5 and 0.3 → that order)
  - `test_below_the_bar_is_not_listed`: a reading whose junk share is just under 0.6 (equal strength on one
    junk and one keep phrase → share ≈ 0.5) isn't listed.
  - `test_named_person_hidden_kept_and_unread_are_never_listed` (one each)
  - `test_same_bytes_copies_are_each_listed_and_kept_together`: two items, one fingerprint → both ids listed;
    keep the fingerprint → neither.
  - `test_odds_match_the_old_app`: for a fixed reading and fixed description vectors, the junk share equals the
    old formula `softmax(100 · m · D)` summed over junk rows (compute it in the test by hand).
  - `test_60000_readings_take_under_300_ms` (as search's speed test).
- [ ] **Step 2: Run** `uv run pytest -q apps/homepix/server/tests/test_declutter_find.py` → FAIL.
- [ ] **Step 3: Implement** `Search.phrase`, `Search.likeness`, and `declutter/find.py` (scoring as the old
  `junk_odds`: subtract the row max before `exp`; per-kind sums; argmax kind).
- [ ] **Step 4: Run** the new tests and `test_search_engine.py` → PASS.
- [ ] **Step 5: Commit** "homepix declutter: photos that may be junk, found from the search readings".

### Task 3: The API

**Files:**
- Create: `apps/homepix/server/homepix_server/declutter/api.py`
- Modify: `apps/homepix/server/homepix_server/app.py` (register beside `dups_api`, with the `search` it already
  builds)
- Test: `apps/homepix/server/tests/test_declutter_api.py`

**Interfaces:**
- Consumes: `Declutter` (Task 2), the `kept` step (Task 1), `fileops.plan_trash`, `fileops.with_companions`,
  `info.resolve`, `Changes.submit/wait/done/failure`.
- Produces:
  - `GET /api/declutter` → `{"sections": [{"key", "title", "ids", "fingerprints"}], "total": int, "unread": int,
    "problem": str | null}` (`unread` = all − read from `reading_progress`; `problem` = "Declutter isn't ready
    yet: <why>" on `ModelMissing`, with no sections).
  - `GET /api/declutter/{key}/photos` → the duplicates photos shape (`groups: [{key, title: None, ids, kinds,
    durations, fingerprints, shapes}]`, `total`), via `index.items_in_order`; 404 for an unknown key.
  - `POST /api/declutter/keep {"ids": [int]}` → `{"ok", "done"}`; one `kept` step for the ids' fingerprints not
    already kept; summary "Kept N photos".
  - `POST /api/declutter/trash {"ids": [int]}` → `{"ok", "done", "unplugged": int}`; one `trash` change of the
    resolvable ids (`with_companions`), summary "Deleted <name>" for one, else "Deleted N photos"; ids no longer
    in the index are skipped; 409 with the failure as Delete does.

- [ ] **Step 1: Write the failing tests** (fixture as `test_duplicates_api.py`: synthetic photos, `create_app`
  with `search=Search(index, FakeText)`, readings put so two photos are screenshots, one is people):
  - `test_list_sections_and_counts`
  - `test_keep_hides_and_undo_brings_back` (POST keep, list shrinks; `/api/changes/undo`, back; last change's
    summary "Kept 1 photo")
  - `test_trash_moves_to_the_trash_and_undo_restores` (file in the test's Trash; undo → file back, listed again)
  - `test_trash_skips_an_id_already_gone`
  - `test_photos_of_a_section_in_list_order`, `test_unknown_section_is_404`
  - `test_a_missing_model_says_so` (`Search(index, missing)` raising `ModelMissing("…")` → `problem` set, 200)
  - `test_posts_need_the_page_origin` (no Origin → 403, as the other POSTs)
- [ ] **Step 2: Run** → FAIL. **Step 3: Implement.** **Step 4: Run** `uv run pytest -q` and `uv run ruff check .`
  → all PASS.
- [ ] **Step 5: Commit** "homepix declutter: the API".

### Task 4: The page

**Files:**
- Create: `apps/homepix/web/src/TickGrid.tsx` (from `people/FaceGrid.tsx`'s tap / double click / long press)
- Modify: `apps/homepix/web/src/people/FaceGrid.tsx` (a thin wrapper over `TickGrid`)
- Create: `apps/homepix/web/src/declutter/DeclutterPage.tsx`, `declutter/declutter.css`
- Modify: `apps/homepix/web/src/api.ts`, `App.tsx` (route `/declutter`, title, `aside`, viewer walk via history
  state `junk: <key>` like `dup`), `timeline/AppMenu.tsx` ("Declutter" after "Duplicates")
- Modify: `apps/homepix/web/src/duplicates/DuplicatesPage.tsx` + `duplicates.css` (Move all's size)
- Test: `apps/homepix/web/test/declutter.test.tsx`, `test/app-menu.test.tsx`, `test/duplicates.test.tsx`

**Interfaces:**
- Consumes: the API of Task 3.
- Produces (api.ts): `type Clutter = {key: string; title: string; ids: number[]; fingerprints: string[]}`;
  `type Declutter = {sections: Clutter[]; total: number; unread: number; problem: string | null}`;
  `getDeclutter()`, `getClutterPhotos(key)`, `keepClutter(ids) -> Done`, `trashClutter(ids) -> Done & {unplugged: number}`.
  `TickGrid<T extends {id: number}>({items, ticked, onToggle, onOpen?, label: (t, i) => string, picture: (t) => ReactNode, className?})`.
  `DeclutterPage({version, thumbs, changed, onOpen: (id: number, key: string) => void})`.

Layout (my call, so a tap never moves the tiles): the head's last row has a fixed height; it shows the hint while
nothing is selected and the two buttons ("Keep N" left, "Move N to Trash" primary right) while something is. The
head doesn't scroll, so the buttons stay up top.

- [ ] **Step 1: Write the failing tests** (`declutter.test.tsx`, fetch stubbed as `duplicates.test.tsx` does):
  - sections render with "Screenshots · 2" headings and the count "3 photos"; nothing selected, the hint shown
  - a tap selects (aria-pressed) and shows "Keep 1" and "Move 1 to Trash"; a second tap unselects, hint again
  - "Move 2 to Trash" posts `{ids}` in list order to `/api/declutter/trash`, clears the selection, calls `changed`
  - "Keep 1" posts to `/api/declutter/keep`
  - a trash answer with `unplugged: 1` shows "1 photo is on a drive that isn't plugged in."
  - empty → "Nothing here looks like clutter."; `unread: 5` → "Still reading 5 photos for search."; `problem`
    shown as it is
  - double click calls `onOpen(id, key)`
  - `app-menu.test.tsx`: "Declutter" follows "Duplicates" and calls `onDeclutter`
  - `duplicates.test.tsx`: Move all's button has class `hp-dups-move` and sits in a dock with `hp-dock-end`
  - `who.test.tsx` / `people.test.tsx` unchanged and still passing (FaceGrid over TickGrid)
- [ ] **Step 2: Run** `pnpm --filter @home/homepix-web test` → the new ones FAIL.
- [ ] **Step 3: Implement.** Tiles: square, `/thumbs/<fp>-<size>.<ext>` with size chosen as Duplicates does for
  ~160 px; the ✓ and ring as `.hp-face-tile--ticked`. Duplicates: the dock gets `hp-dock-end` (`justify-content:
  flex-end`), the button `hp-dups-move` (`flex: none`); under `@media (pointer: coarse)` it stays full width.
- [ ] **Step 4: Run** the web tests, `pnpm --filter @home/homepix-web typecheck` if present, `pnpm lint` → PASS.
- [ ] **Step 5: Commit** "homepix declutter: the page; Duplicates' Move all at its own size".

### Task 5: In a browser, and the docs

**Files:**
- Modify: `apps/homepix/server/tests/serve_for_e2e.py` (after `_seed_search`: two photos not otherwise used get a
  strong "a screenshot of a phone" reading; their ids in `E2E_INFO` as `"clutter"`)
- Create: `apps/homepix/web/e2e/declutter.spec.ts`
- Modify docs: `docs/apps/homepix/REQUIREMENTS.md` (PIX-7.2: Keep remembered), `docs/GLOSSARY.md` (clutter,
  Declutter, kept), `docs/ARCHITECTURE.md` (the declutter module and the `kept` step, where duplicates' are),
  the spec's Status line.

- [ ] **Step 1: Write the e2e test:** ☰ → Declutter; the two planted photos under "Screenshots"; select one →
  "Keep 1"; press it → gone; ☰ Undo → back; select both → "Move 2 to Trash" → gone and the timeline total down
  by 2; ☰ Undo → back and the total as before; a double click opens the viewer and Back returns to Declutter.
  Desktop: Duplicates' Move all button is narrower than half the page and its right edge is the dock's.
- [ ] **Step 2: Run** `pnpm --filter @home/homepix-web exec playwright test e2e/declutter.spec.ts` → FAIL, then
  make it pass (the e2e runs after the duplicates one: both use Undo).
- [ ] **Step 3: Run everything** (CLAUDE.md's test list) → all PASS; screenshot the page at desktop and phone width
  on the synthetic library and look at both.
- [ ] **Step 4: Commit** "homepix declutter: in a browser; docs".
