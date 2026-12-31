# Roadmap

Phases in build order. **Current phase: 3.**

## Phase 0: decide before code (done 2026-11-27)

Read the three old repos, set up this repo and its docs, and settled the open questions as ADRs 0001–0016.

## Phase 1: the design system and a style page (done 2026-11-27)

Tokens (JSON source, generated CSS variables), textures, the light direction, the motion spec, the base
components in every state, a style page showing them, and screenshot tests.

Done when the style page shows every base component in rest, hover, pressed, disabled and focus, in light and
dark, and the screenshot tests pass.

## Phase 2: homepix's skeleton, proving the shared core and Tailscale (done 2026-11-28)

No throwaway test app: homepix's real server is started with only the base every app needs, and that base is
tested before anything complex is built on it. `packages/core` (the app's folders, the request check, running
the Tailscale helper, the tray, one copy only), `packages/tailnet` (the Go helper, ADR 0017), and homepix's
server and web page showing only who is signed in.

Done when homepix, run from source on Linux, opens at `localhost` and from the owner's phone away from home
over the tailnet, shows who is signed in and from which device, and can't be reached with Tailscale off on the
phone or from another computer on the home network.

## Phase 3: homepix on the new stack ← current

homepix's screens, built on the skeleton against `docs/apps/homepix/REQUIREMENTS.md`, starting with the
timeline on a synthetic library (its speed judged by feel, ADR 0008). Once the timeline works: downloads for
Linux (AppImage) and Windows (installer), tried by hand on both, so packaging problems show before much is
built on top.

- First slice, the timeline (done 2026-11-29): add a library with the system folder window, background
  indexing, the timeline with − / +, the old homepix's scrubber on computers and a small handle on phones,
  status and actions in the ☰ menu; speed tests on 250,000 photos. The owner's check on the real library:
  "It's quick".
- Second slice, the viewer (done, 2026-11-29): photos fitted and zoomable, videos as they are,
  previous/next across months, a slide with the neighbour beside it on the phone, info on demand, the owner's
  "photo first" design on computer and phone.
- Third, import automations (the owner's choice; design `docs/superpowers/specs/2026-11-29-phase3-imports-design.md`):
  part 1 on the computer in four slices (safe file changes; folder settings; imports; receiving from the phone),
  then part 2, one HomePix app on the phone (built-in Tailscale, HomePix inside, background sending). Slice 1,
  safe file changes, is merged (journal, Undo/Redo, Trash, one change at a time; Delete in the viewer). Slice 2,
  folder settings (☰ → Settings: add, remove, leave out and bring back folders), is merged (PR #14). Slice 3,
  imports (Settings → Imports: from a folder another app fills, checked by themselves, one undoable change per
  batch, Review for ask-first; the old homepix's rules carried over paused), is merged (PR #15). Slice 4, receiving from
  the phone (pairing as an API, the phone's two routes, a test client; ADR 0021), is merged (PR #16), with
  the import form choosing its folders for the owner. Part 2, the phone app (spec
  `docs/superpowers/specs/2026-12-03-homepix-phone-app-design.md`, ADR 0022), is built on stacked branches:
  pairing and Share on the computer, the Go core, the Android app and the iPhone app's code, merged (PR #19)
  after the owner's checks on Android. The signed APK is released (homepix-android-0.3); the iPhone app
  is built on GitHub's Macs and installed with Sideloadly (PR #22, `homepix-ios-0.1`), checked by the owner;
  from `homepix-ios-0.2` also through SideStore, with its own source (PR #58); Share for a selection of several
  photos, at Settings' size, in `homepix-ios-0.3` (PR #67).
- Search (PIX-2.4, PIX-7.1; spec `docs/superpowers/specs/2026-12-04-homepix-search-design.md`, ADR 0023): people,
  the taken date and description in one box, with the old homepix's people, faces and readings brought in;
  merged (PR #23) after the owner's check on the phone ("Works great").
- People (PIX-2.3, 7.3–7.5; spec `docs/superpowers/specs/2026-12-04-homepix-people-design.md`): the old homepix's,
  ported in three slices: faces in new photos (merged, PR #24); the People pages (merged, PR #25); faces in the viewer (merged, PR #26).
- Duplicates (PIX-8; spec `docs/superpowers/specs/2026-12-07-homepix-duplicates-design.md`, ADR 0025): the old
  homepix's rules, the best copy kept and given the details only its extras have, and "Move all" to the Trash in
  one undoable change; merged (PR #27) after the owner's check on the phone.
- Declutter (PIX-7.2; spec `docs/superpowers/specs/2026-12-07-homepix-declutter-design.md`): the old homepix's
  junk finder over the search readings, photos selected as files are, kept or moved to the Trash (both undoable);
  merged (PR #28) after the owner tried it ("perfect").
- Downloads (the installers spec `docs/superpowers/specs/2026-12-09-homepix-installers-design.md`, ADR 0027, 0030):
  for HomePix and HomeDocs from one packaging (`apps/packaging/`), Linux AppImage and .deb (glibc 2.34) and a
  Windows installer (Inno Setup, per person), released from a tag `<app>-<version>`, with the update check offered
  in the tray: merged (PR #34). An Apple-chip Mac disk image for each app (ADR 0031): merged (PR #35). Still to
  try by hand: Windows 10 and 11, a real Mac, and a real update between two releases.
- A computer with no screen and Linux ARM (ADR 0040): HomePix on a Raspberry Pi over SSH, set up through an SSH
  tunnel, folders typed, Auto start as a systemd service, an ARM AppImage and .deb: merged (PR #65), released
  (`homepix-0.3.0`). Still to try: a real Pi (a friend's).
- The setup (design `docs/superpowers/specs/2026-12-21-first-run-setup-design.md`): a fresh install of HomePix,
  HomeDocs or HomeView opens into Auto start, Tailscale, then the app's own step: merged (PR #66), released
  (`homepix-0.4.0`, `homedocs-0.3.0`, `homeview-0.3.0`).
- Updates on each app's Settings page (ADR 0032): merged (PR #36). The portable copy (PIX-1.5, ADR 0033): each
  library folder keeps `.homepix/portable.db`, so another computer or a reinstall picks up what HomePix knows:
  merged (PR #37).
- Rotate (PIX-6.1, a quarter turn clockwise, from the viewer only), Organize library (PIX-3.2), Share at original or
  smaller size, and multi-select (PIX-4.1: Ctrl/Shift-click, a box, a long press; the selection bar with Share,
  Download, Delete; phone app 0.5): merged (PR #38) after the owner's check.
  Browsing by folder (PIX-2.2) is low priority (the owner, 2026-11-29).

## Phase 4: homedocs

homedocs' core behind an API, its web UI, and its eval still at least as good as 0.13's. Started 2026-12-08,
ahead of homepix's downloads (the owner's choice). Design `docs/superpowers/specs/2026-12-08-homedocs-design.md`:
the answer is the documents' own words (the exact phrase and its sentences), aimed at under 2 s, with a written
answer after it; matching by meaning (keyword, dense and learned-sparse search, re-ranked), every model chosen by
the eval. Four slices: the engine and its proof; the app's pages; the written answer and follow-ups; the
downloads. Slice 1 is merged (PR #30; ADR 0026, `docs/apps/homedocs/BAKEOFF.md`): quotes at three levels of sureness,
meaning and keyword search re-ranked (the expanded-word search measured and left off), on 0.13's held-back
questions as many right with fewer wrong, 1.3 s at the slowest. Slice 2 is merged (PR #33; ADR 0028, 0029): the app as
homepix (tray, Tailscale, auto start), Ask, Add documents, Settings with the library, the first run
with the model download, indexing every 5 minutes, and a HomeDocs Android app sharing HomePix's phone core. A
quote's file name opens its document (PR #39). Slice 3 is merged (PR #42; ADR 0034): a written answer under the quotes
("In short", from them only, each sentence checked), questions with several parts, "tell me about" and follow-ups,
with Qwen3.5 2B (5-bit) in llama.cpp's own server, chosen from 11 models by the eval. Questions needing several
documents (PR #44): the eval's multi-doc questions, and a question about several things (a total, a count, the
oldest) has the written answer read the search's best 5 besides the quotes (BAKEOFF "Across files"); a blind set of 12 held-back questions on new kinds of
files confirms it, and counting instructions to the chat model were tried and dropped (PR #48; BAKEOFF "A blind set").

## Phase 5: homeview

Python with go2rtc as its camera reader (ADR 0035, tested on the owner's Kasa camera). The viewer (picture, sound,
Full, joystick and arrow keys, a dropped camera in words), setup (Kasa with or without an account, other brands by
ONVIF or address), Settings, Use on your phone, its own Android app (ADR 0036), and its downloads:
merged (PR #40) and checked by the owner on their camera. Later: several cameras, recording or
motion (look at Frigate first), the iPhone app.

## HomePlay (beside the phases)

The owner's YouTube Music playlist player, brought in as the suite's fourth app (2026-12-14; ADR 0037, design
`docs/superpowers/specs/2026-12-14-homeplay-design.md`): an Android app only. Merged (PR #43, #45), checked on the owner's phone and
released (`homeplay-android-0.1`): web playlists, the phone's own songs from the folders chosen, the full player, and the
design system as native Android controls. Song search, a song's radio and saved Mixes (2026-12-16, design
`docs/superpowers/specs/2026-12-16-homeplay-radio-design.md`): merged (PR #53), checked on the owner's phone, released (`homeplay-android-0.3`). HomePlay on iPhone
(2026-12-16, ADR 0039, design `docs/superpowers/specs/2026-12-16-homeplay-iphone-design.md`): one Kotlin
Multiplatform code base for both phones, YouTube Music through InnerTubeX, with Liked songs: merged (PR #54),
released (`homeplay-android-0.4`, `homeplay-ios-0.1`, `homeplay-ios-0.2`, `homeplay-ios-0.3`; renaming and moving a saved playlist in `homeplay-android-0.5`, `homeplay-ios-0.4`, PR #62; plain audio only, never YouTube's own streaming, in `homeplay-android-0.6`, PR #69), Android checked on the owner's phone; on the owner's iPhone
through SideStore, song lengths fixed, the reason songs stop shown and a SideStore source for updates (PR #55); songs
play; the lock screen's controls and the screen off are next. Later, if wanted: other platforms, music from a computer over Tailscale.
