# 0019. The viewer loads a preview, then the smallest sharp size that covers the screen

- Status: accepted
- Date: 2026-11-29

## Context

The owner on the phone, over Tailscale on mobile data: opening a photo took seconds, and black screens while
swiping made it feel broken. "Speed is critical here: if it is slow people will not use it." The owner had
also rejected a blurry stand-in that then sharpens (a square-cropped, blurred thumbnail), and asked instead
for a low-quality image that "sharpens in place", looking exactly the same, just sharper.

## Decision

- **Sizes.** A photo's viewing images are WebP at 480 px (the preview), 1,440 px (enough for a phone's
  screen) and 2,048 px, plus the full file. `GET /media/<id>/screen/<fingerprint>?size=480|1440|2048`
  (2,048 by default). Each is made on first ask, once (other asks at the same moment wait for it), and kept
  by fingerprint.
- **Previews are made while indexing**, from the picture the indexer already decodes for the thumbnails (no
  second read); photos indexed before that get theirs in the background on the next pass.
- **The month list carries each item's shape**, so the viewer draws the photo's exact rectangle at once,
  without waiting for its info.
- **One rectangle, sharpening in place** (`Photo.tsx`): dark grey until anything has come, the preview, then
  the sharp image over it; each shown only once fully arrived. Nothing moves or fills in from the top.
- **The sharp size is the smallest that covers what's shown** (`zoom.ts` `sharpLevel`): 1,440 on a phone,
  2,048 on most computers, the full file on a 4K screen; zooming steps up through them.
- **The photo you're on comes first**: its images at high priority; the neighbours' previews at once (tiny),
  their sharp images only once its own has arrived; a touch on a tile starts loading its preview and sharp
  image before the finger lifts (cancelled if it turns into a scroll); nothing loaded that can't be cancelled
  when swiped past; nothing downloaded twice.
- **No flash on a fast connection**: the photo opened from the timeline shows its preview only if the sharp
  image hasn't come within 120 ms.

Rejected: the timeline's thumbnails as the stand-in (square crops: the picture would change shape); a grey
box only (says "loading" but shows nothing of the photo; kept as the fallback before the preview); making the
1,440 and 2,048 sizes while indexing too (about 100–200 KB per photo of disk for every photo, against making
them when first viewed).

## Consequences

- About 20 KB of disk per photo for previews; the first pass after this change reads every photo once more.
- Measured on an emulated phone at 1.5 Mbit/s and 150 ms latency, with camera-sized photos: the preview
  about 0.18 s after the tap, sharp about 0.1 s later; swiping every 0.4 s lands on sharp photos.
