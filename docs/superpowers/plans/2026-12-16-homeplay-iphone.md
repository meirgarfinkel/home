# HomePlay on Android and iPhone from one code base. Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task
> (native execution, the owner's standing choice). Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** One HomePlay, built for Android and iPhone: the screens, the paper controls, the rules and the YouTube
Music reader (InnerTubeX) shared in Kotlin Multiplatform; only the player and the system's hooks per phone.

**Architecture:** `apps/homeplay/phone/shared` (Kotlin Multiplatform: Android, `iosArm64`, `iosSimulatorArm64`, a
desktop JVM for tests) holds the rules, the YouTube Music reader, the saved list, the models and (phase 2) the
Compose Multiplatform screens; `apps/phone-shell/paper` (phase 2) holds the paper controls for both phones. The
Android app (`apps/homeplay/phone/android`) keeps its Media3 service, phone songs and updates; the iPhone app
(`apps/homeplay/phone/ios`, phase 3) is a Swift shell around the shared screens with an AVPlayer player.

**Tech Stack:** Kotlin 2.5, InnerTubeX v0.14.0 (JitPack), Ktor 3.6, Compose Multiplatform, Media3, AVFoundation,
XcodeGen, GitHub Actions `macos-15`.

**Spec:** `docs/superpowers/specs/2026-12-16-homeplay-iphone-design.md`; the rules:
`docs/superpowers/specs/2026-12-16-homeplay-radio-design.md`.

## Global Constraints

- The owner (2026-12-16): a copy of the Android app before any work (`~/dev/homeplay-old`, building on its own);
  "build and push whatever is the best most efficient plan to build both, you may commit and push whatever you need
  to". Merging still waits for the owner.
- No calls to YouTube from the owner's computer (auto mode refuses them): live checks run on the owner's Pixel and on
  GitHub's Macs.
- The Android app keeps every behaviour it has (PLAY-1 to PLAY-14) and its 92 tests' worth of checks.
- The screens name no platform; one copy of every rule, control and value.

## Review Focus

- InnerTubeX's audio needs its request headers and, for some songs, bounded range requests: both phones must send
  them, or songs stall after a few seconds.
- A song only offered as SABR (no plain link): it fails in words and is skipped.
- Audio links expire: a song resumed hours later is looked up again.
- The Android app's playlists saved before the change still open (the same links, the same file).
- Background playback for hours on both phones, with the radio topping up.

---

## Phase 1: Android on the shared reader (checked on the owner's Pixel)

### Task 1: The build moves to Kotlin 2.5; the shared module with the rules

- [ ] Kotlin 2.5.0 (InnerTubeX's), Android Gradle plugin as high as the other apps' shared module allows; the app's
  92 tests green.
- [ ] `apps/homeplay/phone/shared`: `rules` (`Song`, `newSongs`, `spread`, `nextSongs`, `wanderFrom`, `FailureRule`,
  `wantsMore`, `arranged`), moved with their tests (`commonTest`), package `app.homeplay`; the Android app uses
  them from there.

### Task 2: The YouTube Music reader (InnerTubeX) behind `WebSource`

- `Music` in `shared` (`commonMain`): `search(words)`, `playlist(link)` (first page, name), `more(link, after)`
  (playlist pages or a song's radio queue), `audio(song)` (`url`, `headers`, `expiresAt`, range rule),
  `playlistName(link)`; HomePlay's `Song` out, InnerTubeX's types never leave it.
- The Android app's `YouTube` source calls `Music`; the player sends the stream's headers; NewPipeExtractor goes.
- [ ] Tests: the link rules (as now); mapping a `SongItem` to a `Song`; offline-only. Live tests (`-Plive`) run only
  on the phone's check.
- [ ] HomePlay 0.4 on the owner's Pixel: search, a playlist, a radio past 25 songs, Save, the screen off.

## Phase 2: The screens and the paper controls shared

### Task 3: `apps/phone-shell/paper` in Compose Multiplatform

- Paper.kt, PaperControls.kt, Css.kt, PressShade.kt and the generated tokens move from `apps/phone-shell/android`
  (only HomePlay uses them) to a Compose Multiplatform module; textures and Inter as its resources. The other apps'
  shared module keeps the web view, set-up, network and updates.
- [ ] HomePlay's screen pictures unchanged (`./gradlew test -Pscreens`, looked at).

### Task 4: The screens in `shared`

- Screens.kt, PlayerScreens.kt, SwipeDown.kt, Cover.kt and the playlists model move to `commonMain`; the player is
  an interface (`Playback`: queue, now, progress, play, pause, seek, next, previous, shuffle, repeat, radio);
  Android implements it over its `MediaController`. The Songs page and Updates stay Android's.
- [ ] Every screen test passes in `shared` (desktop JVM Compose tests); the Android app green; screen pictures.

## Phase 3: The iPhone app

### Task 5: The iPhone player and app

- `iosMain`: `Playback` over AVQueuePlayer (stream headers through `AVURLAssetHTTPHeaderFieldsKey`, links looked up
  as songs come up), `MPNowPlayingInfoCenter` and `MPRemoteCommandCenter`, `AVAudioSession` `.playback`; the endless
  top-up with the shared rules; Updates says how to reinstall with Sideloadly.
- `apps/homeplay/phone/ios`: `project.yml` (from HomePix's), a Swift entry showing the shared screens
  (`MainViewController`), `UIBackgroundModes: [audio]`, the icon.
- `.github/workflows/phone-ios-homeplay.yml`: the framework, simulator tests (a searched song plays to
  `readyToPlay`), screenshots, the unsigned `HomePlay.ipa`.
- [ ] CI green; screenshots looked at; README (Sideloadly); release `homeplay-ios-0.1` when the owner asks.

### Task 6: Docs

- ADR 0039 (HomePlay in Kotlin Multiplatform, InnerTubeX); REQUIREMENTS (PLAY-15 iPhone), GLOSSARY, ROADMAP, TODO,
  CLAUDE.md (layout, commands).
