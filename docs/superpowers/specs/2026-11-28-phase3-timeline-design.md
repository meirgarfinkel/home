# Phase 3, first slice: homepix's timeline

Date: 2026-11-28. Status: approved by the owner, built and merged (PR #6).

## Why

The timeline is homepix's main screen (PIX-2.1): every photo and video by date. It's where speed matters most
(PIX-G5, ADR 0008) and where the owner will feel whether the new homepix is better than the old one. In the
owner's way of working (phase 2), the first slice is small and real: point homepix at a library, see it as a
timeline on the computer and the phone, and judge it by feel before anything else is built on it.

## Done when

1. **Add folder** on the computer opens the system's own folder window; the chosen folder is added and
   indexed in the background. A progress line shows it ("Indexing 312 of 1,204"), and the timeline fills in
   as it goes. On the phone there's no button, only the text "Add folders on the computer homepix runs on."
2. **The timeline** (the Balanced design): newest first, a heading per month with its count
   ("March 2026 · 23 photos"), square unstyled tiles, a video's length shown on its tile, a Live Photo as one
   tile.
3. **Grid size:** − and + pebbles in the bar (steps of 9, 7, 5, 4, 3, 2 across), pinch on the phone, Ctrl +
   scroll wheel and Ctrl + / Ctrl − on the computer. The size is remembered per device; your place in the
   timeline stays put while tiles resize.
4. **The scrubber:** years as visible text down the right edge; dragging shows the month you're at beside the
   pointer or finger; letting go lands there at once.
5. **A removable drive** that's unplugged keeps its photos in the timeline (their thumbnails are kept) with a
   visible line saying so ("Photos backup is unplugged: 1,204 photos offline"); plugged back in, it's simply
   available again, even under another drive letter.
6. **Speed** on a synthetic 250,000-photo library is measured by tests against ADR 0008's starting targets,
   and the owner tries it on their real library on the computer and the phone: done when it feels quick.

## Decided with the owner

- First slice: add folder, indexing, timeline with scrubber, then the owner's check. Viewer, folders and
  people come in later slices.
- A fresh database designed around the timeline; reindexing the library is fine.
- Add folder uses the computer's own folder window, not a folder browser inside homepix ("people are familiar
  with their own computer's file system"). Removable drives must work.
- The Balanced look (option B); grid size with − and + buttons (option B), plus gestures. No tooltips on the
  − and + pebbles (their names are for screen readers).
- The grid is drawn with only what's on screen, using TanStack Virtual (approach A).
- Speed is judged by feel (ADR 0008).

## Approaches

- **A. Only what's on screen, with TanStack Virtual** (chosen). A small months-and-counts index first; every
  tile's position is arithmetic from it; only rows near the screen exist in the page; each month's list and
  thumbnails load as it nears.
- B. The same, hand-written: less code shipped, but scroll and resize handling to get right ourselves. Kept
  as the fallback if the library gets in the way of speed.
- C. A canvas-drawn grid: the fastest scrolling, but photos stop being page elements (screen readers,
  keyboard, selection, the browser's image handling all redone by hand). Rejected.

## Goals, non-goals, anti-goals

- **Goals:** the six "done when" points; the code shapes later slices reuse (index, thumbnails, month
  lists, the virtual grid, the scrubber).
- **Non-goals:** the viewer, selection, folders, people, search, file changes of any kind, AI, importing the
  old app's `.homepix/` data (it stays in each library folder for a later slice), downloads (after this
  slice), watching folders live (rescans for now).
- **Anti-goals:** changing or moving any of the owner's files (PIX-G2); treating an unplugged drive as
  deleted photos (PIX-G4); any styling on the tiles beyond the video length (ADR 0008); hover tooltips; Claude
  ever looking at the owner's real photos (CLAUDE.md): all of Claude's checks use the synthetic library.

## Constraints

- PIX-1.1 to 1.4 (formats, videos, Live Photos and sidecars kept together), PIX-2.1, PIX-3.3 (dates are the
  local clock where it was taken), PIX-G1 to G6.
- The design system for everything around the grid; nothing from it on the tiles.
- Licences: homepix's code is AGPL-3.0 (`apps/`); the photo core copied from the old homepix (GPL-3.0, the
  owner's own) comes in under AGPL-3.0. A folder picker that homedocs will also need goes in `packages/core`.

## The design (Claude's calls, open to correction)

**Photo core, copied in** (`apps/homepix/server/homepix_server/media/`), adapted to the new database: from
the old homepix, `dates.py` (the date rules), `video.py` (video dates, length and a frame), `media.py`
(opening photos, HEIC with pillow-heif, a DNG's embedded preview), `quick_hash` (the fingerprint), and the
folder scan with Live Photo and sidecar pairing. Dependencies: Pillow, pillow-heif, opencv-python-headless,
numpy.

**Database** (SQLite in WAL mode, in the app's data folder; schema version in `user_version`):
- `libraries`: id, the drive's identity (filesystem UUID on Linux, volume GUID on Windows), the folder's path
  inside that drive, a label ("Pictures", "Photos backup"), when added.
- `items`: id, library, path inside the library, kind (photo, video, live), size, modified time,
  fingerprint, `taken` (local ISO time) and where it came from, `month` (as 202603), duration, width,
  height, the Live Photo's movie, an error if unreadable. Indexed on `(month, taken DESC, id)`.
- Months and their counts are kept in memory and updated when the index changes, so the timeline's first
  request is answered without a query.

**Indexing** (a background thread in homepix's server; read-only on the files):
- On adding a folder, on start-up, and every 10 minutes: scan, add what's new or changed (by size, time,
  then fingerprint), remove what's gone, and never remove anything when the library's drive or folder is
  missing (offline instead).
- Each new item: date, kind, size, and its thumbnails, in that order, so the timeline fills in as it goes.
  Progress is reported for the progress line.
- **Hidden folders and files are never entered or read** (any name starting with `.`), and folder links
  are never followed, as in the old scan. This keeps homepix out of private hidden folders inside a library
  (the owner's `~/Pictures/.p` is one) and out of homepix's own data. A test builds a synthetic library with
  a hidden folder and checks nothing inside it is listed, opened or counted.
- A folder inside an existing library, or one containing a library, isn't added twice: the page says which
  library it already belongs to.
- Files that can't be read stay out of the timeline; a line says how many ("12 files couldn't be read").

**Thumbnails:** made once per photo at two sizes (about 256 and 640 px on the long side, center-cropped
square), in WebP or AVIF, chosen by measuring size and encoding time on the synthetic library. Named by
fingerprint and size, stored in the data folder, served with `Cache-Control: immutable` so a browser never
fetches one twice. The grid picks the size that matches the tile's pixels on that screen.

**API** (owner and tailnet visitors alike, except Add folder):
- `GET /api/timeline` → months and counts, newest first, plus offline libraries' messages.
- `GET /api/timeline/<YYYY-MM>` → that month's items as compact arrays (ids, kinds, durations, fingerprints).
- `GET /thumbs/<fingerprint>-<size>.<ext>` → the thumbnail, immutable.
- `POST /api/libraries/pick` (owner only) → opens the folder window on the computer; returns the folder or
  "cancelled". `GET /api/libraries`; `GET /api/indexing` → progress.

**Folder window** (`packages/core`, `pick_folder() -> Path | None`): Linux uses the desktop portal's
FileChooser over D-Bus (`jeepney`, pure Python), falling back to `zenity`, then `kdialog`; Windows uses the
system folder dialog. It comes to the front. If none works, the page says so in words.

**Drive identity:** a folder is stored as (drive identity, path inside the drive). At start-up and every
rescan, each library's drive is looked up among what's mounted (`/proc/self/mountinfo` and
`/dev/disk/by-uuid` on Linux; volume GUIDs on Windows), so a drive back under another letter or mount point
is found again.

**Web page:**
- **Grid:** rows are month headings and tile rows; their heights are arithmetic (tile size from the window
  width and the chosen step), so TanStack Virtual positions everything without measuring. Tiles are plain
  `<img loading="lazy" decoding="async">` in a square cell; the video length is text over the corner. Rows
  scrolled far away are removed, which cancels their image loads.
- **Months:** a month's list is fetched when its rows come within a screen and a half, nearest first, and
  kept in a small cache.
- **Scrubber:** a custom component over the year labels; it maps a drag position to a month through the
  running totals of rows, shows that month beside the pointer, and jumps on release (or follows live if it
  stays quick).
- **Size:** − and + pebbles, pinch, Ctrl + wheel, Ctrl ±; the step is stored per device in the browser; on
  resize the month at the top of the screen stays at the top.
- **Status:** a progress line under the bar while indexing; a line per unplugged drive; a line for files that
  couldn't be read; an empty state with Add folder (or its text on the phone).

**Synthetic library and speed tests:**
- A generator writes N synthetic photos (generated gradients and shapes, with EXIF dates spread over 15
  years, some HEIC, some short videos and Live Photo pairs) into a temporary folder: 5,000 for indexing
  tests; for 250,000 it fills the database and thumbnails directly, since what's measured there is the
  timeline, not indexing.
- Playwright measures, against ADR 0008's starting targets: time to the first screen of thumbnails, a
  scrubber jump to any year, and frames during a fast scroll. A target missed fails the test; the owner's feel
  can tighten any of them.

**Owner's check:** homepix from source on Linux; Add folder on the real library; watch it index; browse on
the computer and on the phone (both over the tailnet and at home); try − and +, pinch and the scrubber; unplug
and replug a drive if one is part of the library. The owner says how it feels.

## Left to the builder

**Thumbnail format, measured (Task 8):** WebP. On 200 synthetic photo-sized images, WebP encoded about 3×
faster than AVIF at 256 px (3 ms against 11 ms) and slightly faster at 640 px (17 against 20 ms), at about
the same size (AVIF about a quarter smaller at 640 px). WebP also decodes faster in the browser while
scrolling. The images are generated gradients, so absolute sizes are much smaller than real photos'; the
owner's check on the real library can revisit this.

Still left: exact thumbnail sizes; the index's batch sizes; the month cache's size; the
generator's image content; file layout inside each package; library versions (two weeks or older).
