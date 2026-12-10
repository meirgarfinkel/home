# 0028. homedocs' app: the same start-up, access and pages as homepix

## Status
Accepted (2026-12-10).

## Context
Slice 2 of homedocs (`docs/superpowers/specs/2026-12-10-homedocs-app-design.md`) makes homedocs an app: a tray icon,
a browser page at localhost, the same page on the phone over Tailscale, and the owner's settings. The owner asked
for it to work like homepix and to be easy to use.

## Decision
- homedocs starts with `home_core.launch.run_app` on port 47260: the same claim, Tailscale helper, gatekeeper
  (owner or tailnet visitor) and tray as homepix (ADR 0011, 0013, 0017).
- Phones use the browser page at the tailnet address; no phone app and no pairing in this slice (approach A).
- Changing folders, left-out files and the first run is the computer's owner only; a phone can see and add documents.
- Documents added from any device are streamed into the `Added documents` folder in homedocs' data folder (the only
  place homedocs writes apart from its own database), and are skipped when the same bytes are already there.
- The web pages use the shared design system (`packages/design`), one main action per screen.

## Consequences
- The web app is `apps/homedocs/web` (`@home/homedocs-web`); it is built to `web/dist` and served by the server.
- Not yet built: the model download in the first run, a "start with this computer" switch, the phone QR code on the
  start page, and the end-to-end browser tests.
