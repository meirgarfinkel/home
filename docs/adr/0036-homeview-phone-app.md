# 0036. The HomeView phone app: its own Android app, as HomeDocs'

## Status
Accepted (2026-12-13).

## Context
The design first left HomeView on the phone to the browser over Tailscale. The owner asked: "Why not build an app
just like homepix and homedocs?" A phone's browser needs the Tailscale app installed and signed in, refuses sound
until a tap, can't keep the screen on, and doesn't let the page fill the screen on every phone.

## Decision
- **A separate HomeView Android app** (`apps/homeview/phone/android`, `app.homeview`, 0.1), built as HomeDocs' is
  (ADR 0029): the shared phone core with its own Tailscale (`homeview-<phone>`), `NewView` and `Connect` with the
  code `homeview://connect?host=<tailnet name>`, the shared Android parts (`apps/phone-shell/android`), and the
  HomeView page in a web view. Signed with the same release key; released as `homeview-android-<version>`.
- **The live picture through the core:** the page's WebSocket passes through the core's page proxy like any
  request (a test in `page_test.go` holds it, over HTTP/1 even to a computer that speaks HTTP/2).
- **What the app adds to the page:** the sound plays without a tap (the web view allows it); the screen stays on
  while the app is open; `window.HomeViewApp.fullscreen(on)` hides the phone's bars for Full.
- **Not now:** listening with the app closed or the screen off (a foreground service), and the iPhone app.

## Consequences
- The phone has a third Tailscale device when all three apps are on it; each is idle without traffic.
- The core stays one for all three apps; HomeView needed only `NewView`.
