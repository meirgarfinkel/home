# 0030. One packaging for both apps, and the update check

## Status
Accepted (2026-12-10).

## Context
homepix had its Linux and Windows downloads (ADR 0027, the installers spec); homedocs had none. The owner asked
for homedocs' installers and the update check for both apps, and doesn't want duplicate code.

## Decision
- **One packaging** in `apps/packaging/` (AGPL: it builds the apps): the scripts take the app's name and read
  its entry in `apps.json` (name, port, module, web package, icon, data files, menu category, Windows id). The
  same goes for the release workflows (`release-linux.yml`, `release-windows.yml`): a tag `<app>-<version>` builds
  that app; a pull request touching the packaging builds both as a trial.
- **Versions** are written into the bundle at build time (`version.txt`, from the tag). Source runs have none.
- **The update check** (`home_core/update.py`): daily, newest `<app>-<version>` release, the file for this way of
  installing, checked against the release's SHA-256 list, then offered in the tray. Nothing installs itself
  (ADR 0013). An AppImage is replaced in place and restarted; the Windows installer runs silently and restarts
  the app; a .deb opens in the system's installer.
- **Tray items can change** (their words and whether they show), and the menu is redrawn from any thread, on
  both the Linux tray (`sni.py`) and pystray.
- **Start with this computer** in an AppImage uses `$APPIMAGE`, the file's own path, not the path it runs from
  (which changes at each start).

## Consequences
- Updates trust GitHub's HTTPS and the release's own SHA-256 list (no signatures: no code-signing keys yet).
- A .deb update needs the owner's password, as any system package does.
- Adding the third app (homeview) is an entry in `apps.json` and a tag.
- Macs came after (ADR 0031): `release-mac.yml`, the same tag, `SHA256SUMS.mac`.
