# Phase 3: homepix import automations (the computer side)

Date: 2026-11-29. Status: approved by the owner (2026-11-29); part 1 built and merged in four slices (PRs #12, #14, #15, #16); part 2, the phone app, next.

## Why

The library should grow by itself: photos taken on a phone, or put in a folder by another app (iCloud for
Windows, say), arrive in an import folder and HomePix brings them into the library, where they get
everything else it does (thumbnails, previews, later faces). The owner: folders matter as settings, "which
folder will be the auto import and which folders should be part of the library, and which folder should be
excluded"; browsing by folder (PIX-2.2) is low priority.

The old homepix did this with its own Android app watching the photo album and sending new photos on Wi-Fi.
The new HomePix is a web app reached over Tailscale; a browser can't watch a photo album or run in the
background. Decided with the owner: **one HomePix app on the phone** (Android first) that has Tailscale
built in, shows HomePix, and sends new photos in the background. That app is part 2, a project of its own.
**This design is part 1: everything on the computer**, which the app then sends into.

## Done when

Part 1 is built in four slices, each checked by the owner before the next.

**Slice 1: safe file changes**, tried through **Delete** (to the Trash) in the viewer's ☰ menu with
**Undo** in the ☰ menu's status (PIX-4.4), so the owner can check it for real (Claude's call).
1. Every change HomePix makes to files (move, copy, rename, Trash) is a journaled operation: recorded before
   any file is touched; the index changes in the same step as the file, so they never disagree (PIX-G4).
2. A crash or power cut at any moment loses nothing: on start, an unfinished operation is finished or left
   cleanly partway, and what finished can be undone (PIX-G3).
3. Undo puts files back where they were (and redo again). Nothing is ever overwritten: a taken name gets
   `_1`, `_2`.
4. "Deleting" sends to the system Trash: freedesktop Trash on Linux (the drive's own Trash on another drive),
   the Recycle Bin on Windows; restorable from the file manager too.
5. One change to files at a time (PIX-4.6); a check that finds the library busy runs when it's free; stopping
   the server waits for the change under way.

**Slice 2: folder settings.**
6. A Settings page (☰ → Settings, computer and phone; layout A below): Library folders, then Imports.
7. Library folders: add (the computer's folder window, as today), remove (its photos leave the index and
   timeline; no file is touched), and per folder **Leave out a folder…** (a folder inside it) and **Bring
   back**. A left-out folder's photos leave the timeline and everything else at once, and come back on
   Bring back without reading them again where they're still indexed.
8. A left-out folder's photos stay in the index, hidden (a flag the timeline's queries and indexes exclude),
   so Bring back is instant. The old homepix's excluded folders (its `settings.json`) are carried over once,
   read only. (Keeping them in each library's `.homepix/` so they travel with it, PIX-1.5, comes with the
   rest of `.homepix/`, not in this slice.)
8a. On a phone or another device, Settings is the same page, but choosing a folder needs the computer's own
   folder window: those buttons are replaced there by visible text ("Choose folders on the computer").
   Pause, Check now, Undo and Remove work from anywhere (Claude's call).

**Slice 3: import automations** (PIX-9, the computer side).
9. Imports in Settings: new (from a folder), edit, pause, remove; as many as wanted; Check now.
10. Each import: Name; **Comes from** (a phone's own folder, kept by HomePix, or a folder another app fills,
    chosen with the folder window; not a whole library folder nor containing one; no two imports on one
    folder; one inside the library is left out after a confirmation); **Goes into** (a folder in the
    library; files keep their names); **Rename and organize into year folders** (off; named by date taken
    into `<Goes into>/<year>/`, the old homepix's organizer rules); **Empty that folder after importing** (on;
    not shown for a phone: HomePix always clears what the phone sent once it's in); **Ask me before
    importing** (off); **Pause**.
11. Checked at start, then each Comes from folder is listed every minute (names only, no reading) and checked
    when something has finished arriving, and fully every hour (PIX-9.3). A file is taken once unchanged for
    2 minutes; hidden files and part-files (`*.part`, `*.partial`, `*.tmp`, `*.crdownload`, `~$*`) are
    ignored (PIX-9.4).
12. Already in the library (same content: the quick fingerprint finds candidates, a full SHA-256 confirms,
    computed for a library file when first needed and kept): not imported again; when emptying, it goes to the Trash, else it's
    left and remembered (PIX-9.5). A changed file at the same place is a new version only when it's the same
    picture turned or has the same date taken (PIX-9.6). Live Photo pairs and sidecars travel together; names
    never overwrite; each batch is one journaled operation (PIX-9.7).
13. After a batch, the ☰ menu's status shows "Imported 37 photos from Meir's phone" with **Undo** (PIX-9.8).
    Ask first: the count of new files, Review shows them as thumbnails to untick, then Import or Cancel
    (PIX-9.9).
13a. Warn, under "Empty that folder after importing", that it also deletes there when the app filling it
    copies deletions back (iCloud for Windows does) (PIX-9.11).
13b. **Switching over from the old homepix** (the owner, 2026-11-29: switch over now; its auto import is
    already stopped). Once: its import rules are carried over as new imports, **paused** for the owner to look
    at and turn on; what it already dealt with (`import_seen` in its `homepix.db`) is carried over, so nothing
    it imported, and the owner later deleted, comes back. The old app's files (`homepix.db`, `settings.json`,
    its `thumbs/<kind>/`) are only ever read, never written; they share the data folder
    (`~/.local/share/homepix`) without clashing (checked: the new app's files are `index.db`,
    `thumbs/<xx>/`, `views/`).
14. A missing or unplugged Comes from or Goes into folder: nothing happens, nothing is treated as deleted;
    the import's line says why it's waiting (PIX-9.10). Each import's line shows when it last checked and
    last imported (PIX-9.12).
15. Imported photos are indexed like any other (thumbnails, previews, shape) in the same step as the import,
    so they're in the timeline at once.

**Slice 4: receiving from the phone.**
16. A phone is paired with an import of its own ("Meir's phone"; Goes into defaults to a new library folder
    `<first library folder>/<phone name>`); pairing itself is designed with part 2, here only an API the app
    will call and a test client.
17. The phone asks what's already there, giving each file's SHA-256, its path and time on the phone; then it
    sends each new file over the tailnet into its import's folder, under its own name (the path is how an
    edited photo is recognised as a new version, PIX-9.6): written as a part-file and renamed when whole, so a half-sent file is never taken; a
    cut-off upload resumes where it stopped.
18. Only a paired phone can send, only into its own folder; nothing else on the tailnet can write anywhere.

## Decided with the owner

- One HomePix app on the phone (built-in Tailscale, HomePix inside, background sending), Android first,
  built after the computer side; iPhone later if at all.
- Imported files land as they are (option A); "Rename and organize into year folders" is an option per
  import (as the old homepix had it), off by default.
- Settings layout A: one page, Library folders then Imports (mockup:
  `.superpowers/brainstorm/1948077-1795959691/content/settings-layout.html`).
- Editing an import: for a phone, no "comes from" field, a plain line ("Photos sent from Meir's phone");
  for a folder, **Comes from** and **Goes into** as paths with **Choose…** (the folder window); no
  dropdowns (mockup `import-form-v2.html` there).
- Approach A: port the old homepix's tested core.
- Switch over now: the old homepix's imports are stopped; its import rules and what it already imported are
  carried over (the rules paused for the owner to turn on).

## Approaches

- **A. Port the old homepix's core, adapted to the new server** (chosen). `fileops.py` (journal, two-phase
  moves, recovery, undo/redo), `trash.py` (freedesktop and Recycle Bin), `autoimport.py` (settling,
  duplicates, versions, batches) and the organizer's naming rules, adapted to the new index, fingerprints and
  data folder. They already solve the hard parts and PIX-9 was written from them.
- B. Write it fresh for the new stack: a cleaner fit, but it rebuilds the riskiest code (crash-safe moves,
  versions, undo) without the old one's edge cases.
- C. Receive through a standard file protocol (WebDAV) instead of our own upload: other apps could send too,
  but it's a bigger thing to expose and secure, and the HomePix app doesn't need it.

## Goals, non-goals, anti-goals

- **Goals:** the points above.
- **Non-goals:** the phone app and its pairing screens (part 2); browsing by folder (PIX-2.2); the organizer
  as its own feature (PIX-3: only its naming rules, for imports); faces (later; imported photos get them when
  faces exist); iPhone.
- **Anti-goals:** a file lost or overwritten, ever; the index disagreeing with the disk; anything on the
  tailnet able to write outside a paired phone's own folder; an import acting on a folder the owner didn't
  set up; hover tooltips; Claude looking at the owner's real photos (synthetic libraries only).

## The design (Claude's calls, open to correction)

**Server** (`apps/homepix/server/homepix_server/`):
- `fileops.py`, `trash.py`, `safefs.py` ported from the old homepix; the journal's tables in the index
  database (`ops`, `op_steps`), moves updating `items` in the same transaction. `recover()` on start.
- Left-out folders: a table in the index, mirrored into each library's `.homepix/` (PIX-1.5); the indexer
  skips them; leaving one out removes its items from the index (not from disk) at once.
- `imports.py`, `incoming.py` and `importer.py` from the old `autoimport.py`; imports and what's been dealt
  with kept in the index (`imports`, `import_seen`; each import step's journal row says what it's of, so what
  finished is remembered even after a crash); a thread that does the minute/hour checks and hands batches to
  `fileops`; the batch indexes what it brings in (thumbnails, previews) before it counts as done.
- Phone receiving: `POST /api/phone/pair` (made by part 2; here a test pairing), `POST /api/phone/have` (hashes
  → which are new), `PUT /api/phone/file/<hash>` with ranges for resume; a paired phone is a tailnet identity
  (the helper's `Home-*` headers) plus a token from pairing.
- API for Settings: libraries (list, add, remove, leave out, bring back), imports (list with status, new,
  edit, pause, remove, check now, review), operations (last one, undo).

**Page** (`apps/homepix/web/src/settings/`): the Settings page (layout A) from the ☰ menu; the import form as
a dialog; the status line and Undo in the ☰ menu's status; Review for ask-first imports.

## Left to the builder

Table and column names; how settings are stored; the exact check scheduling; the upload's chunk size; test
structure; library versions (two weeks or older); what's ported verbatim and what's rewritten, as long as the
behaviour above holds.
