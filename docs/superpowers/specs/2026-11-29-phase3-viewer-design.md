# Phase 3, second slice: homepix's viewer

Date: 2026-11-29. Status: approved by the owner, built and merged (PR #9).

## Why

The timeline shows thumbnails; the viewer shows the photo itself (PIX-2.8): full screen, zoom, previous and
next, videos playing, and what's known about it (PIX-2.9). The owner liked the old homepix's viewer and wants
its behaviour, in the photo-first look chosen in the mockups, on the computer and the phone.

## Done when

1. **Opening and closing.** Clicking or tapping a tile opens the viewer over the timeline: black background,
   the photo fitted to the screen. Back (the button, Escape, the browser's back, or on the phone a swipe down
   on the photo) returns to the same place in the timeline. The address is `/photo/<id>`, so a reload or a
   shared link opens that photo.
2. **Previous and next.** On the computer: the left and right arrow keys, Page Up / Page Down, and Space on
   a photo (on a video Space plays and pauses). On the phone: a swipe left or right. It goes across months,
   in timeline order; the previous and next photos are loaded ahead, so moving is instant.
3. **Zoom.** The mouse wheel zooms in and out around the pointer (it never changes photo); double-click or
   double-tap switches between fitted and 100%; + / − zoom, 0 fits, 1 is 100%; pinch on the phone. When
   zoomed, dragging pans. Zooming past screen size loads the full resolution. Up to 8×.
4. **On the computer** (the owner's design): only the photo, and a small bar at the top right with Back,
   Info and ☰ (round pebbles on a rounded bar). It fades after two seconds without the mouse moving, and
   comes back when it moves. Info (the button or **I**) opens a panel on the right **beneath** that bar: the
   bar stays exactly as it is, background included.
5. **On the phone:** only a white back arrow with no background, top left. A swipe up brings the info up
   from the bottom as a sheet; a swipe down puts it away. No hint text.
6. **Videos** play as they are, never converted (the owner): they start when shown, with controls along the
   bottom (play/pause, time, a seek bar, sound on/off). Space and Enter both play and pause; J and L jump 10 s
   back and ahead; M turns the sound off and on. On the computer the controls and the top bar fade and come
   back together. A video the browser can't play says so in words; on the computer it also offers **Open in
   another app**.
7. **Info** (PIX-2.9): the date and where it came from, camera, size, dimensions, GPS (as coordinates), the
   video's length, and where the file is (the library's name and the path inside it).
8. **Formats** a browser can't show (HEIC, DNG, TIFF) are shown as JPEG made by the server for display only;
   the files are never changed (PIX-1.2, PIX-G2).
9. **Speed** (ADR 0008's starting targets, measured on synthetic photos): a tap to the photo on screen
   within 0.3 s on the computer at home; the next photo, loaded ahead, within 0.1 s. The owner judges the
   feel on the real library.

## Decided with the owner

- Behaviour as the old homepix's viewer, with the old viewer's keys; videos in this slice.
- Look: "photo first" (B), with the owner's changes: the small top-right bar (Back, Info, ☰) on the
  computer; Info opens beneath the bar, which stays as it is; on the phone only a plain white back arrow, info
  by swiping up, no hint; on the computer the top bar hides and returns with a video's controls.
- The mouse wheel zooms; it never moves between photos.
- Space and Enter both play and pause.
- Videos are never converted; what the browser can't play says so.
- Approach A: our own viewer with `@use-gesture/react` for gestures.
- No blurry stand-in: a photo appears sharp, the first time (after the first build).

## Approaches

- **A. Our own viewer with a gesture library (`@use-gesture/react`)** (chosen). The library recognises
  pinch, drag, swipe and wheel reliably everywhere; what each does, and all of the look, is ours.
- B. A ready-made viewer (PhotoSwipe): proven gestures, but its own interface; meeting this design (the bar
  that stays over the info panel, swipe up for info, controls fading together) means working against it.
- C. Everything by hand: no dependency, but pinch and swipe recognition across browsers is where viewers go
  subtly wrong.

## Goals, non-goals, anti-goals

- **Goals:** the nine points above, on the computer and the phone.
- **Non-goals:** faces on the photo (N) and naming them; comparing duplicates; editing, rotating, deleting,
  keywords; slideshows; converting videos; maps for GPS; playing a Live Photo's motion (it shows its still
  photo for now; Claude's call, for a later slice).
- **Anti-goals:** changing any file (PIX-G2); hover tooltips; anything that styles the timeline's tiles;
  Claude looking at the owner's real photos (checks use synthetic ones).

## The design (Claude's calls, open to correction)

**Server** (`apps/homepix/server/homepix_server/`):
- `GET /api/item/{id}` → the info (fields above), read from the index and the file (from the old
  `core/info.py`'s EXIF reading).
- `GET /media/{id}/screen` → the photo fitted within 2,048 px (or a video's frame), WebP, made on first ask
  and kept by fingerprint in the data folder, served immutable.
- `GET /media/{id}/full` → the original file when a browser can show its format, else a full-size JPEG made
  on first ask and kept the same way.
- `GET /media/{id}/video` → the video file as it is, with byte ranges (so seeking works).
- `POST /api/item/{id}/open` and `/show` (owner only): open in the computer's default app, show in its file
  manager (the server does it, ADR 0013).
- A file whose library is unplugged answers "This photo's drive is unplugged" (thumbnail still shown).

**Page** (`apps/homepix/web/src/viewer/`):
- `Viewer` over the timeline at `/photo/<id>`; the timeline stays mounted underneath (its place kept).
- The order of items comes from the timeline's month lists (`useTimeline`), fetching the next or previous
  month when reaching its edge.
- Each photo shows only once a sharp image has loaded, on black until then: never a blurry thumbnail first
  (the owner, 2026-11-29: "every photo opens blurry and then sharpens? not ok"; the old homepix didn't). That's
  `screen`, or straight away `full` on a screen bigger than the screen image; `full` also once zoomed past it.
  The previous and next `screen` images are loaded ahead.
- Gestures with `@use-gesture/react`; the photo is moved and scaled with a CSS transform (fast, no layout).
  On the phone, a horizontal swipe at fitted zoom changes photo; when zoomed, dragging pans.
- Computer bar: a `Bar`-like rounded strip with three `Pebble`s, top right; `Info` toggled. The info panel
  is a right-hand panel on layer 1; the bar sits over its top.
- Phone: a back arrow (white icon, no pebble background) and a bottom sheet for info.
- ☰ in the viewer (computer): on the computer itself, Open in another app and Show in folder; everyone:
  Download (the original).
- Video: the browser's `<video>` with our own controls on the design system (no native controls, so the
  look and keys are ours).

## Left to the builder

Thumbnail-to-screen crossfade timing; swipe distances and speeds; zoom steps (1.2× a wheel notch, as the old
viewer); the screen image's size and quality; library versions (two weeks or older); test structure.
