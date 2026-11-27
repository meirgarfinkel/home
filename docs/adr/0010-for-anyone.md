# 0010. The apps are for anyone, on their own machines

- Status: accepted
- Date: 2026-11-27

## Context

ADR 0009 says each app can be installed without the others. Asked who installs them, the owner said: lots of
random people on random machines. Until now the docs assumed one owner on one home machine, with installers
and updates out of scope.

## Decision

Each app is a product anyone can download and install on their own computer, which then serves their own
devices over their own tailnet. Each app stays fully separate (ADR 0009).

## Consequences

- **Installers and updates are back in scope:** one download per app per system (Windows, Mac, Linux), nothing
  else to install, updating itself. The old repos' packaging, self-test and update work (homepix, homedocs:
  PyInstaller-based installers on three systems; homeview: Electron) becomes reference material again.
- **Setup must work for non-technical people,** including getting onto Tailscale; a tailnet-only app
  means every phone that views it needs Tailscale too. Settled in ADR 0011.
- **The server runs on machines we don't control:** laptops that sleep, 8 GB of RAM, no GPU, Windows and
  Mac as well as Linux. homedocs' 8 GB, CPU-only rule and homepix's three-platform rule apply again.
- **Something has to start the server and show it's running** (a tray icon, starting at login), since a
  browser page can't. Settled in ADR 0013: each app is its server plus a tray icon.
- **Security matters more:** other people's photos, documents and cameras.
- **Licences matter:** homepix and homedocs are GPL-3.0, homeview MIT; the models keep their own licences
  (MobileCLIP's Apple sample code licence among them). The new repo's licence is still to choose.
- **Households:** several people in one home may share one install, which bears on homepix's "multiple users:
  not planned".
- VISION's "not the goal: installers for other people's computers" no longer holds and is removed.
