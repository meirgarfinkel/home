# HomePlay for iPhone: design

Status: approved by the owner (2026-12-16: "Yes"; the reader: "go with innertubex").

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

- **`apps/homeplay/phone/music`**: a small Kotlin Multiplatform module (desktop JVM, `iosArm64`,
  `iosSimulatorArm64`) over InnerTubeX: HomePlay's own `Song`, search, a playlist's pages, a song's radio pages, a
  song's audio link. It is built into `HomePlayMusic.xcframework` on GitHub's Macs, as HomePix's Go core is.
- **`apps/homeplay/phone/rules`**: the pure rules both phones share (new songs, spread, wander, the failure rule),
  moved out of the Android app, which then uses them from there: one copy of the radio's rules.
- **`apps/phone-shell/ios`**: the paper controls in SwiftUI, with the design's colours and sizes generated from
  `packages/design`'s token JSON at build time.
- **`apps/homeplay/phone/ios`**: the app (SwiftUI over AVPlayer, background audio, the lock screen's controls), its
  `project.yml`, README; GitHub builds and tests it (`phone-ios-homeplay.yml`: the framework, simulator tests, the
  unsigned `HomePlay.ipa`).
- The first step proves on GitHub's Mac that a song found by search plays in the iPhone's player before any screen
  is built. Calls to YouTube are only made there and on the phone (auto mode refuses them from the owner's computer).

## Reused from HomePix's iPhone app

`project.yml` (XcodeGen) and its settings, the GitHub build (`phone-ios.yml`: simulator tests, the unsigned .ipa),
the Sideloadly install and README, the app icon's set-up.

## Left to the builder

The reader's library or own code (after the check above); the Swift structure; the words of messages.
