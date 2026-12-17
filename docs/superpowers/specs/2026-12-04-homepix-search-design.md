# homepix search: people, dates and descriptions in one box

Status: built and merged (PR #23; plan `docs/superpowers/plans/2026-12-04-homepix-search.md`).

Requirements: PIX-2.4 (search results), PIX-7.1 (search by description); it starts PIX-7.3 (faces) by bringing
in the old app's people.

## Why

The owner wants to find photos the way they remember them: who was there, when, and what was going on. In the
owner's words: "I want to search for people, so any named face should be searchable, I also want to search
multiple people, so for example Meir Garfinkel and Rachel Porter in 2026 ... Also things like beach,
passport, boat. And combination of them, so Meir Garfinkel and Rachel Porter on a boat in 2026." And: "just a
date in the search should work as well, so if I search may 4, 2026 all pictures on that date should show up ...
the one I care about is original taken date." Stand-in dates: "use stand in dates as regular dates".

## Goals

- One search box. What's typed can hold, in any order and any mix:
  - **people**, by name: everyone with a named face;
  - **a date**: a day, a month, a year, or a span;
  - **a description**: "beach", "passport", "on a boat".
- Everything typed must hold for a photo to be found: every named person is in it, it was taken on that date,
  and it looks like the description.
- Your 57 named people and the old app's search readings come over from the old homepix, so search works on
  almost the whole library from the first day.
- Searches are instant (under 200 ms on the server, PIX-0 performance), offline, and work on the phone apps
  too (the same page).

## Non-goals

- Faces in new photos, naming, the People page, boxes in the viewer: those are the faces work (PIX-2.3, 7.3–7.5),
  next. Until then people search finds the photos the old app had named.
- Carrying search data inside the library folder (PIX-1.5's `.homepix/`): later. For now it lives in the app's
  own database (PIX-5.5).
- Searching file names, folders, cameras or places.
- A chat-style AI model to understand the words.

## Anti-goals

- A wrong match passed off as a sure one: weak description matches stay apart under "Possibly related".
- Words silently ignored: the page says how it read the search, so a misread is plain to see.
- Changing or deleting anything of the old app's: its database is only read.
- Opening the owner's photos to check results: tests use synthetic images and a synthetic database.

## What the owner sees

On the computer, a search field in the timeline's top bar. On a phone, a search icon (no tooltip: icon-only,
its name for screen readers) at the top of the timeline that opens the field.

The results page:

```
 ←  [ meir and rachel on a boat in 2026           ]
    Meir Garfinkel + Rachel Porter · 2026 · "on a boat" · 37 photos

    ▢ ▢ ▢ ▢ ▢ ▢        (the timeline's grid, best match first)
    ▢ ▢ ▢ ▢ ▢

    Possibly related
    ▢ ▢ ▢
```

- The line under the field says how the search was read, part by part.
- With a description, best matches come first, then "Possibly related" (at most 8, as in the old app).
- With only people and dates there's no "best": newest first, in the timeline's day groups.
- Opening a result opens the viewer, which swipes through the results; Back returns to the results (PIX-2.5),
  and the address (`/search?q=...`) keeps the search, so the phone's own back works and a reload stays put.
- No results: "No photos of Meir Garfinkel and Rachel Porter together in 2026."
- A first name shared by two people: "Which Meir?" with both full names to tap, each running the search with
  that name.
- While photos are still being read for search: "Still reading 1,200 of 5,800 photos for search", and the
  results cover what's read so far.

## How words are read (rules on the computer)

The search is split into parts, then the parts are joined back with "and" in the line above the results.

**People**
- A person's full name, any case: "meir garfinkel".
- The start of a longer name, two words or more, when only one person's name starts so: "ann marie" for Ann Marie Lee.
- A first name alone, when only one person has it; shared by two or more: "Which ...?".
- One wrong, missing or extra letter is forgiven in a name of 5 letters or more ("Rachell").
- "and", "&", "," and "with" between names join them: all must be in the photo.
- A name is read before a date word, except where the word is followed by a day or a year ("May 2026" is a
  date even if someone is named May).

**Dates**: the photo's taken date, the one the timeline sorts and shows by (`media/dates.py`: the earliest real
date in the photo, its name or the video's clock). Stand-in dates count like any other (the owner's call).
- A day: "May 4, 2026", "May 4 2026", "4 May 2026", "2026-05-04", "5/4/2026" (month first, US order).
- A month: "May 2026", "5/2026", "2026-05".
- A year: "2026", "in 2026".
- A span: "2023 to 2025", "2023-2025", "May to July 2026", "between 2020 and 2022".
- A day or month without a year: every year's ("May 4" is every May 4th; "July" every July).
- Photos dated only by when the file last changed (`file-modified`) match too, under their own heading at the end:
  "Date guessed from when the file changed".
- A photo with no date at all never matches a date.

**Description**: whatever's left, after dropping filler ("on", "in", "at", "a", "the", "photos of",
"pictures of"), goes to the search model. Nothing left: no description.

## How it's built (approach 1, the owner's pick)

### Approaches considered

1. **Bring the old app's data in once, then keep it current** (chosen: "1"). Nothing named or read is lost, and
   the new app never depends on the old one's file again.
2. Read the old app's database at every search: ties the new app to the old one's file layout forever, and new
   photos have nothing until the old app runs. Dropped.
3. Start fresh: the 57 people would be named again from scratch once faces exist. Dropped.

### What's there to bring in (counted, without opening a photo)

The old app kept its knowledge in the library folder: `<library>/.homepix/library.db` (here
`/tank/photos/homepix/.homepix/library.db`). Its `photos.qhash` is the same fingerprint the new index computes
(`media/fingerprint.py`, adapted from the same function), so photos match by content:

| | old app | matched in the new index |
|---|---|---|
| photos | 63,321 | 60,492 (of the new index's 60,678) |
| search readings (`photos.clip`, 512 float16) | 54,881 | 54,878 |
| photos with a named face | 22,144 | 22,144 |
| faces / named faces | 75,115 / 41,163 | |
| people | 57, all named | |

So about 5,800 photos are left to read for search.

### Bringing it in

- At start, for each library folder whose `.homepix/library.db` exists, once (a `kv` mark per library folder):
  read it (read-only, `mode=ro`), and copy in, matched by fingerprint:
  - every search reading;
  - the people (by name: the same name in two library folders is one person);
  - every face with its box, its recognition reading, whether it's hidden, locked or "not this person", and its
    person. The unnamed ones too: the faces work will need them, and reading them again costs hours.
- Old photos with no match in the new index are skipped and counted in the log.
- It runs in the background; search works meanwhile with what's in.

### Storing it (my call)

Keyed by fingerprint, like thumbnails, so moving or renaming a photo keeps its readings and faces:

- `search_vectors (fingerprint PRIMARY KEY, vec BLOB)`: 512 float16, unit length.
- `people (id, name UNIQUE)`.
- `faces (id, fingerprint, x, y, w, h, score, emb BLOB, person_id, locked, hidden, not_person)`, indexed by
  fingerprint and by person.

### Reading the rest

- The old app's model (MobileCLIP S0, ONNX, pinned revision and checksums in the old `core/ai/models.py`). The
  files are in the app's data folder already (`~/.local/share/homepix/models/`, the same folder both apps use);
  if missing, downloaded once from the pinned address with the checksums checked.
- Read from the 256 px thumbnail the app already has (a square crop of the middle at 256 px: exactly what the
  model looks at), not the original: no drive reads, and ~5,800 photos take minutes. A new photo is read as soon
  as its thumbnail is made.
- Videos are read from their thumbnail (a frame) too (my call: "boat" should find the boat video).
- In the background, at low priority, using at most half the CPU (as the old app).
- Code adapted from the old app (`core/ai/clip.py`, `clip_tokens.py`, `models.py`, `search.py`; same author,
  GPL-3.0 → AGPL-3.0, as earlier copies) into `apps/homepix/server/`. New dependency: `onnxruntime`.

### Searching

- The readings are held in memory as one matrix and reloaded when they change (as the old `SearchIndex`).
- People and dates narrow the photos first (SQL over `faces` and `items.taken`); hidden items and left-out
  folders are never found.
- A description scores every photo against the phrase (the plain phrase blended with "a photo of ..."). What
  counts as a match is judged against **the whole library's** scores for that phrase (the old median rule:
  clear matches ≥ typical + 2 × spread, possibly related ≥ typical + 1 × spread), then kept to the narrowed
  photos. So "on a boat" among Meir's 2026 photos still means a boat, even if most of them are on one.
- One server call: `GET /api/search?q=...` → how it was read, the matches, the possibly related, the
  date-guessed, and the reading progress; items in the timeline's shape.

## Constraints

- Under 200 ms per search on the server for the real library (60,000 photos), and within the speed test's
  250,000 (the e2e "speed" fixture gets synthetic readings).
- Memory bounded: the matrix in float16 (~60 MB for 60,000; ~250 MB for 250,000) or scored in chunks.
- Never exposed beyond the tailnet; the model download is the only outside address, pinned.
- Licences: all of it in `apps/` (AGPL-3.0); nothing in `packages/`.
- Tests: synthetic photos and a synthetic old database; the model in tests is a small stand-in except one test
  that runs the real one on synthetic images when the files are present.
- An ADR records the choices: rules, not a model, to read the words; the old app's data brought in by
  fingerprint; readings from thumbnails.

## Left to the builder

- The exact filler-word list and the typo check.
- How the field looks in the top bar, within the design system.
- Whether the reading progress also shows in Settings.
- How the results page reuses the timeline's grid and the viewer's swiping.
