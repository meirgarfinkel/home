# 0031. Mac downloads

## Status
Accepted (2026-12-11), to be checked on a Mac.

## Context
The apps are for anyone, on Windows, Mac and Linux (ADR 0010); homepix's requirements name Apple-chip Macs on
macOS 14 and newer. The installers spec left macOS out, and the code had no Mac parts since the port from the old
homepix. The owner asked for the system installers first (2026-12-11).

## Decision
- **One download per app:** `<Name>-<version>-arm64.dmg` with `<Name>.app` and a link to Applications, built on
  GitHub's Apple-chip Macs (`macos-15`) by `release-mac.yml` from the same tag `<app>-<version>` as the other
  systems (`apps/packaging/build-mac.sh`). Apple-chip only: Intel Macs aren't built for.
- **Signed ad hoc** (Apple chips run nothing unsigned): there is no Apple developer account, so macOS asks once
  to allow the app (System Settings, Privacy & Security, Open Anyway). Notarizing comes with a developer account.
- **A menu-bar icon only** (`LSUIElement`): the tray elsewhere; no Dock icon.
- **Mac parts in the code**, as the old homepix had them: the Finder's folder window (osascript), Start with this
  computer as a LaunchAgent opening the app in the background, the Finder's Trash through macOS (NSFileManager,
  which picks the name), Open and Show in the Finder with `open`, drives named by their mount point.
- **Updates:** the update check downloads the new disk image, checks it against `SHA256SUMS.mac`, and once
  chosen copies the app out of it over the old one and starts it again.

## Consequences
- Not tried on a Mac yet: the trial build in CI builds both apps and checks the started app answers at
  `localhost`; the tray, the folder window, the Trash and an update need a person at a Mac.
- After a crash just as a photo went to the Trash, HomePix can't look inside a Mac's Trash (it needs Full Disk
  Access), so that step is marked not done; the next indexing finds the photo gone.
- ExifTool isn't in the download (as on Linux and Windows): writing details needs it installed (Homebrew).
