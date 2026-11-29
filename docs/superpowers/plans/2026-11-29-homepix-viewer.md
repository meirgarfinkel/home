# homepix Viewer (Phase 3, Second Slice) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Open any timeline item full screen: photos fitted and zoomable, videos playing as they are, previous/next in timeline order, info on demand, in the owner's "photo first" design on the computer and the phone.

**Architecture:** The server adds an item lookup and info reader, and serves each item three ways: a cached 2,048 px "screen" image, the full photo (the original, or a cached JPEG for formats browsers can't show), and the video file with byte ranges. The page adds a `/photo/<id>` route rendering a `Viewer` over the still-mounted timeline; it walks items through the timeline's month lists, preloads neighbours, and handles zoom, pan and swipes with `@use-gesture/react` and CSS transforms. Chrome differs by device: a small fading top-right bar with an info side panel beneath it on computers; a bare back arrow and a swipe-up info sheet on touch screens. Videos use `<video>` with our own controls.

**Tech Stack:** FastAPI/Starlette (`FileResponse` with ranges), Pillow + pillow-heif; React 19, `@use-gesture/react` 10.3.1, `@home/design`; Vitest, Playwright.

**Spec:** `docs/superpowers/specs/2026-11-29-phase3-viewer-design.md` (and PIX-1.2, 1.3, 2.8, 2.9, G1, G2, G6; ADR 0008, 0013)

## Global Constraints

- Never read the owner's photos; all checks use synthetic libraries. Never change a library file (PIX-G2): conversions and screen images are written only to HomePix's data folder.
- A file is served only through its index row: the path is the library's current root + the row's `rel_path`, resolved and checked to stay inside that root. Unknown id → 404; unplugged library → 404 with "This photo's drive is unplugged."
- No hover tooltips; icon-only pebbles have `aria-label`s ("Back", "Info", "Menu"); the phone's back arrow is an icon button with `aria-label="Back"`.
- Keys (computer): ←/→ and Page Up/Page Down previous/next; Space next on a photo, play/pause on a video; Enter play/pause; J/L −/+10 s; M sound; I info; + / − zoom ×1.25; 0 fit; 1 100%; Escape closes (or leaves full screen first); Home/End first/last. Mouse wheel zooms ×1.2 per notch around the pointer and never changes photo.
- Touch: swipe left/right at fitted zoom changes photo; swipe up opens the info sheet; swipe down closes the sheet, or the viewer when the sheet is closed; pinch zooms; drag pans when zoomed; double-tap fit ↔ 100%.
- Computer chrome fades after 2,000 ms without pointer movement (videos: together with the controls); returns on movement or a key.
- Info copy (from the old `core/info.py`): date sources "written in the photo (EXIF)", "recorded in the video", "from the file's name", "a stand-in date …", "guessed from when the file was last changed".
- Videos are never converted. A video that fails to play shows "This video can't play in this browser." and, on the computer itself, an "Open in another app" button.
- Licences: `apps/**` AGPL-3.0-or-later; code from the old homepix says "Adapted from homepix (GPL-3.0, same author)".
- Branch `phase3/viewer`; commit per task; PR and squash-merge after the owner's approval.

## Review Focus

1. **A crafted id or a path that escapes the library** (`../`, a symlinked file, an id from another library): never served.
2. **Gestures fighting each other:** pinch that starts as a swipe, a swipe at 1.01× zoom, a wheel on a trackpad (many small deltas), double-tap vs single tap on a video. Expected: zoom never jumps; a swipe changes photo only at fitted zoom.
3. **Moving across months:** next from the last item of a month, previous from the first, the very first and last item of the library, and a month list not yet fetched.
4. **A video the browser can't play** (mp4v, HEVC on Linux Chrome): a plain message, never a frozen black box.
5. **An item whose drive is unplugged or file vanished while open:** the thumbnail stays, the message shows; next/prev still work.

---

### Task 1: Item lookup, info, and `GET /api/item/{id}`

**Files:**
- Create: `apps/homepix/server/homepix_server/info.py` (from old `core/info.py`: `DATE_SOURCES`, `read_exif`, `human_size`)
- Modify: `db.py` (`Index.item(id) -> ItemRef | None`), `app.py` (route)
- Test: `tests/test_item.py`

**Interfaces:**
- `ItemRef(id, library_id, rel_path, kind, size, fingerprint, taken, taken_source, duration, width, height, movie_rel_path)`.
- `resolve(index, item) -> Path | None` in `info.py`: `drives.locate` + `rel_path`, resolved, must be inside the library root and not a symlink; `None` when unplugged or escaping.
- `GET /api/item/{id}` → `{"id","kind","taken","dateSource","size","dimensions":[w,h],"camera"?,"lens"?,"exposure"?,"gps"?:[lat,lon],"duration"?,"library","path","offline":bool}`; 404 unknown.

- [ ] **Step 1: Failing tests** (synthetic library indexed in `tmp_path`): a JPEG with EXIF date and a GPS tag → fields; a video → `duration`; unplugged library → `offline: true` with index values; unknown id → 404; a row whose `rel_path` is `../outside.jpg` → `resolve` is `None`; a symlinked file inside the library → `None`.
- [ ] **Step 2: Run** `uv run pytest apps/homepix/server/tests/test_item.py -q` → FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** all Python tests and ruff → PASS.
- [ ] **Step 5: Commit** `feat(homepix): item info`.

### Task 2: Serving the photo and the video

**Files:**
- Create: `apps/homepix/server/homepix_server/views.py`
- Modify: `app.py` (routes), `__main__.py` (views folder)
- Test: `tests/test_views.py`

**Interfaces:**
- `views.screen(path, fingerprint, folder) -> Path` (fit within 2,048 px, WebP q80, EXIF-rotated, HEIC/DNG via `load_photo`; a video's frame for videos; cached at `<folder>/screen/<fp[:2]>/<fp>.webp`).
- `views.full(path, fingerprint, folder) -> tuple[Path, str]` (the original and its media type when `.jpg/.jpeg/.png/.webp/.gif`; else a full-size JPEG q90 cached at `<folder>/full/<fp[:2]>/<fp>.jpg`).
- Routes: `GET /media/{id}/screen` and `/full` (immutable cache headers; key by fingerprint so an edited photo gets new ones), `GET /media/{id}/video` (`FileResponse`, ranges, `video/mp4` or `video/quicktime`), `POST /api/item/{id}/open` and `/show` (owner only; Linux `xdg-open`, Windows `os.startfile` / `explorer /select,`), `GET /media/{id}/download` (the original, `Content-Disposition: attachment`).

- [ ] **Step 1: Failing tests:** screen of a 3,000 px JPEG is 2,048 px on its long side and right way up; HEIC → screen and full are JPEG/WebP; a JPEG's full is the original bytes; a `Range: bytes=0-99` request on a video returns 206 with 100 bytes; library files' hashes unchanged after all requests; unplugged → 404 with the message; open/show as a tailnet visitor → 403; open/show call a stubbed launcher with the resolved path.
- [ ] **Step 2: Run** the tests → FAIL. **Step 3: Implement.** **Step 4:** all Python tests + ruff → PASS.
- [ ] **Step 5: Commit** `feat(homepix): serve photos and videos for the viewer`.

### Task 3: The viewer route, walking items, keys

**Files:**
- Create: `apps/homepix/web/src/viewer/Viewer.tsx`, `useItems.ts`, `viewer.css`; Modify: `App.tsx` (route `/photo/<id>`), `timeline/Timeline.tsx` (tiles open the viewer), `api.ts` (`getItem`, `openItem`, `showItem`)
- Test: `test/useItems.test.ts`, `test/viewer.test.tsx`

**Interfaces:**
- `useItems(timeline, id) -> { index, total?, prev(): id|null, next(): id|null, kindOf(id) }` built from the month lists in `useTimeline`; asks for the neighbouring month when at a month's edge.
- `<Viewer id onClose onGo(id) />`; `App` pushes `/photo/<id>` on open, `history.back()` on close (or `/` when opened directly).

- [ ] **Step 1: Failing tests:** next/prev across a month boundary (mocked month lists, the next month fetched on demand); first/last item have no prev/next; keys (→, ←, Page Up/Down, Space on a photo, Home, End, Escape) call `onGo`/`onClose`; opening a tile pushes `/photo/<id>`; loading `/photo/<id>` directly opens it; the neighbours' screen images are requested ahead (`Image` spy).
- [ ] **Step 2–4:** run → FAIL; implement; run page tests + typecheck → PASS.
- [ ] **Step 5: Commit** `feat(homepix): the viewer: open, close, previous and next`.

### Task 4: Zoom, pan and swipes

**Files:**
- Create: `apps/homepix/web/src/viewer/Stage.tsx`, `zoom.ts`; Modify: `package.json` (`@use-gesture/react` 10.3.1)
- Test: `test/zoom.test.ts`, `test/stage.test.tsx`

**Interfaces:**
- `zoom.ts` (pure): `fit(image, box) -> scale`; `zoomAround(state, factor, point, image, box) -> state` (clamped between fit and 8×, keeping the point under the pointer still); `clampPan(state, image, box)`; `wantsFull(state, screenSize) -> boolean`.
- `<Stage item src={screen|full} onSwipe(dir) onDoubleTap />`: thumbnail shown at once, then the screen image; full resolution when `wantsFull`.

- [ ] **Step 1: Failing tests:** `zoomAround` keeps the pointer's spot fixed; never below fit or above 8×; trackpad-sized deltas (±4) zoom smoothly; `clampPan` keeps the image covering the box when larger; `wantsFull` once displayed size exceeds the screen image; Stage: wheel zooms and never calls `onSwipe`; a horizontal drag at fit calls `onSwipe("next"/"prev")`, at 1.5× pans instead; swipe down at fit → `onSwipe("down")`; up → `onSwipe("up")`; double-tap toggles fit ↔ 1:1.
- [ ] **Step 2–4:** run → FAIL; implement; run → PASS.
- [ ] **Step 5: Commit** `feat(homepix): zoom, pan and swipes in the viewer`.

### Task 5: Chrome: the computer's bar and info panel, the phone's arrow and sheet, the menu

**Files:**
- Create: `apps/homepix/web/src/viewer/ViewerBar.tsx`, `InfoPanel.tsx`, `InfoSheet.tsx`, `useIdle.ts`; Modify: `Viewer.tsx`, `viewer.css`
- Test: `test/viewer-chrome.test.tsx`

**Interfaces:**
- `useIdle(ms=2000) -> boolean` (true after no pointer movement or key for `ms`).
- Computer: `ViewerBar` (Back, Info, ☰ pebbles on a rounded bar, top right), hidden when idle; `InfoPanel` on the right beneath it; the bar stays as it is. Menu: owner → "Open in another app", "Show in folder"; everyone → "Download".
- Phone (`pointer: coarse`): a white `ArrowLeft` icon button (no background), top left; `InfoSheet` from the bottom on swipe up.

- [ ] **Step 1: Failing tests:** the bar has exactly Back, Info, Menu; it hides after 2 s idle and returns on pointer move; Info and **I** open the panel and the bar is still there; the panel shows date and its source, camera, size, dimensions, GPS, path; on touch, only the Back arrow is present, no Info button, and `onSwipe("up")` opens the sheet; menu items by visitor kind; no `[title]`.
- [ ] **Step 2–4:** run → FAIL; implement; run → PASS.
- [ ] **Step 5: Commit** `feat(homepix): the viewer's bar, info panel and sheet`.

### Task 6: Videos

**Files:**
- Create: `apps/homepix/web/src/viewer/VideoPlayer.tsx`; Modify: `Viewer.tsx`
- Test: `test/video.test.tsx`

**Interfaces:**
- `<VideoPlayer src="/media/<id>/video" poster=screen />`: plays when shown; controls (play/pause pebble, time "0:21 / 0:56", seek `Slider`, sound pebble) on the design system; Space/Enter toggle, J/L ±10 s, M sound; controls and the computer bar share `useIdle`; on `error` → the message and, for the owner, "Open in another app" (calls `openItem`).

- [ ] **Step 1: Failing tests** (`HTMLMediaElement` play/pause stubbed): Space and Enter each toggle; J/L change `currentTime` by ∓10 within bounds; M toggles `muted`; an `error` event shows the message and the owner's button; a tailnet visitor sees no button; idle hides the controls and the bar together.
- [ ] **Step 2–4:** run → FAIL; implement; run → PASS.
- [ ] **Step 5: Commit** `feat(homepix): videos play in the viewer`.

### Task 7: End to end and speed

**Files:**
- Create: `apps/homepix/web/e2e/viewer.spec.ts`, and add to `e2e/speed.spec.ts`
- Modify: `apps/homepix/server/tests/synthetic.py` if a browser-playable video is needed (H.264 via OpenCV `avc1` if the wheel supports it; else a tiny WebM is not an option since `.webm` isn't indexed: then the e2e covers the "can't play" path and playback is covered by the unit tests — a ruling)

- [ ] **Step 1: Failing e2e** (small library): tap a tile → the viewer at `/photo/<id>`; → goes next, ← back, across a month; the wheel zooms (transform scale > 1) and doesn't change the address; Escape returns to the timeline at the same place; I opens the info panel with the date; on a Pixel 7 emulation only the Back arrow shows and a swipe up opens the sheet; an mp4v video shows "This video can't play in this browser."
- [ ] **Step 2: Speed** (250k fixture): tile → screen image visible ≤ 300 ms; → to the next (preloaded) ≤ 100 ms. Targets doubled on CI.
- [ ] **Step 3–4:** run → FAIL; wire and tune → PASS (a missed target: stop and report, never loosen it).
- [ ] **Step 5: Commit** `test(homepix): the viewer end to end and its speed`.

### Task 8: Docs, final review, the owner's check

- Update `CLAUDE.md`, `docs/ARCHITECTURE.md` (media routes, viewer), `docs/apps/homepix/REQUIREMENTS.md` (PIX-2.8, 2.9 built), `docs/ROADMAP.md`, `docs/TODO.md`, `docs/SESSION-LOG.md`; commit `docs: homepix viewer`.
- Final whole-branch review (fresh reviewer); fix Critical/Important with tests.
- **Owner's check:** HomePix from source; open photos and videos from the real library on the computer and the phone; zoom, swipe, info, keys. The owner reports; Claude never looks. Then PR and squash-merge.
