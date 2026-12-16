# HomePlay for iPhone: design

Status: built, merged (PR #54) and released (homeplay-android-0.4, homeplay-ios-0.1); the owner approved it (2026-12-16:
"Yes"; the reader: "go with innertubex"; "Merge and publish"). On the owner's iPhone through SideStore, with fixes and
a SideStore source (PR #55).

## Why

The owner: "build an iphone version as well, use from homepix iphone app whatever you can". HomePlay on an iPhone,
with what the Android app has for the web: saved playlists, song search, a song's radio and saved Mixes.

## Goals

- A native iPhone app (SwiftUI) with the Android app's screens: the top bar, Playlists with search, an open playlist,
  the player bar, the full player with Radio and Save. The suite's look, day and night as the phone is.
- The design's paper controls made once as the iPhone's shared controls, their colours and sizes from
  `packages/design`'s token file (as `apps/phone-shell/android` does for Android), never copied by hand.
- Music goes on with the screen off; lock screen, Control Center and earbuds: previous, play/pause, next.
- The same rules as Android: songs read fresh; a failed song retried once, then skipped, a stop after 5 in a row;
  shuffle that plays every song once; repeat off, all, one; a radio keeps any 6 songs in a row to at most 3 by one
  artist, drifts to other artists' Mixes, never from a song skipped; a Mix topped up near its end.
- Installed as HomePix's iPhone app is: GitHub builds an unsigned `HomePlay.ipa` on every change; Sideloadly installs
  it with a free Apple ID, again every 7 days; releases `homeplay-ios-<version>`. ☰ → Updates shows the version and
  says how to reinstall (a sideloaded app can't update itself).

## Non-goals

The Songs page (the phone's own music; on an iPhone only songs synced from a computer or bought could be played by
another app); the App Store (YouTube's terms); Tailscale; an iPad layout.

## Failure even if it "works"

It stops with the screen off; it looks like a different app from the Android one; a second hand-kept copy of the
design's values; the reader breaks silently (a song that won't play must say so, as on Android).

## Approaches

The owner: a library rather than our own YouTube code ("using a library makes the most sense"), and YouTube Music,
not plain YouTube ("Is there a way to just use ytmusic?"), so a radio can't drift into talk or random videos.

1. **InnerTubeX** (Kotlin Multiplatform, GPL-3.0, MetrolistGroup; the YouTube Music library behind several Android
   YouTube Music apps), published on JitPack for the JVM and for iPhones (`iosArm64`, `iosSimulatorArm64`).
   YouTube Music's own song search (`searchPage(query, SearchFilter.SONGS)`), playlists by pages
   (`playlistPage`, `moreItems`), a song's radio (`watchQueue(videoId)`, `moreQueue`) and audio
   (`InnerTubeExtractor.extract(videoId, ContentHints(wantVideo = false))`). **Chosen by the owner** ("go with
   innertubex").
2. Lily's YTMKit (Swift, GPL-3.0): the YouTube Music code inside a month-old iPhone app, copied in and kept by hand.
3. b5i/YouTubeKit (Swift, MIT): plain YouTube, so search and radio could bring non-music videos.

## How it is built

One code base for both phones, in Kotlin Multiplatform (the owner: "Should the Android app be converted so that
android and iOS can be built using multiplatform?", then "build and push whatever is the best most efficient plan
to build both"):

- **`apps/homeplay/phone/shared`**: everything HomePlay is apart from its player and the Android-only pages: the
  rules (new songs, spread, wander, the failure rule, the iPhone's queue), YouTube Music over InnerTubeX, the
  playlists model and every screen (Compose Multiplatform), over a `Playback` interface.
- **`apps/phone-shell/paper`**: the paper and its controls in Compose Multiplatform, drawn from the same tokens,
  textures and font as before; the screen pictures are unchanged.
- **Android** (`apps/homeplay/phone/android`): its media session's controller as `Playback`, the Songs page, the
  music folders and Updates.
- **iPhone** (`apps/homeplay/phone/ios`): `Playback` over one AVPlayer and the shared queue (`IosPlayback`), the
  lock screen's controls, background audio; a SwiftUI shell that shows the shared screens; `project.yml`, README.
  GitHub builds it (`phone-ios-homeplay.yml`: the framework, the app opened on a simulator with its screen kept, the
  unsigned `HomePlay.ipa`). The iPhone has no Songs page (its own music isn't open to other apps).
- Calls to YouTube are only made on the phones and GitHub's machines (auto mode refuses them from the owner's
  computer).

## Reused from HomePix's iPhone app

`project.yml` (XcodeGen) and its settings, the GitHub build (`phone-ios.yml`: simulator tests, the unsigned .ipa),
the Sideloadly install and README, the app icon's set-up.

## Left to the builder

The words of messages; the Swift around the shared screens.
