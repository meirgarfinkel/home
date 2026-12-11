# homepix: Organize library, and Rotate

Status: approved by the owner (2026-12-11); plan `docs/superpowers/plans/2026-12-11-homepix-organize-rotate.md`;
merged (PR #38) after the owner's check. On a phone (no photo menu there) Rotate is a button along the bottom.

Requirements: PIX-3.2 (the organizer), PIX-6.1 (rotate).

## Why

Two items from the owner's list of 2026-12-11 ("rotate, Organize in the menu"). The owner narrowed both:
"Just do entire library organise and only rotate one direction, don't need flip and can rotate all the way
around for the other way."

## Goals

**Organize library**

- ☰ menu → **Organize library** opens a preview: counts in plain text ("1,204 renamed, 310 moved to year
  folders, 42 to Unsorted, 18 not read yet (left for later)"), a few example changes (old name → new name), and
  **Organize** / **Cancel**. Nothing to do says so.
- The rules are the importer's (and the old homepix's): named by when it was taken, `YYYY_MM_DD_HH_MM_SS.ext`
  (then `_1`, `_2` … for others in the same second), in `<library>/<year>/`; no real date goes to
  `<library>/Unsorted/` with its own name. A year folder's own subfolders are left alone. A file already named
  so (with its `_1`) keeps its name. A Live Photo's clip and a photo's sidecar files go with it.
- Each library folder is organized into its own year folders. Left-out (excluded) folders are skipped, and so
  are files not read yet and files that can't be read.
- One change through the change queue, with progress; one **Undo** in the ☰ menu reverses it all.

**Rotate**

- **Rotate** in the viewer's photo menu, and the R key: a quarter turn clockwise each time; four come back to
  the start. No flip, no counter-clockwise.
- Lossless: only the orientation is written (`IFD0:Orientation`; a HEIC's own rotation box, `QuickTime:Rotation`,
  and its EXIF orientation too if it has one). Through the change queue, undoable; each press is its own change.
- After it: the photo's dimensions, thumbnails and previews follow, and its face boxes turn with it, so names
  stay on the right faces.

## Non-goals

- Organizing one folder (PIX-3.2's other mode); the owner chose the whole library only.
- Flip, rotate left, rotating videos.
- Rotating a selection: it comes with multi-select, the next item.

## Anti-goals

- A file lost or overwritten: names are only ever free ones; everything goes through `fileops.run()`.
- Faces or names lost after a rotate (the fingerprint is updated in the same step, PIX-5.4).
- Organize disagreeing with the timeline's dates: it uses the dates the index already holds.

## Approaches

1. **Reuse what's there** (chosen): the change queue and journal; the `meta` step (ExifTool, old values kept
   for Undo) for rotate; the importer's naming for organize; the old homepix's planner
   (`~/dev/homepix/homepix/core/organize.py`) and orientation maths (`core/metadata.py`) ported.
2. A separate rotate path that re-encodes pixels: lossy, and a second way of changing files. Rejected.
3. Organize as an import automation run on the library: imports refuse a library folder as Comes from, and its
   journal steps carry import bookkeeping. Rejected.

## Left to the builder

- Video: rotate isn't offered for videos (the menu item is absent).
- File types ExifTool can't write orientation into (e.g. some RAW formats, GIF): Rotate is absent for them.
- The preview's examples: up to 10, the first by date.
