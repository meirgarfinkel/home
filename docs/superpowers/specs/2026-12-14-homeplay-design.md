# HomePlay: design

Status: built and merged (PR #43, #45). Decision record: ADR 0037.

## Why

The owner's simple YouTube Music playlist player (`~/dev/ytm-android`) joins the suite as HomePlay: one very clean,
minimal music player for the songs already on the phone and for web playlists, YouTube Music first, other platforms
perhaps later. In the owner's words: "clean and very user friendly while still having the expected music player
features".

## Added after the first check (the owner, 2026-12-14)

"There needs to be a way to select which folder the app uses to play and display on-device audio, maybe create a top bar
with icon, songs/playlists, menu": a top bar with the app's icon, the two pages and ☰; in ☰, Music folders. It lists the
folders that have music (from Android's own list, so no further permission is asked), each with its number of songs. All
music is the start; choosing a folder includes the folders inside it, and several can be chosen.

## Goals

- Everything the old player does: save, open and remove playlist links; songs read fresh on every open; the current
  song marked; play from any song; shuffle that plays every song once; seek; previous, play/pause, next from the
  app, the notification, the lock screen and earbuds; music with the screen off; a failed song retried, then
  skipped, and a stop after 5 in a row.
- The songs already on the phone: listed, searched, sorted by title, artist or album.
- A full player: cover, seek bar, previous/next, shuffle, repeat (off, all, one), what's up next.
- The suite's look (paper, terracotta, Inter, pressing controls), day and night as the phone is.
- Shared parts reused, never copied; what the look needs on Android is added to the shared part.

## Non-goals

Tailscale or a computer; downloading from YouTube (the owner: "just songs that already exist on device"); accounts,
private playlists; lyrics, equalizer, making playlists; an iPhone app; bringing the old app's
saved links over (paste them again). (Searching YouTube for songs was added later: song search, radio and saved
Mixes, `docs/superpowers/specs/2026-12-16-homeplay-radio-design.md`.)

## Failure even if it "works"

It stops between songs with the screen off; it gets crowded; a second copy of the design's values that can drift.

## Approaches

1. **A native app with native paper controls in the shared phone part.** Chosen: music must go on with the screen
   off and there is no computer to serve a page.
2. The suite's web components in a web view over a native player. Reuses the React components, but needs a bridge
   for every player event, loads slowly, and leaves two interfaces to one player. Not chosen.
3. Material widgets in the suite's colours. Least work, but not the family look. Not chosen.

## What the owner sees

    +--------------------------------+      +--------------------------------+
    |   [ Playlists |  Songs  ]      |      | (v)       Morning mix          |
    |  [Search...........] (x>) (^v) |      |        +----------------+      |
    |  [c] First song                |      |        |     cover      |      |
    |      Ann Lee                   |      |        +----------------+      |
    |  [c] Second song               |      |  First song                    |
    |      Sam Porter                |      |  Ann Lee                       |
    |                                |      |  0:50 ------o----------- 3:20  |
    |--------------------------------|      |  (x>)  (|<)  (||)  (>|)  (rep) |
    | [c] First song      (||) (>|)  |      |  Up next                       |
    +--------------------------------+      |  Second song ...               |
                                            +--------------------------------+

- **Playlists**: paste a link, Add; tap to open and play; the cross asks, then removes.
- **An open playlist**: back, its name, Shuffle, its songs.
- **Songs**: asks once to see the phone's music, in plain words. Tapping a song plays the list as it is shown
  (searched and sorted) from there.
- **Player bar**, once something has been played: cover, title, artist, play/pause, next, a thin progress line.
  Tapping it opens the **full player**; back or the down arrow closes it.
- Problems are said in words where they happen (no music found, no permission, YouTube not answering).

## Rules

- A web platform is one `WebSource` (is this link yours, read the playlist, get a song's audio). Screens, the saved
  list and the player name no platform.
- The design's colours, sizes, shadows and textures come from `packages/design` at build time.
- Android 11 and later, as the other phone apps. `app.homeplay`, 0.1, signed with the suite's release key.
- NewPipeExtractor is GPL-3.0, which AGPL-3.0 apps may include. It must be updated when YouTube changes.
