# homepix declutter: photos that may be junk, picked by hand, kept or sent to the Trash

Status: approved by the owner (2026-12-07); plan `docs/superpowers/plans/2026-12-07-homepix-declutter.md`;
merged (PR #28) after the owner tried it ("perfect").

Requirement: PIX-7.2.

## Why

The old homepix's Declutter (`~/dev/homepix/homepix/core/junk.py`), ported as duplicates was: photos that may be
junk (ads and flyers, screenshots, documents and receipts, memes, accidental shots), found from the search
readings every photo already has. Two changes, the owner's:

- **Picking** is the "Who is this?" page's: "Use the same multiselect as who is this page … Start unselected."
- **Two buttons, sticky at the top, while something is selected:** "keep on left and delete on right". Keep is
  remembered, so a photo looked at and kept isn't listed again (the old app forgot, and listed it every visit).

## Goals

- **The list:** sections by kind of junk, in the old app's order, each with its count, most likely junk first.
- **Picking:** a tap selects or unselects a photo; nothing is selected to start with. A double click, or a long
  press on a phone, opens the photo in the viewer.
- **Keep N** (left): the selected photos leave the list for good. Undoable.
- **Move N to Trash** (right): the selected photos (and a Live Photo's clip with its photo) go to the Trash as
  one change. Undoable, as any delete.
- **Ready at once:** nothing is read again; the page scores the search readings already held in memory.

- **Duplicates' button, too** (the owner, 2026-12-07): "Move all N extras to Trash…" in Duplicates' bottom bar
  stops stretching across the page on a desktop: it's its natural size, at the bar's right end. On a phone it
  stays full width.

## Non-goals

- New descriptions, thresholds or kinds. The old app's are carried over unchanged.
- Anything going by itself.
- Scene labels or filtering by them (REQUIREMENTS "Later").
- A page of kept photos. Undo is the way back from a Keep.

## Anti-goals

- **A good photo trashed without being picked.**
- **Keeps lost** when a photo's file changes (details written into it): they follow its fingerprint.
- **Opening the owner's photos to check.** Tests use synthetic photos and stand-in readings only.

## How it's built

### Approaches

1. **Port the old app's scoring onto the new search's in-memory readings** (chosen). The descriptions, the
   sharpness and the 60% bar are the old app's; the readings are the same model's (search brought the old app's
   readings in).
2. **Score each photo once in the background and store a junk score per fingerprint.** Dropped: the scoring is a
   single matrix product over readings already in memory, so storing it adds a reader and a migration for nothing.
3. **Search's own "stands above a typical photo" rule per description.** Dropped: it changes what's found; the
   old app's numbers were tuned on this library.

### Finding junk (the old app's, unchanged)

- **The descriptions:** `JUNK` (5 kinds, their phrases) and `KEEP` (30 phrases of ordinary photos), copied from
  the old `junk.py`. Each is turned into a vector by `TextModel.phrase` (the plain phrase blended with "a photo
  of …", exactly the old app's `ClipText.query`; both apps use the same MobileCLIP S0 revision, so the old
  numbers hold), once, and kept in memory for the process (my call: the old app's file cache isn't needed; it's
  about a second, once).
- **Scoring:** for each reading, `odds = softmax(100 × reading · descriptions)`. The junk share is the sum of the
  junk descriptions' odds; the kind is the junk kind whose descriptions' odds add up most. Listed when the junk
  share is at least **0.6**, sorted by it, most likely first.
- **Never listed:**
  - a Live Photo's clip (it goes with its photo);
  - items with an error, or hidden (in a left-out folder);
  - a photo with a named person in it (a face with a `person_id`);
  - a photo not yet read for search (no reading);
  - a kept photo (below).
- **Copies with the same bytes** (one fingerprint, several items; my call): each is its own tile, and only the
  items picked go to the Trash. Keep is by fingerprint, so keeping one keeps its same-bytes copies too: that only
  hides photos, never risks a file.
- **The readings:** the `Search` object's in-memory matrix (`_scores`'s bookkeeping), shared, not a second copy.
  The scoring is moved into a small module (`declutter/find.py`) that takes the readings and returns
  `[(kind title, [(item id, score)])]`; `Search` exposes the current readings to it (my call on the exact seam is
  the plan's).

### Keep, remembered

- **A new index migration:** `declutter_kept (fingerprint TEXT PRIMARY KEY) WITHOUT ROWID`.
- **Keep is a journal step**, `kept`, done in the index only, as `apart` is: `{"old": {"fps": [...], "kept":
  false}, "new": {"fps": [...], "kept": true}}`; Undo applies `old`. It shows in ☰ as "Kept N photos" (so Undo
  says what it takes back, as the menu's other changes do).
- **It follows the fingerprint:** `duplicates/keyed.follow` copies or moves `declutter_kept` rows like
  `faces_read`, and lets the old one go when no item has it.

### Move to Trash

- The existing trash plan: `fileops.plan_trash(fileops.with_companions(index, paths))`, submitted as one change
  ("Deleted N photos"), as Delete in the viewer does for one. A photo on an unplugged drive is left out of the
  change and said on the page (my call): "N photos are on a drive that isn't plugged in."

### The page

- **Where:** ☰ → Declutter, under Duplicates; a page of its own (`/declutter`) with the logo as home, like
  Duplicates. Open to everyone the gatekeeper lets in, as Delete is.
- **Head:** the title "Declutter"; a muted count, "N photos"; "Still reading N photos for search." while the
  search reader hasn't finished; and the hint "Select photos, then keep them or move them to the Trash."
- **Sections:** a heading per kind with its count ("Screenshots · 88"), then square photo tiles (the timeline's
  thumbnails) in a grid, ticked the way `FaceGrid` ticks faces (the ✓ and the ring). `FaceGrid`'s tap / double
  click / long press handling is shared, not copied (my call: a photo-tile variant of it).
- **Selecting more at once** (the owner, after the first look; also on Who is this? and someone's faces, which
  share the grid): a shift-click selects everything from the last photo tapped to it; a mouse drag sweeps a light
  blue rectangle, and the photos it touches are selected, or unselected if the drag began on a selected one.
- **Thousands listed:** only the rows on screen are drawn, placed by arithmetic as the timeline's are, and a tile
  draws again only when its own tick changes (the owner found the first version laggy with 16,000 listed).
- **The line at the top:** the count and the hint on one line in the middle ("N photos · Select photos, then keep
  them or move them to the Trash.", the owner, after the first look).
- **The bar:** on that line, shown only while one or more photos are selected: "Keep N" beside "Move N to
  Trash" (primary), both at the right (the owner, after the first look; the top bar has no room for them on a
  phone). No confirmation dialog: one Undo takes either back (my call, as
  Delete in the viewer has none).
- **After either:** the selection clears, the photos leave the list at once, and the change shows in ☰ with Undo.
- **Opening a photo:** the viewer walks that section's photos, and Back returns to the page as it was (selection
  and scroll kept), as Duplicates does.
- **Nothing found:** "Nothing here looks like clutter."

### API (sketch)

- `GET /api/declutter` → `{sections: [{title, ids, count}], total, unread}` (ids most likely first; the page
  gets the tiles' thumbnails from the timeline's data, as Duplicates does).
- `POST /api/declutter/keep {ids}` → a `kept` change in the journal.
- `POST /api/declutter/trash {ids}` → a `trash` change.
- Both return like Delete (`{ok, done}`, or 409 with the reason).

## Left to the builder

- The seam between `Search` and the scorer, and whether the descriptions' vectors are worked out on the first
  visit or warmed after start-up.
- The tile size and grid (match the faces grid's feel at phone and desktop widths).
- Glossary: add **clutter** / **Declutter** and **kept** (Declutter's) to `docs/GLOSSARY.md`.
