# homepix people, slice 2: the People pages — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The old homepix's people screens on the page, on computers and phones: ☰ → People (Who is this?, then
everyone named), a person's photos and faces, naming with the follow-up, rename, merge, forget, "Not Ann",
"Someone else…", "No one I know", all in the same Undo/Redo as file changes.

**Architecture:** The old `core/people.py` (groups, follow-up, portraits, the `plan_*` changes) is ported into
`homepix_server/people/` over the new index. A people change is one operation in the journal with one `people`
step, as in the old app: `before = {"old": state, "new": state}`, applied in the transaction that marks the step
finished, undone by applying `old`. The pages are React pages beside Search, using the timeline's grid for a
person's photos and a new face grid for faces.

**Tech Stack:** Python 3.13, FastAPI, numpy, SQLite; React, React Aria (`@home/design`), Vitest, Playwright.

**Spec:** `docs/superpowers/specs/2026-12-04-homepix-people-design.md` (slice 2)

## Global Constraints

- The old app's rules and numbers, unchanged (`people/rules.py`): CLUSTER_SIM 0.40, MAYBE_SIM 0.40, ASSIGN_SIM
  0.55, FOLLOW_UP_FACES 10, FOLLOW_UP_UNSURE 5, ASSIGN_MIN_PX 80, BACKGROUND_SHARE 1/3; a portrait from faces
  0.06–0.40 of the photo's width with score ≥ 0.9; face pictures 160 px, a square of 1.6 × the face's longer side,
  kept inside the photo.
- The old app's words, unchanged: "Who is this?", "Is this Ann?", "Name them" / "Name 3 faces", "Skip",
  "No one I know", "Most like ticked", "No pictures of Ann here", "Tick the faces of one person and type their
  name.", "Someone new?", "Might be Ann.", "Looks like Ann.", "Tick the ones that are Ann, then press Enter.",
  "Tick the faces that aren't them.", "Not Ann", "Someone else…", "Ann's photos", "Ann's faces", "Rename…",
  "Same person as…", "Forget Ann…", "Forget Ann? Their faces become unnamed. Undo brings them back.",
  "Everyone's been named, or there's no one to ask about yet.", "No one named yet.", journal summaries as in
  `people_actions.py` ("Named 3 faces Ann", "Took 2 faces away from Ann", "Renamed Ann to Anna", …).
- No hover tooltips; nothing named without the owner's tick, except by recognizing.
- Never a SAVEPOINT or rollback on the shared index connection (other threads write through it): what a change
  would recognize is worked out over the loaded rows with the change laid over them.
- The index lock held briefly: faces are read a page at a time (`load_faces_paged`).
- Never the owner's photos in tests: synthetic images, synthetic face prints.
- Licences: `apps/` AGPL-3.0, adapted from the old homepix with the header note.

## Review Focus

1. A face named, then Undo, then Redo: faces, people and "Not them" marks exactly as before each time, including
   faces recognized because of the naming.
2. Naming while the face reader is recognizing in the background: the owner's naming wins (a locked face is
   never overwritten), and nothing is lost.
3. Merging Ann into Anna, then Undo: Ann is back with her own faces and marks, and those that said "not Ann" say so
   again.
4. A face picture whose photo's drive is unplugged, or whose photo was deleted: a plain placeholder, not a broken
   page.
5. A name typed with spaces around it or in another case than an existing person: it is that person (trimmed;
   exact match as the old app) — not a second person who looks the same.

---

### Task 1: People changes, journaled and undoable

**Files:**
- Create: `apps/homepix/server/homepix_server/people/naming.py`
- Modify: `people/recognize.py` (`auto_assign` and a new `doubtful` take an `overlay`), `fileops.py` (a `people`
  step: done, undone, recovered)
- Test: `apps/homepix/server/tests/test_people_naming.py`

**Interfaces:**
- Produces, in `naming.py` (ported from the old `core/people.py`, the same rules):
  `plan_name(index, face_ids, name) -> dict | None`, `plan_not(index, face_ids)`, `plan_confirm(index, yes, no,
  name)`, `plan_hide(index, face_ids)`, `plan_rename(index, pid, name)`, `plan_merge(index, pids, into)`,
  `plan_forget(index, pid)`: each the step `{"action": "people", "src": None, "dst": None, "before": {"old": …,
  "new": …}}` or None when nothing changes; `apply(db, state)`; `person_id(db, name) -> int | None`.
- `recognize.auto_assign(index, write=True, should_stop=…, overlay: dict | None = None)`: overlay is
  `{"faces": {face id: [person, locked, hidden, (not person)]}, "people": {...}}` laid over the loaded rows
  (person, locked, hidden, not_person) before working out; `recognize.doubtful(index, pid, overlay) -> list[int]`
  (the old `_doubtful`).
- `fileops`: step action `people`; `run` applies `before["new"]` with `naming.apply` in the transaction that marks
  it finished; `inverse` gives `{"action": "people", "before": {"old": new, "new": old}}`; `recover` marks an
  unfinished `people` step skipped. `changes.submit("people", summary, plan)` runs them.

- [ ] **Step 1: Write the failing tests** (faces put straight into the table, `tests/faces_helpers.py`):
  - `test_naming_faces_names_them_and_what_it_makes_recognizable`: Ann named on two faces → both `locked=1`,
    and an unnamed face like them (≥ 0.55) becomes Ann, `locked=0`, in the same step.
  - `test_undo_and_redo_of_a_naming_put_everything_back`: run `plan_name` through `fileops.run`; `fileops.undo`
    → the faces table and people table equal their rows before; `fileops.redo` → equal to after.
  - `test_not_them_unnames_remembers_and_unnames_the_doubtful` (old `plan_not`: the face's `not_person` is Ann,
    and a face recognized as Ann that the mark now says isn't her is unnamed).
  - `test_confirm_names_the_yes_and_marks_the_no` (old `plan_confirm`).
  - `test_rename_to_someone_elses_name_merges` and `test_merge_then_undo_brings_ann_back_with_her_marks`
    (Review Focus 3).
  - `test_forget_unnames_their_faces_and_undo_brings_them_back`.
  - `test_a_name_with_spaces_is_the_same_person` (" Ann " names Ann, no second person; Review Focus 5).
  - `test_planning_never_rolls_back_another_threads_write`: while `plan_name` works out what it recognizes, a
    second thread puts faces for a new photo (`put_faces`); afterwards they're there.
  - `test_the_reader_never_overwrites_a_naming` (Review Focus 2): `auto_assign` computed before a naming, written
    after it: the named face keeps its name (the write's guard).
- [ ] **Step 2: Run them, see them fail** (`uv run pytest -q tests/test_people_naming.py`).
- [ ] **Step 3: Implement** by porting `_faces_now`, `_plan_change`, `_remember_who_it_isnt`,
  `_add_knock_on_changes` (with the overlay instead of the SAVEPOINT), `_as_step`, `apply`, `person_id`,
  `_new_person` and the `plan_*`; the step and its undo in `fileops`.
- [ ] **Step 4: Run them, see them pass**; whole server suite green.
- [ ] **Step 5: Commit** `homepix: naming people, journaled and undoable`

### Task 2: What the People pages show, and face pictures

**Files:**
- Create: `apps/homepix/server/homepix_server/people/pages.py`, `people/pictures.py`
- Test: `apps/homepix/server/tests/test_people_pages.py`

**Interfaces:**
- Produces, in `pages.py` (ported): `FOREGROUND` (by fingerprint), `cluster_unnamed(index)`,
  `who_groups(index, min_faces=2) -> list[dict]` (each `{"tier": "new"|"maybe"|"known", "like": name | None,
  "faces": [face]}`), `follow_up(index, name) -> list[face]`, `different_first(embs, quality)`,
  `by_likeness(index, face_ids, to_ids) -> list[int]`, `named_people(index) -> list[{"id", "name", "photos",
  "face": face | None}]` (portrait cached by (person, face count)), `person_faces(index, pid) -> list[face]`
  (least like them first), `person_items(index, pid) -> list[int]` (item ids, one per fingerprint, newest first,
  readable and not left out), `unnamed_left(index) -> bool`. A face, to the page: `{"id", "item", "x", "y", "w",
  "h", "person": id | None, "name": str | None}`; `item` is an item id with that fingerprint.
- `pictures.py`: `face_picture(index, thumbs_dir, face_id) -> Path | None`: a 160 px WebP square around the face
  (the old `_face_square`), cut from the original decoded at 1,600 px, kept in
  `<thumbs_dir>/faces/<fp[:2]>/<fp>-<box hash>-160.webp`; None when the photo can't be reached (unplugged,
  gone, undecodable).

- [ ] **Step 1: Write the failing tests:**
  - `test_groups_are_look_alikes_biggest_first_never_two_from_one_photo` (synthetic prints: 3 A-like faces in 3
    photos, 2 B-like in 2 others, and a fourth A-like face in the same photo as one of the A's → groups of sizes
    [3, 2] first, and the fourth A never in the A group).
  - `test_a_group_like_someone_named_says_so` (tier "known" with `like` = "Ann" at ≥ 0.55, "maybe" at ≥ 0.40).
  - `test_background_faces_arent_asked_about` (a face under a third of the biggest in its photo, or px < 80).
  - `test_follow_up_offers_maybes_then_the_least_sure` (≤ 10 maybes, then ≤ 5 recognized least like them).
  - `test_people_most_photographed_first_with_a_usual_size_portrait`.
  - `test_someones_faces_least_like_them_first` and `test_most_like_ticked_orders_by_likeness`.
  - `test_a_face_picture_is_cut_once_and_kept` (synthetic 1,200 × 900 JPEG; a second call doesn't open the
    photo) and `test_a_face_picture_of_an_unplugged_photo_is_none` (Review Focus 4).
- [ ] **Step 2: Run, see them fail.**
- [ ] **Step 3: Implement** by porting `cluster_unnamed`, `who_groups`, `follow_up`, `different_first`,
  `by_likeness`, `portrait`, `named_people`, `person_faces`, `face_thumb` (photo id → fingerprint).
- [ ] **Step 4: Run, see them pass.**
- [ ] **Step 5: Commit** `homepix: who to ask about, people and face pictures`

### Task 3: The people API

**Files:**
- Create: `apps/homepix/server/homepix_server/people/api.py`
- Modify: `app.py` (registered beside search's; the changes queue passed in)
- Test: `apps/homepix/server/tests/test_people_api.py`

**Interfaces:**
- Consumes: Tasks 1 and 2.
- Produces (for everyone the gatekeeper lets in, POSTs only from the page, as Delete):
  - `GET /api/people` → `{"who": number of groups | null (none to ask about), "people": [{"id", "name",
    "photos", "face"}]}`
  - `GET /api/people/who` → `{"groups": [...], "names": [str]}`; `GET /api/people/follow-up?name=` → `{"faces"}`
  - `GET /api/people/{id}/faces` → `{"name", "faces"}`; `GET /api/people/{id}/photos` → the search result's
    shape (`groups` by month, keys "YYYY-MM", titles null, `total`), so the page shows it as a search
  - `GET /api/faces/{id}/picture` → the WebP (immutable cache), 404 when None
  - `POST /api/people/like {"faces": [id], "to": [id]}` → `{"faces": [id]}` (Most like ticked)
  - `POST /api/people/name {"faces", "name"}`, `/not {"faces", "person"}`, `/confirm {"yes", "no", "name"}`,
    `/hide {"faces"}`, `/api/people/{id}/rename {"name"}`, `/{id}/merge {"into"}`, `/{id}/forget` → `{"ok",
    "done"}`, each a change through the queue (waits as Delete does) with the old app's summary.
- [ ] **Step 1: Write the failing tests** (TestClient on a synthetic index): each GET's shape; naming through
  the API then `POST /api/changes/undo` puts the faces back and `/api/changes/last` says "Named 2 faces Ann";
  a 400 for an empty name; a 404 for an unknown person; a POST without the page's Origin refused.
- [ ] **Step 2: Run, see them fail.** **Step 3: Implement.** **Step 4: Run, see them pass**; whole suite.
- [ ] **Step 5: Commit** `homepix: the people API`

### Task 4: The People page and a person's photos

**Files:**
- Create: `apps/homepix/web/src/people/PeoplePage.tsx`, `people/PersonPage.tsx`, `people/people.css`,
  `people/usePerson.ts`; Modify: `src/api.ts`, `src/App.tsx`, `src/timeline/AppMenu.tsx`
- Test: `apps/homepix/web/test/people.test.tsx`

**Interfaces:**
- Pages: `/people` (☰ → People), `/person/<id>` (their photos, the timeline's grid as SearchPage does, opening
  the viewer which walks them), `/person/<id>/faces` (Task 5), `/who` (Task 5). The bar on them as on Settings:
  the logo (home), the title, the menu.
- People page: the "Who is this?" tile first while `who` isn't null ("N to name" / "all named"), then each
  person: their round face picture, name, "N photos"; a tap opens their photos. On a person's page: buttons
  "Ann's faces", "Rename…", "Same person as…" (hidden when no one else is named), "Forget Ann…" (a Dialog with
  the old wording). Rename and Same person as use a Dialog with the name field of Task 5.
- After any people change: the page reloads its data and the menu's last change (Undo shows it).

- [ ] **Step 1: Write the failing tests** (fetch mocked as the other page tests): the menu has People; the People
  page lists people most photographed first with "12 photos"; the Who is this? tile says "3 to name"; Forget asks
  first and posts only after Yes; Rename to an existing name posts it (the server merges).
- [ ] **Step 2: Run, see them fail.** **Step 3: Implement.** **Step 4: Run, see them pass**; `pnpm typecheck`.
- [ ] **Step 5: Commit** `homepix: the People page and a person's photos`

### Task 5: Who is this?, the follow-up, and a person's faces

**Files:**
- Create: `apps/homepix/web/src/people/FaceGrid.tsx`, `people/NameField.tsx`, `people/WhoPage.tsx`,
  `people/FacesPage.tsx`; Modify: `apps/homepix/server/tests/serve_for_e2e.py` (synthetic faces: a named Ann with
  3 faces, a group of 3 unnamed look-alikes, drawn face images); Create: `apps/homepix/web/e2e/people.spec.ts`
- Test: `apps/homepix/web/test/who.test.tsx`

**Interfaces:**
- `FaceGrid`: face pictures as square tiles, a tap ticks (a tick mark shows), nothing ticked to start; a
  placeholder tile when the picture is 404.
- `NameField`: a TextField ("Their name") with the matching names under it as buttons (starts-with first, then
  contains, case ignored, at most 6); a tap on one picks it; Enter names.
- Who is this? (the old WhoView): one group at a time; the hint with the tier ("Someone new? ", "Might be Ann. ",
  "Looks like Ann. ") and "N more groups after this" / "the last group"; a "known" group has the name filled in;
  "Name 3 faces" names the ticked; "Skip" (skipped groups come back when all were skipped); "No one I know" hides
  the ticked, or all when none is ticked; "Most like ticked". After naming: "Is this Ann?" with the follow-up,
  "Tick the ones that are Ann, then press Enter.", "Name N faces" (confirm: ticked yes, rest untouched) and
  "No pictures of Ann here" (confirm: ticked yes, the rest no); skipped when the follow-up is empty.
- A person's faces (the old PersonFaces): "Ann's faces (N)", "Tick the faces that aren't them.", "Not Ann",
  "Someone else…" (the name field in a Dialog), "No one I know", "Most like ticked"; a long press (touch) or
  double-click opens the face's photo in the viewer.

- [ ] **Step 1: Write the failing tests** (`who.test.tsx`): the first group shows with nothing ticked; ticking two
  and typing "Ann" + Enter posts name with those two ids; then "Is this Ann?" shows the follow-up; "No pictures of
  Ann here" posts confirm with yes = ticked, no = the rest; Skip shows the next group; "Not Ann" on Ann's faces
  posts not. `people.spec.ts` (e2e, synthetic): ☰ → People → Who is this? → tick → "Ann" → Enter → Undo in the
  menu → the group is back.
- [ ] **Step 2: Run, see them fail.** **Step 3: Implement.** **Step 4: Run, see them pass**; then every
  Playwright suite.
- [ ] **Step 5: Commit** `homepix: Who is this? and fixing someone's faces`

### Task 6: The docs

- [ ] ARCHITECTURE (people naming in the journal, the pages, the API), REQUIREMENTS "Built so far" (PIX-2.3,
  7.4, 7.5), GLOSSARY (any new names), the spec's Status, TODO, SESSION-LOG; `pnpm lint`; commit
  `docs: the People pages`.
