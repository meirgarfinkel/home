# Architecture

Status: planned, nothing built. This page describes the agreed shape (ADRs 0002 to 0005); it gains API shapes
and tables as each part is built.

## Services and how they talk

```mermaid
flowchart LR
  subgraph devices[Owner's devices on the tailnet]
    phone[Phone browser]
    laptop[Laptop browser]
  end
  subgraph home[Home machine]
    ts[Go helper per app, tsnet<br/>HTTPS, MagicDNS]
    pix[homepix server<br/>FastAPI + SQLite]
    docs[homedocs server<br/>FastAPI + SQLite]
    view[homeview server<br/>FastAPI + go2rtc, ADR 0035]
    files[(Library folders,<br/>document folders)]
    cam[Camera on the LAN]
  end
  phone -->|HTTPS| ts
  laptop -->|HTTPS| ts
  ts -->|localhost + identity headers| pix
  ts --> docs
  ts --> view
  pix --> files
  docs --> files
  view --> cam
```

- Each app is one server process that serves its API and its built web UI, listening on localhost only.
- The app's Tailscale helper is the only way in from other devices (ADR 0017). No Funnel, no port forwarding.
- The apps are fully separate (ADR 0009): three addresses, three icons, no shared login, shell or links, and
  each installable without the others. Shared packages are bundled into each app at build time. Each app is
  its own machine on the tailnet, named after the app (`https://homepix.<tailnet>.ts.net`), through its own
  helper (ADR 0017).
- Starting an app (`packages/core`, `launch.run_app`): one copy only (a second start opens the browser on the
  running one); the server on 127.0.0.1 at the app's port (homepix 47250, another free port if that's taken);
  the helper started with a random per-run secret; the browser opened, except at login (Start with this
  computer waits quietly in the tray; the autostart entry adds `--at-login`, never typed by people); the tray
  icon (Open, Use on your phone, Auto start, Quit). On a Linux computer with no screen (no `DISPLAY` or
  `WAYLAND_DISPLAY`: a Raspberry Pi over SSH; ADR 0040) there's no tray or browser: it prints its address and the
  SSH tunnel that reaches it (the tunnel's browser is the computer's own to the gatekeeper), Auto start is a
  systemd user service started at boot, and a folder is chosen by typing its path, since no folder window can show.

## Network and auth

- On the app's own computer it's opened at `localhost` with no Tailscale; every other device uses the tailnet
  only (ADR 0011). The server rejects unknown `Host` headers and cross-site requests.
- HTTPS certificates come from Tailscale for the app's `*.ts.net` name.
- Tailscale is built into each app (ADR 0017): a small Go helper runs `tsnet` under the app's name, listens
  only on the tailnet (HTTPS with HTTP/2, so a screen of thumbnails comes down one connection at once; tsnet's
  own `ListenTLS` offers only HTTP/1.1), and forwards to the server on localhost with who is asking (from `WhoIs`) and a
  per-run secret the server checks. Built in phase 2; proven on the owner's phone in the phase 2 check.

## Web UI

React and TypeScript, built with Vite into static files the app's server serves (ADR 0007): React Aria
Components for behaviour, Motion for springs, TanStack Virtual for big grids. Speed rules and budgets are in
ADR 0008; in short, homepix's timeline gets a small months-and-counts index first, lays out square tiles by
arithmetic, fetches each month's photo list and thumbnails only as they near the screen, and thumbnails are
immutable, cached files named by fingerprint. The grid's tiles are unstyled plain images.

homepix's timeline (`apps/homepix/web/src/timeline/`): `layout.ts` turns months and counts into rows (a
heading, then tile rows) whose places are running totals; TanStack Virtual draws only rows within about 1.5
screens; `useTimeline` polls `/api/timeline` (every 2 s while indexing) and fetches a month's compact list
(`/api/timeline/<YYYY-MM>`) as its rows come near. Grid size: − and + pebbles, Ctrl + wheel, Ctrl ±, pinch,
remembered per device. The bar is the logo, −, + and a ☰ menu holding Settings, Use on your phone (on the
computer itself) and what HomePix is doing (indexing, unplugged drives, errors; not files that couldn't be read), not above
the library (the owner's choice). Settings and Use on your phone are pages of their own whose bar is the logo (the
old homepix's, unchanged, `web/src/assets/homepix-icon.svg`; it goes home, and a phone's own back works too), their title in the middle, and ☰. A tile is a light grey box until its thumbnail loads; a missing thumbnail is
asked for again every few seconds. The scrubber is the old homepix's, ported (the owner's choice): every year gets room
for its label and the rest is shared by size, short lines between years, the current year in the accent, a
bar as tall as what's on screen, click a year to go there, drag to follow live; the month shows only while
pressing (no hover tooltips). On touch screens (`pointer: coarse`) it's a small handle instead (`FastScroll.tsx`),
a little in from the screen's right edge (clear of the phone's back gesture): shown while scrolling, the month (clear of the thumb) only while dragging,
photos at full width. It keeps its own copy of the scroll position, so scrolling re-renders only it.
The timeline, measured on 250,000 synthetic photos (`e2e/speed.spec.ts`): first screen about 0.3 s, a jump to the
oldest year about 0.1 s, no blank tiles in a fast scroll.

The viewer (`apps/homepix/web/src/viewer/`) opens at `/photo/<id>` over the still-mounted timeline. It walks
items in timeline order through the month lists (`useItems`); keys work out where to go when pressed, from a
place updated the instant the viewer moves, and are listened to once (a key that wakes the faded bar redraws
mid-key, and a swapped listener would miss it). `Stage` zooms and pans with one CSS transform (`zoom.ts` holds
the arithmetic; `@use-gesture/react` the wheel, pinch and drag). On computers a small top-right bar (Back,
Info, ☰) fades after 2 s, and the day it was taken ("Dec 2, 2026", plain white text, top centre) with it; Info
opens a panel beneath it. On touch screens a white back arrow and the day, and along the bottom Share and Delete as icons alone (the owner's choice); a swipe up brings the info sheet. Videos play in `<video>` with our own controls. The viewer takes the focus, and the
timeline under it is inert.

Loading (ADR 0019): a photo is one rectangle of its shape, known from the month list (`Photo.tsx`): dark
grey, then its 480 px preview, then the smallest sharp size that covers the screen (`sharpLevel`: 1,440 on a
phone, 2,048 on most computers, the full file on a 4K screen), sharpening in place (shown once decoded, over
the preview, which stays: no black frame between); zooming steps up, each
bigger size out of sight until downloaded and decoded. Never a thumbnail (they're square crops). The photo
you're on loads first, at high priority; its neighbours' previews at once and their sharp images once its own
has arrived; a touch on a tile starts loading before the finger lifts (cancelled if it's a scroll), as images
the viewer's share, so nothing downloads twice. The opened photo shows its preview only after 120 ms, so on a
fast connection the sharp image shows directly.

A sideways drag at fitted zoom slides a strip that holds the photo and its neighbours (`useSlide`,
`slideOutcome`): past a quarter of the screen or a flick it moves on, else it springs back. Each neighbour is a
new image element, keyed by item (a reused one would show the photo before it), drawn exactly as the stage
will draw it; their info is loaded ahead. Measured on synthetic camera-sized photos (`e2e/viewer.spec.ts`):
opening one about 70 ms, the next about 15–45 ms; on an emulated phone at 1.5 Mbit/s and 150 ms, the preview
about 0.18 s after the tap and the sharp image about 0.1 s later.

## Shared code

- `packages/core` (Python): the app's folders, the request gatekeeper (who is asking, from where), running
  and watching the Tailscale helper, one copy only, auto start, the tray, start-up, and the setup's finished flag
  (`home_core.setup`: `setup.json` in the app's data folder; `GET /api/setup`, `POST /api/setup/finish`, the
  computer only; an install already set up when it's first read counts as finished). Background
  jobs and thumbnails come in phase 3 with homepix's first real job.
- `packages/tailnet` (Go): the Tailscale helper (ADR 0017).
- `packages/design`: tokens, textures, components (see DESIGN-SYSTEM.md).

homepix's search (`apps/homepix/web/src/search/`, ADR 0023): a search field in the bar (on a phone, a search icon
that opens it) goes to `/search?q=...`. `useSearch` gives the results in `useTimeline`'s shape, each group a
"month", so the timeline's grid shows them (with the groups' own headings; the scrubber when they're in date order, people and dates alone, not
best match first) and the viewer walks
them; a photo opened from results carries the search in its history state, so Back returns to them. Above the
grid, how the search was read ("Ann Lee · 2026 · "boat" · 3 photos"), "Which Meir?" for a shared first name, and
"Still reading N of M photos for search" while photos are being read. The bar stays one line; on a phone the open field takes the − and +'s place (logo, field, ☰; pinching sizes the
grid), and they come back when it's closed or left empty. ✕, or erasing the words, goes back to the whole library.

## Data

Each app keeps its own SQLite database in its own data folder (WAL mode; schema version in `user_version`).

**homepix** (`apps/homepix/server/homepix_server/db.py`, a fresh schema designed around the timeline; of the old
app's `.homepix/library.db` in each library folder, only its people, faces, search readings and "not duplicates"
pairs are brought in, once, by search):
- `libraries`: a library is stored by its drive's identity (filesystem UUID on Linux, volume GUID on
  Windows, else the mount point) and its folder inside that drive, so a drive back under another mount point
  or letter is the same library (`drives.py`).
- `items`: one per photo, video or Live Photo (a Live Photo's movie is a column, not an item), with its
  fingerprint, local `taken` time (`YYYY-MM-DD HH:MM:SS`, PIX-3.3), `month` (202603), size, dimensions (the
  photo's own, upright; before version 9 they were the 640 px decode's, read again by duplicates' reader),
  video length, and an error for files that can't be read (kept out of the timeline). Indexed on
  `(month DESC, taken DESC, id DESC)`.
- Months and their counts are kept in memory and refreshed when the index changes (not when only search data
  does).
- `search_vectors` (fingerprint, 512 float16), `people` (name), `faces` (fingerprint, box, recognition reading,
  person, locked, hidden, not this person, its size where it was read): search's and people's, kept by
  fingerprint (ADR 0023); `faces_read` (fingerprint): photos read for faces.
- `items.phash` (a photo's perceptual hash), `dup_apart` (pairs of fingerprints that aren't duplicates) and
  `dup_choices` (a group's remembered keeper and Skip for now, keyed by its fingerprints): duplicates'.
- `declutter_kept` (fingerprint): photos kept on Declutter, not listed again (version 10).

**Indexing** (`indexer.py`, one background thread, read-only on the library): at start-up, after Add folder,
and every 10 minutes. Hidden folders and files (names starting with `.`) are never entered or read, and links
aren't followed (`media/scan.py`). A library whose drive or folder is missing, empty or unreadable is
offline: nothing is removed (PIX-G4). New and changed files get their date, kind and thumbnails in batches of
100, so the timeline fills in as indexing goes. A short clip within 2 s of a photo's recorded time becomes
that photo's motion.

**Thumbnails** (`thumbs.py`): two square crops per item, 256 and 640 px, WebP (measured against AVIF), named
by fingerprint, served at `/thumbs/<fingerprint>-<size>.webp` with immutable caching.

**The viewer** (phase 3, second slice): `GET /api/item/<id>` gives what the info panel shows (`info.py`, from
the index and the file's EXIF). A file is only reached through its index row: the library's current folder
plus the row's path, never leaving it and never through a link (`info.resolve`). `GET
/media/<id>/screen/<fingerprint>?size=480|1440|2048` is the photo (or a video's frame) within that many
pixels, WebP, made once on first ask (the 480 preview while indexing) and kept by fingerprint in the data
folder (ADR 0019); the month list carries each item's shape; `/full/<fingerprint>` the original when a browser can show it,
else a full-size JPEG kept the same way (a camera JPEG decodes at half size for the screen image, and
WebP's quickest setting is used: about 145 ms for a 12 MP photo, against about 450 ms); `/video` the file as it is with byte ranges (never converted);
`/download` the original. `POST /api/item/<id>/open` and `/show` (owner only) use the computer's own apps.

**Changes to files** (imports, slice 1; ported from the old homepix): `fileops.py` journals every change in the
index's `ops` and `op_steps` tables before any file is touched, moves in two phases (each file to a hidden name
beside itself, then to its destination), and updates the index in the same transaction that marks a step
finished, so a crash at any moment loses nothing (`recover()` at start). Undo and redo replay an operation
backwards. Nothing is overwritten (`safefs.py`: no-replace renames, copies through a hidden part-file);
deletions go to the system Trash (`trash.py`: freedesktop on Linux, a drive's own Trash on another drive, the
Recycle Bin on Windows), and a trashed photo's index row is kept in its step, so undo puts the same item back
(same id) without reading it again. A photo's Live Photo movie and sidecars go with it. `changes.py` runs one
change at a time on its own thread, holding a lock the indexer also takes around scanning and indexing a
library, so the two never interleave. Routes: `POST /api/item/<id>/delete`, `GET /api/changes/last`,
`POST /api/changes/undo|redo` (for everyone the gatekeeper lets in, ADR 0015).

**Imports** (slice 3): `imports.py` (what an import may be), `incoming.py` (what's new in a Comes from folder and
the steps to bring it in) and `importer.py` (a thread: checked at start, listed every minute, fully every hour;
each batch one change in the `changes.py` queue, indexed before it counts as done); routes under
`/api/imports` (`imports_api.py`).

**Receiving from the phone** (slice 4, ADR 0021): `phones.py` pairs a phone (a tailnet login and device plus a
token, kept as its SHA-256 in `phones`) and gives it an import of its own, from `<data dir>/phones/<id>/` into
`<first library folder>/<phone name>`. `receive.py` takes its files: `.receiving/<sha256>.part`, resumed from
the bytes on disk, checked against its SHA-256, renamed (never over anything) to its path on the phone.
`phone_api.py`: `POST /api/phone/have`, `PUT /api/phone/file/<sha256>`, only for the paired phone; the
gatekeeper's `token_paths` lets them through without the page's `Origin`.

**Pairing** (part 2, ADR 0022): `phones.Codes` keeps the one code shown now (in memory, 10 minutes, used once);
`/api/qr?for=pair` makes a new one and draws `homepix://pair?host=<tailnet address>&code=<code>`. The app sends it
to `POST /api/phone/pair` as `Bearer <code>` from its own tailnet device (`homepix-<phone name>`); the phone is
named after that device. `/api/phone/paired` (the newest phone) lets Use on your phone say when it's paired.

**The phone app's core** (`apps/homepix/phone/core`, Go, ADR 0022): `tsnet` with the phone as its own device
(`homepix-<phone name>`, state in the app's private folder); `Pair` sends the scanned code to
`/api/phone/pair` and keeps the computer's address and token in `paired.json` (0600). On Android the app hands
it the network interfaces (`SetInterfaces`), which Android 11+ won't let Go list. It reaches only the tailnet:
a code must name a `*.ts.net` host, and every connection it makes is refused unless the far end is a Tailscale
address. The page's way in (`PageAddress`): a server on `127.0.0.1` at the port it had last time when that's free (the web view keeps
what it downloaded per address); the web view's opening `/<secret>/` sets an HttpOnly, SameSite=Strict cookie holding the secret and redirects to `/`, so the page
sees its own paths; after that only requests with the cookie (or the secret path) are forwarded to the computer
over Tailscale, streaming, with Host made the computer's, the page's own Origin made the computer's (any other
Origin is passed on, for the gatekeeper to refuse), and Authorization, Cookie and the helper's headers removed. The library's thumbnails are kept on the phone
(`thumbs/`, up to 500 MB, the least recently used going first, forgotten on sign-out) and answered from there:
the web view's own cache is small, and the photos opened push them out.
Sending (`Send`, one run at a time): the app lists its files (key, path, size, time) and reads them through a
`Files` it implements; the core fingerprints each new file (quick and SHA-256, kept in `sent.db`'s `seen` table
so a run cut short doesn't read them again), asks `have` in batches of 20 and sends the rest in 4 MiB chunks
from what the computer has; a file the computer refuses, or one longer than listed (still being written), waits
for the next run; finished files go in `sent`, forgotten when the phone is paired again or signs out.
`StopSending` ends a run after the chunk on its way; `Status` says how it went, in words. `Fetch` (Share) gets
an original into the core's `share` folder, asking as the page does.

**The phone apps** (`apps/homepix/phone/android`, Kotlin; `apps/homepix/phone/ios`, Swift; ADR 0022): thin
shells around the core (`build-core.sh` makes an `.aar` or an `.xcframework` with `gomobile`). The first-run
screens come from one table, `setupState(signIn, paired, askedPhotos)`; then the library is the page in a web
view on the core's address, with `window.HomePixApp` (`share(id)`, `settings()`) for Share and ☰ → Sending from
this phone. Android: Compose screens, Google's code scanner, WorkManager (a gallery trigger, every 6 hours, and
each time the app opens; unmetered unless mobile data is on, battery not low), MediaStore's DCIM read through
content URIs (originals, with their location). iPhone: SwiftUI, AVFoundation's QR reader, PhotoKit originals
copied to `tmp/` one at a time (never from iCloud), `BGProcessingTask` and `BGAppRefreshTask` plus a run whenever
the app is open; the project is generated by XcodeGen from `project.yml` and built on a Mac.

**homedocs** (`apps/homedocs/server/homedocs_server`, ADR 0026, 0034). Its
library is `homedocs.db` (SQLite, WAL) in its data folder: `files` (path, name, size, modified time, content
hash, status `pending`/`indexed`/`failed`/`skipped` with the reason, offline), `chunks` (each passage: file,
place, pages, headings, its start and end in the file's text as `parsers.py` reads it, the text), `chunks_fts`
(FTS5 over the file name, headings and text, Porter stemming; kept by `store.py` in the same transaction as the
passages), `dense` (each passage's vector per model, float32, with a fingerprint of the text so a copy reuses
it) and `sparse_terms` (expanded words per model; unused by default). `parsers.py` and `pdf_layout.py` read
PDF (PDFium, in reading order, running headers and footers dropped, page breaks joined), Word, Markdown and
text; `passages.py` splits into about 100-word passages; `indexer.py` scans the folders, reads new and changed
files, and embeds passages in batches. `engine.py` holds the library, the models (`models.py`, ONNX Runtime,
each listed in `models.json` with its revision and sha256, files in `$HOMEDOCS_MODELS`) and the searcher:
`search.py` runs keyword and meaning search, merges them by rank, and re-ranks the best 20; `quote.py` has the
marker mark the best 5 and makes the answer (`answered`, `maybe`, `not_found` with the closest, or `empty`),
each piece a phrase, its sentence and its context, as places in the file's text. `api.py`: `POST /api/ask` (the
quotes, with the conversation's earlier questions; a "tell me about" list at once when `understand.py`'s rule
spots one, built by `about.py`) and `POST /api/more`, which streams the rest as server-sent events
(`Engine.more`): `understand.py` has the chat model split the question into parts (each searched and quoted)
or spot "tell me about"; `written.py` writes the answer from the quoted passages (0.13's prompt, sums worked out
by the app, each sentence checked). The chat model runs in llama.cpp's own `llama-server`, a child process on
127.0.0.1 (`chat.py`, ADR 0034). A new question stops the rest of the one before.
The eval (`evals/`, a development tool) indexes its documents into `~/.cache/homedocs-dev/evals`, one index per
way of splitting.

**homeview** (`apps/homeview/server/homeview_server`, ADR 0035; port 47270). `settings.py` keeps the cameras (a
list; the first is shown) in `settings.json` (0600); only id, name, kind, address and whether it moves reach a
page. `go2rtc.py` runs go2rtc (pinned in `go2rtc.json`, fetched by `tools/fetch_go2rtc.py`; in a download, the
bundle's `go2rtc/` folder) as a child on 127.0.0.1 with only its API, from one supervisor thread that starts it
again if it stops; its config (0600) holds the logins. `live.py` passes the page's WebSocket
(`/api/cameras/{id}/live`) on to go2rtc's MSE WebSocket, codecs checked, its errors replaced by a plain one.
`ptz.py` holds a move while the page repeats it (stopped 1.5 s after the repeats stop); `cameras.py` makes each
camera's mover: `kasa/` (the LINKIE API over pinned TLS, discovery on UDP 9999, onboarding a new camera,
`follow.py` finding it again at a new address) or `onvif/` (SOAP with WS-Security, WS-Discovery, RTSP DESCRIBE).
`routes.py` and `setup_routes.py` are the API; setup and removing are the owner's. The page (`apps/homeview/web`):
`live.ts` and `player.ts` play the stream through Media Source Extensions near the live edge and reconnect every
3 s; `hold.ts` repeats a held move.

**Search** (`search/`, ADR 0023): `oldlibrary.py` brings in the old app's people, faces and readings at start,
once per library folder (a background thread). `reader.py` (a thread at low priority, woken after each indexing
pass) reads unread photos, newest first, from their 256 px thumbnails with the search model (`model.py`:
MobileCLIP S0 through onnxruntime, its files in `<data dir>/models/`, downloaded once, pinned, checksums
checked; the old app's copies are used where they are). `words.py` reads a search; `engine.py` narrows by people
(a face of each, not hidden) and the taken date in SQL, and scores a description against every reading held in
memory, judged against the whole library (clear: median + 2 spreads; possibly related: + 1, at most 8; a date
guessed from the file in its own group last). `GET /api/search?q=` (`api.py`), for everyone the gatekeeper lets
in. Measured: 60,000 readings scored in well under 200 ms.

**People** (`people/`, ADR 0024; the people design, slice 1): `finder.py` is the old app's face finder (YuNet and
SFace through OpenCV, the old pinned model files), `rules.py` its numbers unchanged, `recognize.py` its
recognizing (`auto_assign`: faces read a page at a time, worked out without holding the index, written in one
short transaction that a naming meanwhile wins). `reader.py` (a thread at low priority, woken after each
indexing pass) reads every photo and Live Photo not in `faces_read`, newest first, from the original at 1,024 px,
then recognizes. A photo on an unplugged drive waits for the next pass; one that can't be decoded is marked read.
After each pass `oldlibrary.bring_in_face_marks` brings in, once per library folder, which photos the old app
had read and each face's size.

People's pages (the people design, slice 2): `people/naming.py` is the old app's changes to who's who (name, not
them, confirm, no one I know, rename, merge, forget), each one step (action `people`) in the journal, applied in
the transaction that marks it finished, undone and redone like a change to files (`fileops`). What a naming would
recognize is worked out with the change laid over the faces read (`recognize`'s overlay), never by making it and
rolling back on the shared connection. `people/pages.py` is what the pages show (Who is this? groups, kept until
faces, names or photos change; the follow-up; everyone named with a portrait; someone's faces and photos),
`people/pictures.py` the 160 px face pictures (cut from the original, kept under `thumbs/faces/` by fingerprint
and box), `people/api.py` the routes (`/api/people…`, `/api/faces/{id}/picture`). The page: ☰ → People
(`/people`), `/person/<id>` (their photos in the timeline's grid, walked by the viewer like a search),
`/person/<id>/faces`, `/who`.

**Duplicates** (`duplicates/`, the duplicates design): `reader.py` (a thread at low priority, woken after each
indexing pass) gives each photo a perceptual hash (`phash.py`: pHash of its 480 px preview shrunk to 320 px).
`find.py` is the old app's rules unchanged (exact: same fingerprint and whole-file hash; near: at most 4 of 64
bits apart and search readings at least 0.95 alike, never two shots within an hour or a RAW file), with the
hashes compared only when one of their five chunks matches (finds exactly the pairs comparing all would; about 1 s for
60,000 photos), and the keeper chosen by pixels, format, size; the groups are kept until anything they depend on
changes. `plan.py` plans Move all: each kept copy first takes the date, location, description and keywords only
its extras have (written into the file through ExifTool, ADR 0025: `media/exiftool.py`, `media/metadata.py`; a
file named by its date renamed to the new one), then every extra goes to the Trash with its Live Photo clip and
sidecars, all one change (a kept copy outside the year folders first takes a tidy extra's place, with its own
extension); it runs only if nothing in its preview has changed (a token over the files' sizes and
times). Writing details is a journal step (`meta`, the old values kept to write back); the file's fingerprint
changes, and what's kept by fingerprint (faces, readings, "not duplicates" pairs, thumbnails and previews)
follows it (`keyed.py`), copied while another item still has the old one. "Not duplicates" is a step (`apart`)
on the index alone. `api.py`: `/api/duplicates…`. The page: ☰ → Duplicates (`/duplicates`); a copy opened from it
is walked by the viewer with its group's other copies.

**Declutter** (`declutter/`, the declutter design): `find.py` is the old app's `junk.py` (its descriptions of five
kinds of junk and of ordinary photos, odds at a sharpness of 100, listed at 0.6 of the odds or more), scored
against the search readings `Search` already holds (`Search.likeness`), so nothing is stored or read again; only
the readings over the bar are looked up in the index. Never listed: photos with someone named, left-out ones,
unread ones and kept ones. Keep is a step (`kept`) on the index alone; Move to Trash is the trash plan, one change.
`api.py`: `/api/declutter…`. The page: ☰ → Declutter (`/declutter`), its tiles ticked as on Who is this?
(`TickGrid.tsx`, and `useSweep.tsx`: shift-click ranges, a mouse drag's rectangle); a photo opened from it is walked by the viewer with its section's others.


**homeplay** (`apps/homeplay/phone/android`, ADR 0037): an Android app with no server. `PlaybackService` (Media3) holds
the player and its queue, and goes on with the screen off; the screens (Compose, `MainActivity`) connect to it and show
what it reports, so they can close at any time. A web platform is a `WebSource` (`YouTube.kt`); a song carries its page's
address, and the audio link is looked up when the player opens it. Phone songs come from Android's MediaStore. The saved
playlists are one text file in the app's own storage. The look comes from `apps/phone-shell/android`.

**The phone apps' updates** (ADR 0038): `AppUpdates` in `apps/phone-shell/android` reads the releases list for the
newest `<app>-android-<version>` with an APK. It checks the download against its release's `SHA-256:` line and hands
it to Android's `PackageInstaller`. `UpdateReceiver` opens Android's confirmation. HomePlay shows it as ☰ → Updates.
In the other apps, `WebPage` gives the page `window.HomeAppUpdates`, and their Settings show `AppUpdateOffer`
(`packages/design`).

**A renamed computer** (`apps/homepix/phone/core/follow.go`): a pairing keeps the computer's Tailscale node with its
name. When the page's request can't reach the computer, the core looks the node up and follows it to its new name. A
pairing from before this finds the one online device in its tailnet named as the app. Until it answers, the page
shows "<App> isn't answering" and tries again every 5 seconds.
