# homepix duplicates: exact and near copies, the best one kept, the rest to the Trash in one go

Status: approved by the owner (2026-12-07); plan `docs/superpowers/plans/2026-12-07-homepix-duplicates.md`;
built on `phase3/duplicates`, waiting for the owner's check.

Requirements: PIX-8.1 to 8.5, and PIX-5.4 (writing details into a file through ExifTool, undoable), which is
needed here for the first time.

## Why

The owner wants the old homepix's duplicates "with the same form and parameters", with two changes:
- the best copy is kept automatically: "biggest size, original quality", and if an extra has better details,
  those are copied into the kept copy;
- one "Move all to Trash" for everything marked to go. The owner on the old app: "I had to babysit, select all and
  then click move to trash".

Asked about the keeper rule (the old app keeps a bigger JPEG made from a HEIC over the HEIC itself), the owner
said: "keep original if better or equal quality". The owner also asked to install ExifTool.

Declutter (PIX-7.2) comes next, with its own design.

## Goals

- **Exact copies:** the same bytes, for photos and videos alike.
- **Near copies:** the same photo resized or saved again. They are found with the old app's rules and numbers,
  unchanged (below).
- **The keeper:** each group's copy to keep is chosen for the owner (below). A tap on another copy keeps that one
  instead, and the choice is remembered.
- **Details carried over:** before its extras go, the keeper takes what only they have:
  - the date taken, when it has none, or only a filler at midnight and an extra has a real time;
  - the location;
  - the description;
  - their keywords, added to its own.
  Nothing the keeper already has is replaced. The details are written into the file with ExifTool, and Undo puts
  the old ones back.
- **Move all extras to Trash:** one button covers every group not skipped. One preview comes first, saying which
  kept copies take which details from which file. It is one change in the journal, which one Undo takes back
  completely.
- **Per group:**
  - **Skip for now:** the group moves to the end, under "Skipped for now", and isn't in Move all.
  - **Not duplicates:** the group is never offered again; this is undoable.
- **Found as the library changes:** new photos are checked in the background, as search and faces are.

## Non-goals

- New rules, thresholds or models. The old app's numbers were tuned on this library.
- A `Duplicates/` folder, or anything happening on its own (PIX-8.4).
- Editing details by hand (PIX-5.2 and 5.3). Only what duplicates need from PIX-5.4 is built here, so it can serve
  those later.

## Anti-goals

- **A file trashed that isn't a copy:** burst shots, a series, or a RAW file beside its JPEG.
- **The original lost:** a converted copy kept over the camera's own file of the same or better quality.
- **Writing details that loses what's known about the photo:** its faces, names, search reading or place in an
  import must stay with it.
- **A change Undo can't take back.**
- **Opening the owner's photos to check.** Tests use synthetic photos only. Counts on a read-only copy of the real
  index are fine.

## How it's built

### Approaches

1. **Port the old app's duplicates** (`core/duplicates.py`, `core/metadata.py`, `core/exiftool.py`, the review page
   `ui/views/duplicates.py` and `ui/dedupe.py`) to the new stack. This was chosen: it's the owner's "same form and
   parameters", plus the two changes above.
2. **A different look-alike check** (another hash or the search model alone). Dropped: it would change what counts
   as a copy.
3. **A Python library to write details** (piexif, pyexiv2). Dropped: these handle HEIC and videos poorly, and
   PIX-5.4 names ExifTool.

### The rules (the old app's, unchanged except for the keeper)

- **Exact:**
  - the same fingerprint (`items.fingerprint`: size, start and end);
  - confirmed by a hash of the whole file (`items.sha256`), worked out only for items that share a fingerprint.
- **Near:** both conditions together, for photos only:
  - the perceptual hash differs in at most **4 of 64 bits** (`NEAR_BITS = 4`). It is the usual pHash: a 32×32
    greyscale DCT and the 8×8 low frequencies against their median. My call: it is taken from the whole picture, in
    the photo's own shape, shrunk to 320 px, as the old app's whole-picture thumbnail was. That means the viewer's
    480 px preview, not the new app's square thumbnails, which crop the edges. The plan measures, on synthetic
    photos, that the old app's hash of its own thumbnail and the new hash of the preview stay within the 4 bits.
    They didn't (up to 12 bits apart), so the old hashes are not brought in: every photo is hashed again by the
    reader;
  - the search model's vectors are at least **0.95** alike (`NEAR_LOOK`), using the 512-number readings in
    `search_vectors`.
- **Never copies:**
  - **two shots:** both have a real date and they are up to **3,600 s** apart (`BURST_WINDOW`); or they are the
    same size in pixels with file sizes less than 1.5× apart;
  - **a RAW file (`.dng`):** it is only ever an exact copy.
  - A real date is one whose source isn't a guess from the file's change time and isn't a placeholder.
- **Grouping:** the old `find()`, which has no chains:
  - Each file is a copy of the best-ranked file above it that it matches, preferring the same bytes, then the
    closest look; otherwise it is a keeper.
  - A group is "exact" when all its copies are the same bytes, otherwise "near".
  - Groups come newest first, by the keeper's date.
- **Left out:** items with an error, items left out or hidden, and a Live Photo's clip (it goes with its photo).
- **The keeper (the owner's change), in order:**
  1. the most pixels;
  2. then the camera's own format at equal pixels. The rank is RAW (`.dng`) > HEIC/HEIF > JPEG > everything else
     (PNG, WebP, GIF…);
  3. then the bigger file;
  4. then a name already organized (`YYYY_MM_DD_HH_MM_SS`);
  5. then the shorter path, then the path itself.

  So a HEIC is kept over a bigger JPEG of the same pixels, but a JPEG with more pixels than the HEIC is kept
  ("better or equal quality").
- **A Live Photo:** its clip goes to the Trash with its photo, unless the copy kept is the same photo
  (`fileops.with_companions`, as the old app did).

- **A kept copy outside the year folders** (the owner, 2026-12-07, after the first look): if one of its extras is
  tidy (named by its date in its year's folder), Move all moves the kept copy there, named by its own date (the
  one it takes, else its own, else the extra's name) with its own extension, so `iphone-13-mini/IMG_7327.HEIC`
  becomes `2023/2023_10_12_03_28_39.HEIC`. The preview lists it with the renamed ones.
- **Pixels** are the photo's own: the index had kept the 640 px decode's until then (version 9 reads them again).

### Storing it

- **The remembered choices aren't journaled** (my call, as in the old app's settings): "keep this copy" and "Skip
  for now" are only remembered. If they were changes in the journal, a tap would replace Move all's Undo in ☰.
- **A new index migration adds:**
  - `items.phash INTEGER`, the perceptual hash, worked out once per fingerprint;
  - `dup_apart (a TEXT, b TEXT, PRIMARY KEY (a, b))`: pairs of fingerprints that are not duplicates;
  - the remembered choices, in a table keyed by a group's fingerprints: which copy to keep, and whether the group
    is skipped for now. These are forgotten when the group changes.
- **Brought in once from the old app's `<library>/.homepix/library.db`, read-only, matched by `qhash` =
  fingerprint** (as search brought its readings in):
  - its 13 "not duplicates" pairs (its perceptual hashes are not: they were measured too far from the new ones).

  The rest are worked out by a background reader at low priority, like search's.
- **"Not duplicates"** is a journal step (`apart`), so it is undoable, as in the old app.

### Writing details (PIX-5.4, first use)

- **ExifTool:**
  - It is run with `-stay_open`, a single copy started on first use, as the old `core/exiftool.py` does.
  - Its command comes from `HOMEPIX_EXIFTOOL`, or the system's `exiftool`. Bundling it with the downloads is
    left for the downloads work.
  - When it is missing, Move all still works, but no details are carried over. The preview says so in visible
    text: "ExifTool isn't installed: the kept copies won't take the extras' details."
- **The writing step:**
  - A new step in the journal, `meta`, ported from the old `plan_details` and `metadata.changes`. It records the
    old values and writes the new ones.
  - The file's modification time is kept.
  - Undo writes the old values back.
- **A date taken from an extra** also renames a file named by its date to the new date, and moves it to that
  year's folder if it was in its old year's. This is the old app's rule.
- **What's known stays with the photo:**
  - Writing changes the file's bytes, and so its fingerprint. The step moves everything the index keys by
    fingerprint from the old fingerprint to the new one: faces, the "faces read" mark, the search reading, the
    perceptual hash and the remembered choices.
  - Undo moves them back.
  - The item's own row (date, size, fingerprint) is read again, as after any change to a file.

### The page

- **Where it is:** ☰ → Duplicates, a page of its own with the logo as home, like People. It is open to everyone
  the gatekeeper lets in, as Delete is.
- **Head:**
  - the title "Duplicates";
  - a muted line: "N groups, M extra copies", plus ", K skipped" when some are skipped;
  - "Still checking N photos." while the reader hasn't finished;
  - and under it: "The marked copy is kept. Tap another to keep it instead."
- **Each group:**
  - **Its line:** the keeper's date taken, "Same file" or "Looks the same", and the buttons "Skip for now" (or
    "Decide now" for a skipped group) and "Not duplicates".
  - **Its copies:** side by side, wrapping on a phone. The keeper is ringed with the visible word "Keep"; the others
    say "Extra".
  - **Under each copy:** the pixels, the file size and where it is, for example "4,032 × 3,024 · 3.2 MB ·
    2024/IMG_1.jpg".
  - **A tap** keeps that copy.
  - **A double tap or double click** opens the copy in the viewer over the page. The viewer walks only that group's
    copies, and Back comes back to the page as it was, as with People.
- **The bottom bar:**
  - "Move all M extras to Trash…" (primary). It is disabled when there's nothing to move.
  - The preview dialog says "M files will move to the Trash, from N groups of duplicates." and "Each group keeps
    its marked copy.", plus how many kept photos take details. It lists each kept copy that takes details, with
    what and from which file ("Date and location from IMG_2.jpg"), and a renamed one with its new name. Its
    buttons are Cancel and "Move M files to Trash".
- **After:**
  - the change shows in ☰ with Undo, as for Delete;
  - the page asks again, and finds the groups gone;
  - a skipped group stays.

### API (sketch)

- `GET /api/duplicates` returns groups, each with:
  - its kind: exact or near;
  - its copies, each with id, fingerprint, pixels, size, path, kind and taken;
  - which copy is the keeper;
  - whether it is skipped.

  It also returns the counts and how many photos are still unchecked.
- **Remembered choices** (not in the journal): `POST /api/duplicates/keep {group, item}` and
  `POST /api/duplicates/skip {group, skipped}`.
- **Changes in the journal:**
  - `POST /api/duplicates/apart {groups}`;
  - `POST /api/duplicates/preview`, which works out the plan Move all would run and returns it, with a token for
    it;
  - `POST /api/duplicates/trash {token}`, which runs exactly the plan that was previewed.
- **A preview that's out of date** (my call, the safe one): if any file in the plan has changed or gone since the
  preview, or a group has changed, nothing is done. The page says "The duplicates changed since you looked:
  here they are again." and shows the new preview. A file is never trashed, nor a detail written, that the
  preview didn't show.

## Constraints

- **Licences:** everything is in `apps/` (AGPL-3.0), adapted from the old homepix (same author, GPL-3.0).
- **New outside tool:** ExifTool (an ADR: what it's used for, how it's found, bundling later). The owner agreed to install it (`libimage-exiftool-perl`).
- **Speed:** finding the groups over about 60,000 photos takes a few seconds at most, as the old app's did. The
  near check is done in blocks of 1,024 with NumPy, and the result is kept until the library changes. The timeline
  stays quick while the reader works.
- **Never the owner's photos in tests or checks.**

## Settled by me after the builder's read (the owner can overrule)

- The perceptual hash is taken from the whole picture, as the old app did (above).
- Keep and Skip are remembered choices, not journaled.
- A preview that's out of date does nothing and shows the new preview.
- Faces and search readings are copied, not moved, when another exact copy that stays still has the old
  fingerprint.
- The thumbnails, previews and "not duplicates" pairs follow the new fingerprint too.
- A Live Photo is treated as a photo in the near check.
- PIX-8.3 in REQUIREMENTS is updated to the new keeper rule.

## Left to the builder

- The page's layout within the design system (phone and computer), following the People pages' head, scroll area
  and bottom bar.
- How the remembered choices are keyed and stored, and when the found groups are worked out again.
- Batch sizes and the reader's priority beside search's and faces'.
- How the viewer is given just one group's copies to walk.
