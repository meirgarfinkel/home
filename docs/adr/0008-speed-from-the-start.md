# 0008. Speed is designed in from the start

- Status: accepted (the budget numbers are starting targets; see "Judged by feel")
- Updated: 2026-11-28
- Date: 2026-11-27

## Context

homepix must be as fast as possible in real use with big libraries: about 30,000 photos and 3,560 videos
today, designed for 250,000 (PIX-G5). The old Qt timeline was fast because it drew only the rows on screen,
with square tiles whose positions are pure arithmetic (a binary search finds what's on screen), and loaded
thumbnails 1.5 screens ahead. A browser adds a network hop (on a phone away from home, possibly a relayed
Tailscale connection), image decoding in the browser, and React's re-render cost. The tactile style adds
another risk: live SVG filters and stacked shadows are expensive when repeated on thousands of tiles.

## Decision

Speed is a requirement with numbers, measured by automated tests on a **synthetic 250,000-photo library**
(generated images only, never real photos), from the first version of each screen.

**Rules**

1. **Layout without photo data.** The timeline keeps square tiles. The server sends a small index first
   (months and their counts); every tile's position is arithmetic from it, so the scrubber can jump to any year
   at once. Each month's photo list (ids, flags, video lengths, as compact arrays) is fetched as it nears the
   screen.
2. **Only what's on screen, plus a margin,** is in the page; thumbnails load a screen or more ahead, the
   nearest first, and requests for rows scrolled past are cancelled.
3. **Thumbnails made once on the server,** at fixed sizes for the grid and the viewer, in a modern format
   (WebP or AVIF, chosen by measurement), named by fingerprint and served with immutable caching, so the
   browser never fetches one twice.
4. **React stays out of the hot path.** Scrolling and selection never re-render the whole grid: a tile
   re-renders only when its own data changes; shared state uses fine-grained subscriptions.
5. **Press feedback never waits for anything.** A press shows within the same frame, using only `transform`
   and `opacity` (plus precomputed shadows); the network request follows.
6. **The photo grid has no styling** (the owner's call). Tiles are plain images in plain cells: no
   shadows, textures, borders, rounded corners, filters or press animation on the tiles themselves. The
   selection mark and the video length are the only things drawn over a tile, kept as simple as possible.
   The tactile style lives in the chrome around the grid (bars, menus, buttons, panels). Textures there are
   pre-rendered images or one layer behind the page, never a live filter per element.
7. **The server answers from memory where it can:** search vectors in memory as today (under 200 ms), the
   timeline index cached and updated when the library changes.

**Budgets (starting targets)**: on the home Wi-Fi with a laptop, and away on a phone over the tailnet:

| | Laptop, home | Phone, away |
|---|---|---|
| Timeline from opening to first screen of thumbnails | 1 s | 2 s |
| Scrubber jump to any year, thumbnails shown | 0.3 s | 0.8 s |
| Scrolling | 60 fps, no blank tiles at normal speed | no dropped-frame jank; blanks fill within 0.3 s |
| Search, typed to results on screen | 0.5 s | 1 s |
| Viewer, next photo (preloaded) | 0.1 s | 0.2 s |
| Press feedback | same frame | same frame |
| Browser memory, any library size | bounded (target under 500 MB) | bounded |

**Judged by feel.** The owner doesn't set speed numbers: they want every app to feel very quick, and when
something doesn't, it's tweaked and tested until it does. So the budgets above are starting targets Claude
owns, not the owner's limits. They're measured by the automated tests, catch a screen getting slower, and are
tightened whenever the owner says something feels slow, even if it meets them. Where a number and the feel
disagree, the feel wins.

## Consequences

- The synthetic-library generator and the performance tests are built in phase 2 or at the start of phase 3,
  before homepix's screens.
- The design system's tactile tokens stop at the grid's edge (DESIGN-SYSTEM.md).
- A screen that misses its budget, or that the owner finds slow in use, isn't done.
