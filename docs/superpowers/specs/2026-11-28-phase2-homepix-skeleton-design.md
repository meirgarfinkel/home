# Phase 2: homepix's skeleton, proving the shared core and Tailscale

Date: 2026-11-28. Status: approved by the owner, built and merged (PR #4).

## Why

Every app stands on the same base: a local server opened in the browser, a tray icon, and Tailscale built in
so the owner's phone reaches it from anywhere, with nobody else able to. The owner's call: no throwaway test
app. Start homepix for real, with only that base, and test it before anything complex is built on top.

## Done when

1. homepix, run from source on Linux, puts an icon in the tray and opens in the default browser at
   `localhost`, showing "This computer".
2. **Use on your phone** signs it into the owner's Tailscale (the helper's sign-in link) and shows two QR
   codes: install Tailscale on the phone, then open homepix's address. Steps are visible text.
3. On the phone, away from home (mobile data, Wi-Fi off), `https://homepix.<tailnet>.ts.net` opens and shows
   who is signed in and from which device.
4. With Tailscale off on the phone it doesn't open, and another computer on the home Wi-Fi can't reach it.

## Decided with the owner

- No hello-world app; homepix's real server is the test bed.
- Tailscale built in with a Go helper, tailnet only ([ADR 0017](../../adr/0017-embedded-tailscale.md)).
- Linux and Windows are the systems; Windows, and the downloads for both, are tried once homepix's timeline
  works (phase 3). Mac waits for a Mac to test on.
- Speed is judged by feel; numbers are Claude's starting targets (ADR 0008). It's judged on the real timeline
  in phase 3, not on a test panel.

## Approaches

Considered: a separate hello-world app with its own installers first. Dropped by the owner as too much work
for a test; homepix needs the same base, so building it there proves the same thing and keeps it.

## The design (Claude's calls, open to correction)

**`packages/tailnet`** (Go, Apache-2.0; started from the old homeview helper, MIT notice kept).
- `tsnet` with the app's name and a state folder given by the server; `ListenTLS` on the tailnet only.
- Reverse proxy to the server on localhost. Strips incoming `Home-User-*` headers; adds `Home-User-Login`,
  `Home-User-Name`, `Home-Device` from `WhoIs`, and `Home-Helper-Secret` (random per run, from the server
  through the environment).
- Events to the server as JSON lines: `needs-login` (sign-in link), `ready` (address), `error`. Stops when
  the server's end of stdin closes. Go tests for the proxy and events.

**`packages/core`** (Python, Apache-2.0).
- **Places:** the app's data and settings folders per system (`platformdirs`).
- **Gatekeeper** (ASGI middleware), on every request:
  - `Host` must be `localhost`, `127.0.0.1` or the app's own tailnet name; anything else is refused.
  - With the helper's secret: from the tailnet, identity from the `Home-*` headers.
  - Otherwise it must come from 127.0.0.1 and counts as the computer's owner; `Home-*` headers are ignored.
  - State-changing requests must carry the app's own `Origin`.
- **Helper supervisor:** starts the helper, reads its events, restarts it if it crashes, stops it with the
  server.
- **Tray** (`pystray`): Open, Use on your phone, Start with this computer (a file in `~/.config/autostart`
  on Linux, a per-user Run entry on Windows), Quit.
- **One copy only:** starting homepix again opens the browser on the running copy.

**`apps/homepix`** (AGPL-3.0). `server/`: FastAPI, serving `/api/me` (name and device, or "This computer"),
`/api/phone` (the sign-in link or the address, for the QR codes), and the built web page. `web/`: React and
Vite on `packages/design`, two screens: who's signed in, and Use on your phone. A plain start-up for now
(the tray starts the server); no command-line options (CLAUDE.md).

**Tooling:** Python 3.13 with `uv`, `ruff`, `pytest`; Go from `mise`; the web page in the pnpm workspace. CI
runs the Python, Go and web tests.

## Non-goals

- No photos yet: the timeline, thumbnails and the synthetic library start phase 3.
- No downloads or installers, no Windows test, no Mac (phase 3 and later).
- No background jobs (phase 3, with the first real job).

## Anti-goals

- Anything reachable from the internet or the open home network.
- A setup that needs a terminal, admin rights or editing a file, once it ships.

## Left to the builder

Library versions, file layout inside each package, and test structure, following the repo's existing style.
