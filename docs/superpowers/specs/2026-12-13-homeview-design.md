# HomeView: the camera viewer

Status: approved by the owner (2026-12-13), with a phone app like HomePix's and HomeDocs' added; built in one go
(the owner: "Build the entire homeview … in one go, server and app"); merged (PR #40).

Phase 5 (ROADMAP). Builds on ADR 0003 and 0014 (what carries over from the old homeview, and how the backend is
chosen) and records the go2rtc test that chose it (ADR 0035).

## Why

The owner uses a Kasa KC410S as a baby monitor: they open the viewer and watch and listen while it's open. The
app is for any home camera, not just theirs: "built with all cameras in mind", with several cameras on one screen
later ("multi screen capable, don't build that yet").

## What the person sees

```
┌──────────────────────────────────────────┐
│                                          │
│              live picture                │
│                                          │
│                                    ( ◉ ) │  ← joystick, only if the camera moves
│ 🔇 Sound off — tap for sound    ⛶ Full   │
└──────────────────────────────────────────┘
```

- **The viewer:** the live picture with its sound, like a video. It opens muted, with a plain "tap for sound"
  button (browsers play no sound before a tap); one tap turns sound on, another mutes. Fullscreen.
- **The joystick** (the owner): small, in a corner of the picture, only for a camera that can pan and tilt. Held,
  the camera moves that way; let go, it stops. The arrow keys do the same on a computer.
- **Opened** at `localhost` on the computer and from the person's devices over Tailscale, like HomePix and
  HomeDocs (ADR 0011, 0017): no password, no public link.
- **A dropped camera** (unplugged, Wi-Fi gone): the picture says so in words ("The camera isn't answering. Trying
  again…") and comes back by itself.
- **Setup** (the first run, and "Set up a camera" in Settings), carried over from the old app:
  - Kasa, already working in the Kasa app: the Kasa email and password; the camera is found on the home network.
  - Kasa, new or reset, with a TP-Link account.
  - Kasa, new or reset, **without an account** (the owner: "the optional sign up without kasa"): the camera never
    links to an account or talks to TP-Link and keeps its built-in login; the page says plainly what that costs
    (anyone on the Wi-Fi who knows that login can watch it directly).
  - Another brand (Reolink, Tapo, Amcrest, …): cameras found on the network (ONVIF) or a typed address, and the
    camera's login.
- **Settings:** the camera in use and "Change camera", start with this computer, updates (ADR 0032), day and night.
- At night the page stays dim (DESIGN-SYSTEM.md: "Night has to stay dim for homeview").
- **The phone app** (the owner: "Why not build an app just like homepix and homedocs?"; ADR 0036): HomeView's own
  Android app, like HomeDocs': sign in with Tailscale, scan the code on the computer (HomeView → ☰ → Use on your
  phone), then the HomeView page in a web view. Its own Tailscale is built in, so the phone needs nothing else. In
  the app, sound starts without the tap (the web view allows it), the screen stays on while the viewer is open,
  and Full hides the phone's bars.

## Goals, non-goals, anti-goals

- **Goals:** the viewer above, smooth on a phone over Tailscale; any camera go2rtc can read; the joystick where
  the camera moves; the setup wizard's three Kasa paths and other brands; downloads and updates like the other
  apps; the Android app.
- **Non-goals (now):** several cameras on one screen (but cameras are kept as a list, and the stream and joystick
  are per camera, so it can be added without a rebuild); the sound meter and loud-sound alert (the owner: removed);
  snapshot, picture-in-picture, the quality picker (the owner: "just need a viewer"); recording, motion detection;
  listening with the phone app closed or the screen off (the owner listens only while the viewer is open); the
  iPhone app (later, as HomeDocs').
- **Anti-goals:** a camera's login ever reaching a browser or a log; go2rtc reachable from anything but the app;
  anything on the public internet; hover tooltips.

## Approaches

1. **go2rtc does the camera and streaming; HomeView is a thin Python app (chosen, the owner 2026-12-13).**
2. Port the old app's Kasa client, fMP4 muxer and live hub to Python: full control, most work, re-does what go2rtc
   does.
3. Keep the old TypeScript camera code as a service in the app: least new code, but a Node runtime in every
   download, and HomeView unlike the other two.

**The go2rtc test (2026-12-13, go2rtc 1.10.0, the owner's KC410S on firmware 2.3.27):** the camera's login is
accepted through go2rtc's `kasa://` source; H.264 video and G.711 μ-law sound, which go2rtc turns into FLAC itself
for the browser (no ffmpeg); two viewers share one camera connection; about 1% CPU and 28 MB; watched on the
owner's phone over the home Wi-Fi: picture, sound, delay and reconnecting after unplugging the camera all fine
(the owner: "All working").

## How it works

- **go2rtc as a child process** of the HomeView server, like HomeDocs' llama-server (ADR 0034): pinned release,
  sha256-checked, in the bundle's `go2rtc/` folder (`~/.cache/homeview-dev/go2rtc/` from source). Its API, RTSP and
  WebRTC listen on 127.0.0.1 only (free ports); its config is written by the app into the data folder, readable by
  the person only, and holds the camera logins. Stopped with the app (and with its death on Linux).
- **The stream reaches the browser through HomeView only:** the server passes on go2rtc's MSE WebSocket for a
  camera by its id, behind the request gatekeeper (ADR 0011), never go2rtc's API or config. The page plays it with
  Media Source Extensions (ManagedMediaSource on iPhone, iOS 17.1+); WebRTC isn't used (it would need ports on the
  network).
- **Pan and tilt** are HomeView's own, not go2rtc's: Kasa's (ported from the old app's `kasa/` client) and ONVIF's
  continuous move and stop (ported from its `onvif/`). The joystick sends move and stop; a camera that only knows
  steps gets repeated steps while it's held. The server stops the camera if the page goes quiet (a dropped phone
  mustn't leave it turning).
- **Setup** ports the old wizard's logic (`setup/`, `kasa/setup.ts`): Kasa discovery (the camera's public reply on
  UDP 9999), the reset flow and joining the camera's own Wi-Fi (Linux by itself, Mac and Windows by hand), ONVIF
  discovery for other brands. The camera's address is followed if it changes (found again by its MAC, checked
  against its certificate as the old app did).
- **The app shell** is the other apps': `home_core.launch.run_app` on port 47270, tray, one copy, start with this
  computer, the Tailscale helper, the shared design system, the shared packaging (apps.json) and updates.
- **Cameras** are a list in HomeView's settings (id, name, kind, address, the login stored only in go2rtc's config
  file and HomeView's own settings, both readable by the person only); the viewer shows the first.

## Testing

- Without a real camera: a fake go2rtc for the server's tests (as HomeDocs fakes llama-server), and the old app's
  fake Kasa camera ported for discovery, setup and pan and tilt.
- One real check on the owner's camera before merge: picture, sound, joystick, a dropped camera, a phone over
  Tailscale.

## Left to the builder

The player's code (go2rtc's MIT-licensed `video-rtc.js`, vendored and pinned, or the page's own small MSE player);
the joystick's look within the design system; which old tests come along. Built as one piece (the owner), not in
slices; the plan is `docs/superpowers/plans/2026-12-13-homeview.md`.
