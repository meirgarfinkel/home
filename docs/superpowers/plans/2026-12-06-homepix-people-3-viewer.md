# People, slice 3: faces in the viewer — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** In the viewer, a Faces button shows a box on each face of the photo. A tap on a box names the face or fixes it. The info panel lists the people in the photo.

**Architecture:** A new read endpoint gives one item's faces, with the same face shape the People pages use. In the viewer, the boxes are drawn inside the Stage's transformed layer, so they follow zoom and pan. Their lines and labels are scaled back by the inverse of the layer's scale. Taps on a box open a dialog: the name field, or what can be done with a named face. Each change goes through the existing people POSTs, so it lands in the journal and Undo shows it. The info panel's People row is built from the same faces.

**Tech Stack:** FastAPI + SQLite (server), React 19 + `@home/design` + `@use-gesture/react` (web), pytest, Vitest.

**Spec:** `docs/superpowers/specs/2026-12-04-homepix-people-design.md`, slice 3: "A Faces button shows a box on each face; a tap on a box: an unnamed face asks who it is; a named one offers "Ann's photos", "Not Ann", "Someone else…", "No one I know". The info panel lists the people in the photo." Ported from the old homepix: `ui/views/viewer.py` (boxes and labels, the N key), `ui/main_window.py` `_face_menu` and `load_photo_faces`.

## Global Constraints

- **No hover tooltips.** Every word is visible text. An icon-only control (Faces) carries only its accessible name, the same as Back and Info.
- **Wording:** "Faces" (the button). "Who is this?" is the label under an unnamed box and the title of its dialog. The named-face actions are "Ann's photos", "Not Ann", "Someone else…" and "No one I know". The info row's label is "People". A photo without faces shows nothing (the owner, 2026-12-06: "if no faces don't have anything").
- **Which faces show:** every face of the item's fingerprint with `hidden = 0`, as the old app's `load_photo_faces` did. Background faces show too.
- **Changes:** only through the existing `/api/people/name`, `/not` and `/hide`, so each one is in the journal and Undo can take it back.
- **The owner's photos are never opened.** Tests use synthetic face prints and drawn images only.
- **Licence:** everything is in `apps/` (AGPL-3.0).

## Review Focus

1. **Zoom and pan.** With a photo zoomed and panned, each box stays on its face, and its line stays about 2 px on screen. Task 2 has a test for this.
2. **Swiping to the next photo.** The previous photo's boxes never show on the new one, not even for a moment. Task 2 has a test for this.
3. **Typing a name with N in it** ("Nora") in the dialog doesn't turn the boxes off. Task 3 has a test for this.
4. **Videos and photos without faces.** A video has no boxes and no Faces button. A photo without faces shows nothing (no boxes, no note), and the info panel has no People row. Task 2 has a test for this.
5. **A faces request that fails** (the server is busy, or the item is gone): the viewer keeps working, and simply shows no boxes. Task 2 has a test for this.

---

### Task 1: An item's faces (server)

**Files:**
- Modify: `apps/homepix/server/homepix_server/people/pages.py` (add `item_faces`)
- Modify: `apps/homepix/server/homepix_server/people/api.py` (`_reading`: the new route)
- Test: `apps/homepix/server/tests/test_people_pages.py`, `apps/homepix/server/tests/test_people_api.py`

**Interfaces:**
- Produces:
  - `pages.item_faces(index: Index, item_id: int) -> list[dict] | None`. It returns None when there is no such item. Otherwise it returns faces in the shape `{"id", "item", "x", "y", "w", "h", "person", "name"}`, with `item = item_id`, ordered left to right by x.
  - `GET /api/item/{item_id}/faces` returns `{"faces": [...]}`, or a 404 with "No such photo."

- [ ] **Step 1: Write the failing tests**

In `test_people_pages.py`:

```python
def test_a_photos_faces_left_to_right_named_or_not_hidden_ones_left_out(tmp_path):
    index = with_photos(tmp_path, "p0", "p1")
    right = put(index, like(1, 0), "p0", px=120, x=0.6)
    left = put(index, like(2, 0), "p0", px=120, x=0.1)
    hidden = put(index, like(3, 0), "p0", px=120, x=0.3)
    put(index, like(1, 1), "p1", px=120)  # another photo's
    name(index, [right], "Ann")
    with index.tx(items=False) as db:
        db.execute("UPDATE faces SET hidden = 1 WHERE id = ?", (hidden,))
    item = index.item_at(index.libraries()[0].id, "p0.jpg").id
    got = pages.item_faces(index, item)
    assert [(f["id"], f["name"], f["item"]) for f in got] == [(left, None, item), (right, "Ann", item)]
    assert pages.item_faces(index, 9999) is None
```

If `put` doesn't take `x`, add an `x` keyword to `faces_helpers.put`, defaulting to the current value.

In `test_people_api.py`:

```python
def test_a_photos_faces(server):
    client, index, ann, _ = server
    item = index.item_at(index.libraries()[0].id, "2024/IMG_0.jpg").id
    got = client.get(f"/api/item/{item}/faces", headers=OWNER).json()
    assert [(f["id"], f["name"]) for f in got["faces"]] == [(ann[0], "Ann")]
    assert client.get("/api/item/9999/faces", headers=OWNER).status_code == 404
```

- [ ] **Step 2: Run them and see them fail.** Run `uv run pytest -q apps/homepix/server/tests/test_people_pages.py apps/homepix/server/tests/test_people_api.py -k "photos_faces"`. Expected: FAIL. `item_faces` doesn't exist yet, and the route returns 404 for every item.
- [ ] **Step 3: Implement `item_faces`.**
  - Read the item's fingerprint from `items`.
  - Select the faces with that fingerprint and `hidden = 0`, ordered by x.
  - Add the names with `_names`.
  - Hold `index.lock` only around the queries.
- [ ] **Step 4: Implement the route.** It runs `asyncio.to_thread(pages.item_faces, ...)`, and returns a 404 with "No such photo." when the result is None.
- [ ] **Step 5: Run the tests and see them pass.** Run the same command. Expected: PASS. Then run `uv run pytest -q && uv run ruff check .`, which should be all green.
- [ ] **Step 6: Commit.** Message: "homepix: a photo's faces for the viewer".

### Task 2: Faces on the photo (web)

**Files:**
- Modify: `apps/homepix/web/src/api.ts` (add `getItemFaces`)
- Create: `apps/homepix/web/src/viewer/FaceBoxes.tsx`, which draws the boxes and their labels
- Modify:
  - `apps/homepix/web/src/viewer/Stage.tsx`: an `overlay` prop, drawn inside `.hp-stage__layer`, with `--hp-unscale` set on the layer;
  - `apps/homepix/web/src/viewer/Viewer.tsx`: the faces state and the fetch, plus the N key;
  - `apps/homepix/web/src/viewer/ViewerChrome.tsx`: the Faces control and the info panel's People row;
  - `apps/homepix/web/src/viewer/viewer.css`.
- Test: `apps/homepix/web/test/viewer-faces.test.tsx` (new; mock the API with `mockApi`, as `who.test.tsx` does)

**Interfaces:**
- Consumes: `GET /api/item/{id}/faces` (Task 1).
- Produces:
  - `getItemFaces(id: number): Promise<{ faces: Face[] }>`.
  - `FaceBoxes({ faces, onPick }: { faces: Face[]; onPick: (f: Face) => void })`. Each box is a `<button>` named after the face ("Ann", or "Who is this?"). It is positioned in percent of the layer (`left: x*100%`…). The visible label sits under the box.
  - `Stage`'s new prop is `overlay?: React.ReactNode`. The layer's style gets `--hp-unscale: 1/scale`, and the box's border width and label font size are multiplied by it.
  - The Viewer has new props:
    - `version?: number`: the faces are asked for again when it changes;
    - `onPeopleChange?: (done: Promise<unknown>) => Promise<void>`;
    - `onPerson?: (id: number) => void`.
  - App passes `version`, `afterChange` and `(id) => go(\`/person/${id}\`)`.
- Behaviour:
  - Whether the boxes show is remembered in `localStorage` as `homepix.faces` (`"1"` or `"0"`; off by default).
  - The N key (no modifiers, and the focus not in a text field) turns the boxes on and off.
  - On a computer, the Faces Pebble (lucide `ScanFace`) sits in the viewer's bar between Info and ☰. On a phone, it is the first icon in the bottom row.
  - The faces belong to the item they were asked for: they show only while `faces.item === at.id`.
  - Videos ask for no faces and show no Faces control.
  - A failed request shows no boxes.
  - Named boxes have a white line, and unnamed ones the accent text colour (`#efb08c`, the design token). Each box has a dark outer line, as the old app's did.

- [ ] **Step 1: Write the failing tests** in `viewer-faces.test.tsx`:
  - `"Faces shows a box on each face, named or Who is this?"`: open `/photo/1`, where `/api/item/1/faces` gives two faces, Ann's and an unnamed one. Press Faces. Expect the buttons "Ann" and "Who is this?", and the visible text "Who is this?".
  - `"N turns the boxes on and off, and it's remembered"`: press `n`, and the boxes show, with `localStorage["homepix.faces"] === "1"`. Press it again, and they are gone.
  - `"the last photo's faces never show on the next"`: show faces on photo 1. Go to photo 2, whose faces request never resolves. Expect no "Ann" button.
  - `"no faces or a failed request: nothing shown, and the viewer still works"`: when `/api/item/1/faces` gives `{faces: []}`, and when it gives a 500, expect no box button and no other text about faces, and that the Info button still opens the info.
  - `"a video has no Faces button"`.
  - `"the boxes are inside the zoomed layer, their line scaled back"`: render a `Stage` with `size {w:4000,h:3000}`, `box {w:400,h:300}` and an overlay. Expect the overlay inside `.hp-stage__layer`, and the layer's `--hp-unscale` to be `"10"`.
  - `"the info panel lists the people in the photo"`: with faces Ann, Bob and an unnamed one, open the info. Expect the label "People", with links "Ann" and "Bob" to `/person/1` and `/person/2`. With no named faces, there is no "People".
- [ ] **Step 2: Run them and see them fail.** Run `pnpm --filter @home/homepix-web test -- viewer-faces`. Expected: FAIL, because there is no Faces control.
- [ ] **Step 3: Implement it all** as described in Interfaces and Behaviour. For the info panel's People row, each named person appears once, sorted by name. Each is an `<a href="/person/{id}">` whose click calls `onPerson`. The row is left out when there is nobody to list.
- [ ] **Step 4: Run them and see them pass,** then run the whole page suite and the typecheck: `pnpm --filter @home/homepix-web test && pnpm --filter @home/homepix-web typecheck`. Everything should pass.
- [ ] **Step 5: Commit.** Message: "homepix: faces on the photo in the viewer, and who's in it in the info".

### Task 3: A tap on a box names or fixes it (web)

**Files:**
- Create: `apps/homepix/web/src/viewer/FaceDialog.tsx`
- Modify: `apps/homepix/web/src/viewer/Viewer.tsx` (it opens the dialog from `onPick`, and asks for the faces again after a change)
- Test: `apps/homepix/web/test/viewer-faces.test.tsx`

**Interfaces:**
- Consumes:
  - `nameFaces`, `notThem` and `hideFaces` from `api.ts`;
  - `NameField` (from `people/NameField.tsx`, with the names from `usePeople(version)`);
  - the Viewer's `onPeopleChange` and `onPerson` (Task 2).
- Produces: `FaceDialog({ face, names, onClose, onChange, onPerson })`.
  - `onChange(done: Promise<unknown>)` is called with the request.
  - An unnamed face: the dialog is titled "Who is this?" and has the NameField (autofocus, names offered as they're typed), with Cancel and Name. Enter names it.
  - A named face: the dialog is titled with the name, and has buttons:
    - "Ann's photos" calls `onPerson(face.person)`;
    - "Not Ann" calls `notThem([id], person)`;
    - "Someone else…" swaps the buttons for the NameField, titled "Who is this?", leaving out their own name;
    - "No one I know" calls `hideFaces([id])`;
    - and Cancel.
  - Every action closes the dialog.
  - My call: a dialog, not the old app's menu by the box. The design's Menu needs a design-system trigger, and a dialog's buttons are easier to tap on a phone.

- [ ] **Step 1: Write the failing tests:**
  - `"a tap on an unnamed face asks who it is, and Enter names it"`: open "Who is this?", type `Nora{Enter}`, and expect `sent("/api/people/name")` to equal `{faces: [7], name: "Nora"}`. The boxes must still be on. That checks that the N in "Nora" didn't turn them off (Review Focus 3).
  - `"a named face: Ann's photos opens her page"`, which leads to the path `/person/1`.
  - `"a named face: Not Ann, No one I know"`: they send `{faces: [5], person: 1}` to `/not`, and `{faces: [5]}` to `/hide`.
  - `"a named face: Someone else… names it another"`: type `Bob{Enter}`, which sends `{faces: [5], name: "Bob"}` to `/name`.
  - `"after a change the faces are asked for again, and Undo shows"`: the `/api/item/1/faces` route is called again after the POST, and `/api/changes/last` is asked for again.
- [ ] **Step 2: Run them and see them fail.** Run `pnpm --filter @home/homepix-web test -- viewer-faces`. Expected: FAIL, because nothing opens on a tap.
- [ ] **Step 3: Implement `FaceDialog` and wire it into the Viewer** as described in Interfaces.
- [ ] **Step 4: Run them and see them pass,** then run the whole page suite, the typecheck and `pnpm lint`. Everything should be green.
- [ ] **Step 5: Look at it at phone size and at computer size.** Use the e2e synthetic library, with a face put on a drawn photo (a Playwright e2e test, `e2e/viewer-faces.spec.ts`): open the photo, press Faces, tap the box, name it, and see the name under the box. The owner's photos are never opened.
- [ ] **Step 6: Update the docs.**
  - REQUIREMENTS: PIX-2.8 and 2.9 no longer say "still to come" for faces, and the status line covers PIX-7.3's boxes.
  - The spec's Status line.
  - The TODO.
- [ ] **Step 7: Commit.** Message: "homepix: a tap on a face in the viewer names it or fixes it".
