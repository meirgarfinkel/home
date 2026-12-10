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
- Phones use the HomeDocs phone app (ADR 0029), or the browser page at the tailnet address on a phone that has
  Tailscale's own app. No pairing: HomeDocs takes nothing from a phone but documents, which any tailnet visitor may add.
- Changing folders, left-out files and the first run is the computer's owner only; a phone can see and add documents.
- Documents added from any device are streamed into the `Added documents` folder in homedocs' data folder (the only
  place homedocs writes apart from its own database), and are skipped when the same bytes are already there.
- The web pages use the shared design system (`packages/design`), one main action per screen.

## Consequences
- The web app is `apps/homedocs/web` (`@home/homedocs-web`); it is built to `web/dist` and served by the server.
- The first run downloads the chosen models in the background (`download.py`, the same functions as
  `tools/fetch_models.py`), with progress on the page; the engine loads them once they're there.
- "Start with this computer" is the tray's switch (`home_core.autostart`), shown and set from Settings too.
- The phone's QR codes (`home_core.qr`, shared with homepix) are on Use on your phone: get the app, then connect it.
- Browser tests (`apps/homedocs/web/e2e`) run the real server with a throwaway data folder.
