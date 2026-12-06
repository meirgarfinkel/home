# homepix people: faces found, named and fixed, ported from the old homepix

Status: slice 1 (faces in new photos) merged (PR #24); slice 2 (the People pages) merged (PR #25); slice 3 (faces in the viewer) built on `phase3/people-viewer`, waiting for the owner's check.

Requirements: PIX-2.3 (people), PIX-7.3 (faces), PIX-7.4 (a group's order: sure faces first, varied; the follow-up),
PIX-7.5 (Who is this? order, background faces), PIX-2.9's people.

## Why

The owner, asked what they want from people: "Let's just port in what exists, it was 90% of what I wanted." The
old homepix's people work as the owner left them: faces found in every photo, named on a Who is this? page that
asks about the people in the most photos first, recognized in more photos as names are given, wrong matches
fixed, everything undoable. Search already brought in the old app's 57 people and 75,115 faces (ADR 0023); what's
missing is everything that happens after that: faces in new photos, naming, the pages.

## Goals

- Everything the old app did with faces and people, with the same rules and numbers, on the new stack (the page
  on computers and phones):
  - faces found in every new photo; recognized as the people named, by themselves;
  - a People page: Who is this?, then everyone named, most photographed first, each with their face;
  - a person's photos, and a person's faces (least like them first, where the wrong ones are);
  - Who is this?: one group of look-alike unnamed faces at a time, nothing ticked to start; Name them, Skip,
    No one I know, Most like ticked; after naming, the follow-up ("Is this Ann?");
  - rename, merge (the same person), forget; "Not Ann", "Someone else…", "No one I know";
  - face boxes in the viewer, a tap on one to name or fix it; people in the info panel;
  - every change in the same Undo/Redo as file changes.
- Names given here are what search finds at once.

## Non-goals

- New face models or new matching rules: the old app's, as they are (its numbers were tuned on this library).
- Start faces over (the old app's reset): not ported for now (destructive, rarely used); my call.
- Carrying faces in the library folder (PIX-1.5): later, with search's data.

## Anti-goals

- A face named without the owner saying so, except by the old app's recognizing rules.
- A change to people that Undo can't take back.
- Opening the owner's photos to check: tests use synthetic faces (drawn test images and synthetic face prints).

## How it's built

### Approaches

1. **Port the old app's code to the new stack, slice by slice** (chosen: the owner's "just port in what exists").
   The core (`core/ai/faces.py`, `core/people.py`, `core/config.py`'s face numbers, the face pictures in
   `core/thumbs.py`) comes over nearly as is, adapted to the new index (faces keyed by fingerprint, not photo id);
   the Qt screens become pages.
2. Rewrite with new models (InsightFace and the like): better on paper, but every name and number would need
   tuning again, and the 75,115 faces brought in would no longer compare. Dropped.

### Slices (each merged on its own, tried on the phone)

1. **Faces in new photos.** The face finder ported (YuNet to find, SFace to read, OpenCV, `opencv-python-headless`;
   the two model files already in `~/.local/share/homepix/models/`, pinned with their SHA-256 as the old app).
   A background reader (like search's) reads every photo not read for faces yet, newest first, from the original
   decoded at 1,024 px (a small face read again from a bigger decode, as the old app), at low priority. Which
   photos the old app already read comes in from its database (`photos.faces_done`, by fingerprint), so only new
   photos are read. After faces are added or names change, faces are recognized (`auto_assign`, skipped when
   nothing changed). Videos aren't read for faces (as the old app).
2. **People pages.** ☰ → People (my call: the bar has no room for more). Who is this? first (with how many
   groups are left), then everyone named; a person's photos (the timeline's grid, like a search for them); a
   person's faces; Who is this? with its follow-up; rename, merge, forget. Face pictures: a square around the face,
   160 px, cut once from the photo and kept by fingerprint and box. Each change is one operation in the journal
   (a `people` step holding the values before and after), so Undo and Redo work as for files.
3. **Faces in the viewer.** A Faces button shows a box on each face; a tap on a box: an unnamed face asks who it
   is; a named one offers "Ann's photos", "Not Ann", "Someone else…", "No one I know". The info panel lists the
   people in the photo.

### The rules (the old app's, unchanged)

- Found: detector score ≥ 0.85; faces under 36 px (at 1,024) ignored; a face under 112 px read again from a
  decode up to 4,096 px. A face print: 128 numbers, the face and its mirror image averaged.
- Recognized: the 3 most alike of someone's named faces average ≥ 0.55, and 0.08 more than anyone else (a face
  under 80 px: 0.65 and 0.15); not against a "Not them" mark, and not on the wrong side of what the marks taught
  (a small logistic model per person). One person once per photo. Only faces named by hand are compared with.
- Asked about (Who is this?): faces of at least 80 px and at least a third of the biggest face in their photo.
  Groups: clearest first, a face joins the most alike group if ≥ 0.40 (never two from one photo); groups of 2+;
  the biggest first. A group that looks like someone named (≥ 0.40: maybe; ≥ 0.55: known) says so, and a known
  one has the name filled in (only ticked faces are named).
- Follow-up after naming: up to 10 unnamed faces ≥ 0.40 alike (most alike first; changed 2026-12-06 with the groups' order, PIX-7.4), then the 5 just recognized
  as them least like them; "No pictures of Ann here" marks the unticked as not her.
- A person's portrait: of their usual-size faces (6–40% of the photo's width, score ≥ 0.9), the one most like all.

### Storing it

The `faces` and `people` tables from search (ADR 0023), plus: `faces.px` (the size read at) and
`faces_read (fingerprint PRIMARY KEY)` (photos read for faces). People changes go through `ops`/`op_steps`.

## Constraints

- Licences: all in `apps/` (AGPL-3.0); adapted from the old homepix (same author, GPL-3.0 → AGPL-3.0).
- New dependency: `opencv-python-headless` (an ADR, as for onnxruntime).
- Speed: the timeline stays quick while faces are read (the reader's queries short, the index lock held briefly);
  recognizing all 75,000 faces in a few seconds, in the background.
- Never the owner's photos in tests or checks.

## Left to the builder

- The pages' layout within the design system; how ticking works by touch (a tap ticks, as the old app's click).
- How a name is typed (a field that offers names as you type).
- Batch sizes, how the reader shares the CPU with search's.
