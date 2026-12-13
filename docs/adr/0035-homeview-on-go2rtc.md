# 0035. HomeView is a Python app with go2rtc doing the camera work

## Status
Accepted (2026-12-13), with the design `docs/superpowers/specs/2026-12-13-homeview-design.md`; built on the
branch `homeview-viewer`.

## Context
ADR 0003 and 0014 left HomeView's backend open: Python if it could be done cleanly, decided by testing go2rtc
against the owner's Kasa KC410S, whose stream uses Kasa's private protocol rather than RTSP.

## Decision
HomeView's server is Python, like the other apps. go2rtc (MIT, one pinned release, sha256-checked) runs as its
child process on 127.0.0.1 and does the camera connection and streaming; HomeView passes on only a camera's
live stream to the page, behind the request gatekeeper. Pan and tilt and the camera setup wizard are HomeView's
own, ported from the old app.

The test (2026-12-13, go2rtc 1.10.0, KC410S firmware 2.3.27): login accepted through `kasa://`; H.264 video and
G.711 μ-law sound, turned into FLAC by go2rtc for the browser; one camera connection shared by two viewers; about
1% CPU and 28 MB; picture, sound, delay and reconnecting after unplugging the camera checked by the owner on their
phone.

## Consequences
- No Node runtime and no hand-written muxer; most of the old TypeScript camera code (the Kasa stream client, the
  fMP4 muxer, the live hub) isn't carried over.
- go2rtc's config holds camera logins: written by the app, readable by the person only, never served.
- A camera go2rtc can't read isn't supported until go2rtc can read it.
- The download carries one more pinned binary per platform.
