# homepix: Share at original quality or smaller, and a quicker-feeling Share

Status: asked for by the owner (2026-12-11): "in settings add a setting for share photos full quality or
'optimized quality' it compressed or a better word"; with "Getting the photo…" at once and the shared copy
cleaned up (the owner's yes to both). Merged (PR #38).

## Why

Share takes about 6 seconds before the phone's share menu opens: the original is downloaded to the phone first
(the share menu needs a file), and nothing says so. If the share is cancelled, the copy stayed in the app's
private folder until the next Share.

## What

- **Settings → Sharing from this phone** (shown only where Share is: the HomePix app, a phone's browser):
  "Share photos as" — **Original quality** (the default: the file as it is) or **Smaller, quicker to send**
  (2,048 pixels on the long side, JPEG, its date and place kept). Videos are always sent as they are. Kept on
  that phone (each phone chooses; the page's own storage), not for everyone.
- **Getting the photo…** shows the moment Share is tapped (the app: Android's short note; a browser: the page's).
- **Cleanup:** the app's shared copy is deleted when the app starts, as well as before the next Share (not when
  the share menu closes: the app shared to may still be reading it).

## How

- Server: `GET /media/{id}/download?size=2048` gives a photo as that JPEG (made once, kept by fingerprint beside
  the previews); a video, or no size, gives the original.
- Page: the choice in `localStorage`; the browser fetches with `?size=2048`; the app is asked through
  `HomePixApp.shareSized(id, smaller)` when the app has it, else `share(id)` (an older app: always the original).
- Phone core: `FetchSized(itemID, smaller)`; the share folder is emptied when the core starts.

## Approaches

1. **On each phone** (chosen): sharing happens on a phone; one person's choice shouldn't change another's.
2. A setting for everyone on the computer's Settings: simpler storage, wrong owner of the choice.
3. Sharing the viewer's 2,048 px WebP: no new image, but some apps refuse WebP and it has no date or place.
