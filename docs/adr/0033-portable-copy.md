# 0033. The portable copy in each library folder

## Status
Accepted (2026-12-11).

## Context
PIX-1.5: a library folder carries what's known about its photos, so on another computer, or after the app's
data is lost, it comes back without reading every photo again and naming everyone again. The owner asked for it
on 2026-12-11 ("keeping data in library folders"). Spec: `docs/superpowers/specs/2026-12-11-portable-copy-design.md`.

## Decision
- **The index stays the working copy**; each library folder gets `.homepix/portable.db`, a mirror of its own
  part (`homepix_server/portable.py`): items, left-out folders, search readings, faces (people by name), which
  photos were read for faces, "not duplicates", duplicate choices (the copy kept by path), Declutter's kept
  photos. Keyed by path and fingerprint, never by the index's ids.
- **Written** by `portable.Keeper` after each indexing pass and when the app closes, only when the index changed
  (SQLite's `data_version`): rows gone deleted, new or changed rows written, through a second connection to the
  index with the copy attached. Search and face readings are written once per fingerprint (50,000 photos: about
  0.6 s the first time, 0.4 s after; 177 MB with a face on every other photo).
- **Read** once per library folder (`portable-in:<id>` in the index), before its first indexing pass here:
  unchanged files aren't read again; what this computer already knows wins. A folder is never written before
  its own copy was looked for, so a copy from another computer isn't written over before it's read.
- Thumbnails and previews aren't carried (the library folder stays small): the previews pass makes missing
  thumbnails too.
- The old homepix's `.homepix/library.db` is a different file, still only read.

## Consequences
- Two computers using one library folder at once: the copy follows whichever wrote last.
- A folder that can't be written (read-only, a file in the way) is skipped quietly (logged).
- Files that couldn't be read aren't carried: they're tried again on the new computer.
