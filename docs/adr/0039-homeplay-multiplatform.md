# 0039. HomePlay is one Kotlin Multiplatform code base for Android and iPhone, reading YouTube Music with InnerTubeX

## Status
Accepted (2026-12-16).

## Context
The owner asked for HomePlay on iPhone (2026-12-16), with what HomePix's iPhone app has reused. A native SwiftUI app
was designed first. The owner then asked for a library rather than custom YouTube code, and for YouTube Music only
(not plain YouTube videos): "Ok go with innertubex". After that they asked whether Android should be converted so
both phones are built from one code base, and said to "build and push whatever is the best most efficient plan to
build both". The Android app was copied, as it was, to `~/dev/homeplay-old` (outside the repo) first.

## Decision
- **One code base** (`apps/homeplay/phone/shared`): the rules, YouTube Music, the playlists model, the iPhone's
  queue and every screen, in Kotlin Multiplatform and Compose Multiplatform. Each phone gives it its player
  (`Playback`): Android its Media3 session, the iPhone one AVPlayer over the shared queue. Android alone has the
  Songs page, the music folders and Updates (an iPhone's own music isn't open to other apps).
- **The paper** moves to Compose Multiplatform (`apps/phone-shell/paper`). HomePix, HomeDocs and HomeView only use
  the Android shell's web view, set-up, network, colours and updates, which stay where they were.
- **YouTube Music through InnerTubeX** (MetrolistGroup, GPL-3.0, JitPack), in place of NewPipeExtractor: search,
  playlists, a song's radio, and each song's audio with the headers YouTube wants (Opus on Android, AAC on the
  iPhone, whose player can't play Opus). HomePlay sends YouTube a plain language tag: a phone's unit settings in
  its tag (`en-US-u-ms-metric…`) made every request fail.
- **Builds**: Kotlin 2.5, Compose Multiplatform 1.13, and for HomePlay AGP 9.5 and Gradle 9.9, with Android 37.2 to
  compile against (as InnerTubeX and Compose 1.13 require). The Android shell keeps the Kotlin plugin and the old
  DSL (`android.builtInKotlin=false`, `android.newDsl=false`) because the other apps are still on AGP 8. The iPhone
  app is built on GitHub's Macs (`phone-ios-homeplay.yml`) into an unsigned `HomePlay.ipa`, which Sideloadly
  installs, as HomePix's is.

## Consequences
- A screen or a rule changes once, for both phones; the screen pictures guard the look on Android.
- GPL-3.0 code (InnerTubeX) is in an AGPL-3.0 app, which the GPL allows.
- YouTube can change what InnerTubeX reads; a new InnerTubeX version is then a dependency bump for both phones.
- The other phone apps can move to AGP 9 on their own time; until then the shell builds under both.
