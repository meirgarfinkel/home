# The portable copy: a library folder carries what's known about it (PIX-1.5)

Status: merged (PR #37); not yet tried with a real second computer.

**Why**: the owner's list of 2026-12-11, item 3, "keeping data in library folders". Today everything HomePix
learns (names on faces, search readings, duplicate choices, left-out folders) lives only in the app's own data
folder: a new computer, a reinstall or a lost data folder means indexing again for days and naming everyone
again. The old homepix kept its `.homepix/library.db` in the library folder; PIX-1.5 asks the same of HomePix.

## Goals
- Each library folder holds `.homepix/portable.db`, the **portable copy**, kept up to date by itself.
- Added on another computer (any path, any drive), or after the app's data is lost, the folder is brought back
  in from its portable copy: no search or face reading again, names and choices kept. Photos are matched by
  content (the fingerprint), so moved or renamed photos still match.
- Nothing to press: it's written and read on its own.

## Non-goals and anti-goals
- Two computers using one library folder at the same time: the copy mirrors the last computer that wrote it.
- Thumbnails and previews stay in the app's data folder (made again as needed): the library folder stays small.
- The old homepix's `.homepix/library.db` is never written (still only read, once).
- Never fails or slows the app: a folder that can't be written (read-only, full) is skipped quietly.

## Approaches
1. **The app's index stays the working copy; each library folder gets a mirror of its own part, synced in the
   background, and read once when the folder is added (chosen).** Fast as today; one place for the app to read.
2. Each library folder's database is the working copy, the app joins them: a rewrite of every query, slow on
   USB drives, and people span folders.
3. An export file (JSON) written on demand: big, slow, and not kept up to date by itself.

## Design
- **What's in it** (keyed by rel_path or fingerprint, never by the index's own ids): items (path, size, mtime,
  fingerprint, date, kind, size in pixels, duration, Live Photo movie, phash, sha256; not ones that couldn't be
  read), left-out folders, search readings, faces (box, score, reading, person by name, locked, hidden, "not
  this person" by name), which photos were read for faces, "not duplicates" pairs, duplicate choices (the copy
  kept, by path), Declutter's kept photos. A `meta` table: format version, app version, when written.
- **Writing** (`portable.Keeper`): a background thread, after each indexing pass and every few minutes when the
  index changed (SQLite's `data_version`), syncs each plugged-in library folder: rows gone are deleted, new and
  changed rows written, in one transaction on a second, read-only connection to the index with the portable
  copy attached. Search readings and face readings, the big part, are written once per fingerprint.
- **Reading** (`portable.bring_in`): before a library folder's first indexing pass on this computer (a mark
  per folder in the index), if it has a portable copy: its items are added (so unchanged files aren't read
  again; a file whose size or time differs is read as usual), its search readings and faces added for photos
  not yet read, people found or added by name, its choices added. What the index already knows wins.
- Thumbnails for items brought in are made by the previews pass (it now makes missing thumbnails too).

## Left to the builder
The sync interval; the meta table's details; how a folder that can't be written is logged.
