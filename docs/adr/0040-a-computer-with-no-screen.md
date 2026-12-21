# 0040. A computer with no screen (a Raspberry Pi over SSH), and HomePix's Linux ARM downloads

## Status
Accepted (2026-12-21).

## Context
A friend of the owner wants HomePix on a Raspberry Pi 4 (4 GB, 1 TB SSD) that has no screen and is reached over
SSH. The downloads were x86_64 only, and an app assumed a desktop: it opened a browser and a tray icon, Auto start
was a desktop login entry, and setting up folders, imports, pairing and updates works only on "the computer the
app runs on" (ADR 0011, 0015). The owner chose, of three ways: running without a screen, managed over an SSH
tunnel ("Build a"); not a named tailnet login treated as the owner, and not a Docker image.

## Decision
- **No screen** is Linux with neither `DISPLAY` nor `WAYLAND_DISPLAY` (`home_core.desktop.headless`). The app then
  has no tray and opens no browser; it prints its address and the SSH line (`ssh -L 47250:localhost:47250 <the
  computer>`), and runs until a signal or an update closes it.
- **The SSH tunnel is the computer's own browser.** Its requests come from 127.0.0.1 with a `localhost` Host, so
  the gatekeeper sees the owner, unchanged.
- **Folders are typed** there: no folder window can be shown, so Add folder, Leave out a folder and an import's
  folders ask for the folder's path in a dialog on the page (the owner: "Type the path"), and the server checks
  it's a folder on that computer (`home_core.folders.choose`). A browser of the computer's folders was the other
  way, left for later.
- **Auto start** there is a systemd user service (`~/.config/systemd/user/<app>.service`, `Restart=always`, so an
  AppImage that updates itself comes back), enabled, with linger so it starts at boot.
- **Updates**: Linux files are per processor (`-aarch64.AppImage`, `_arm64.deb`; `SHA256SUMS.arm64`). A .deb with
  no screen can't open the software installer: the page shows `sudo apt install <file>` to type there.
- **HomePix only is built for ARM** (`apps.json` `arm64`), on GitHub's `ubuntu-24.04-arm` runner in the
  `manylinux_2_34_aarch64` container. HomeDocs and HomeView fetch llama.cpp and go2rtc for x86 only.
- **The same models everywhere.** MobileCLIP S0, YuNet and SFace (~130 MB) are already phone-class; a Pi edition
  with others would need its own tuning, and a library's portable copy (ADR 0033) would differ between computers.

## Consequences
- The .deb of HomePix depends on ExifTool, which a computer without a desktop won't have.
- Nobody here has a Pi: the first ARM release is checked by the friend (install, the SSH tunnel, a first index).
- Managing it from a phone over the tailnet would be a change to ADR 0011 and 0015, decided on its own.
