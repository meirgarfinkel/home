# 0023. Search: plain rules for the words, readings from thumbnails

- Status: accepted
- Date: 2026-12-04

## Context

The owner wants one search box for people, the taken date and what's in the photo, together ("Meir Garfinkel
and Rachel Porter on a boat in 2026"; "may 4, 2026" alone). The old homepix had search by description
(MobileCLIP S0) and 57 named people, kept in each library folder's `.homepix/library.db`. The design is
`docs/superpowers/specs/2026-12-04-homepix-search-design.md`.

## Decision

- **Plain rules read the words** (`search/words.py`): people's names (full, a unique first name, one letter off
  in names of 5 letters or more), dates (a day, a month, a year, a span, a day or month of every year; month
  first, "5/4/2026" is May 4), and the rest, minus filler, is the description. No language model: instant,
  offline, predictable, and the page says how it read the search.
- **The old app's knowledge was brought in once** (its search readings, people and faces, matched by
  fingerprint), for the owner's own library. That code was removed on 2026-12-07 (ADR 0026: no code for moving
  off the old apps); what it brought in stays in the owner's index as data.
- **Everything search knows is kept by fingerprint** (`search_vectors`, `faces`), so a moved or renamed photo
  keeps it.
- **Photos are read from their 256 px thumbnails** (`search/reader.py`), the middle square the model looks at
  anyway: no drive reads, minutes for thousands of photos.
- **A description is judged against the whole library's scores** (median and spread, as the old app), then
  kept to the photos people and dates narrowed to.

## Alternatives

- Reading the old database at every search: ties the app to the old layout forever, and new photos would have
  nothing until the old app ran.
- Starting fresh: the 57 people named again by hand.
- A small language model to read the words: slower, less predictable, and a large download for little gain
  over names and dates the app already knows.

## Consequences

- Faces in new photos come with the faces work (PIX-2.3, 7.3); until then people search finds what the old
  app named.
- Search data lives in the app's database, not yet in the library folder (PIX-1.5's portable copy).
