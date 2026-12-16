# 0037. HomePlay: a music player that is only an Android app

## Status
Accepted (2026-12-14).

## Context
The owner's small YouTube Music playlist player joins the suite, with the suite's look and the songs already on the
phone beside the web playlists: "very clean minimal", "while still having the expected music player features". It needs
no computer, and for now no Tailscale. The other phone apps show their computer's page in a web view, so the design
system existed on Android only as a few colours.

## Decision
- **An Android app and nothing else** (`apps/homeplay/phone/android`, `app.homeplay`, Android 11 and later): no server,
  no phone core, no Tailscale. Signed with the suite's release key, released as `homeplay-android-<version>`.
- **Native screens** (Jetpack Compose) over Media3 in a foreground service: music must go on with the screen off, which
  a page can't promise. Covers, the queue, shuffle and repeat are the player's own, so the notification, the lock screen
  and earbuds always agree with the screens.
- **The design system on Android is shared, not copied** (`apps/phone-shell/android`): `PaperTheme` and the paper
  controls draw from `packages/design`'s own values. Gradle turns the token JSON into Kotlin, `Css.kt` reads the
  shadows and gradients out of it, and the textures and Inter come from `packages/design/android` (the textures written
  by `make-textures.ts` and held equal to it by a test, so the Android build needs no Node).
- **A web platform is one `WebSource`**: whether a link is its own, the playlist's songs, a song's audio, and (added
  2026-12-16, design `docs/superpowers/specs/2026-12-16-homeplay-radio-design.md`) searching for songs, a song's radio,
  and playlists that never end, read a page at a time (YouTube's Mixes). YouTube is the only one, read by NewPipeExtractor (GPL-3.0, which an AGPL-3.0 app may include). Another platform is another object.
- **Phone songs** come from Android's own list of its music, with the permission asked in words on the Songs page.
  HomePlay downloads nothing (the owner: "just songs that already exist on device").

## Consequences
- A playlist that never ends is topped up by the playback service from its last song, so it goes on with the screen off
  and nothing is kept between pages.
- NewPipeExtractor has to be updated when YouTube changes, or web playlists stop working; phone songs don't depend on
  it. YouTube sometimes refuses a song to anonymous listeners; it is retried, then skipped.
- Every Android app now carries the textures and Inter (about 1.3 MB).
- Tailscale later (songs from a computer) would be another source beside these and the phone core's `.aar`, as the other
  apps have it.
