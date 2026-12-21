# HomePix on a Raspberry Pi (a computer with no screen)

Status: merged (PR #65), released (`homepix-0.3.0`); not yet tried on a real Pi.

## Intent

A friend of the owner has a Raspberry Pi 4 (4 GB, 1 TB SSD) and runs it over SSH, with no screen. HomePix should
install and run on it: an ARM download, and an app that runs without a desktop, starts with the computer, and is
set up from another computer through an SSH tunnel.

## Goals

- A Linux ARM (aarch64) AppImage and .deb of HomePix on each release, which update themselves as the x86 ones do.
- Without a desktop (Linux, no `DISPLAY` or `WAYLAND_DISPLAY`): no tray, no browser; the app runs until it's
  stopped, and says where it is and how to reach it (`ssh -L 47250:localhost:47250 <computer>`).
- Auto start (the Settings page's switch) works there: a systemd user service, started at boot (linger).
- The things only "the computer HomePix runs on" may do (folders, imports, pairing, updates) work through the SSH
  tunnel: the tunnel's requests arrive from 127.0.0.1 with a `localhost` Host, so the gatekeeper sees the owner.
  No change to the gatekeeper.

## Non-goals

- A Pi edition with other models. The models (MobileCLIP S0, YuNet, SFace, ~130 MB) are already phone-class;
  others would need their own tuning and would make libraries and their portable copies differ between computers.
- Managing a headless computer from a tailnet browser (approach B; a later decision of its own).
- ARM builds of HomeDocs and HomeView (their llama.cpp and go2rtc builds are fetched for x86 only).
- Measuring speed on a Pi: nobody here has one; the friend's first index is the measurement.

## Approaches

- **A (chosen by the owner).** Headless running, managed over an SSH tunnel; ARM downloads; a systemd user
  service for Auto start. Smallest change; the security model stays as it is.
- B. A named tailnet login treated as the owner. Changes ADR 0011/0015's "only on this computer"; later.
- C. A Docker image. A fourth way to install and update, for nothing the helper needs; dropped.

## Design

- `home_core.launch.headless()`: Linux with neither `DISPLAY` nor `WAYLAND_DISPLAY`. `run_app` then opens no
  browser (also when a copy already runs: it prints that copy's address), prints its address and the SSH line,
  and waits until SIGTERM/SIGINT or the update closes it (`updates.stop_app`), instead of `tray.run`.
- `home_core.autostart` on headless Linux: `~/.config/systemd/user/<app>.service` (`Restart=always`, so an update
  that quits comes back), `systemctl --user daemon-reload` and `enable`, and `loginctl enable-linger` so it starts
  at boot before anyone logs in. Off: `disable`, the file removed. `enabled()` is either entry.
- Updates: the asset names carry the machine's architecture (`x86_64`/`aarch64` AppImage, `amd64`/`arm64` .deb);
  the ARM files' checksums are in `SHA256SUMS.arm64` (both jobs upload to one release). A headless .deb can't open
  the software installer: its offer says the command to run instead (`sudo apt install <file>`), on the page.
- Packaging: `apps.json`'s `arm64` marks the apps built for ARM (homepix). The Linux workflow adds an
  `ubuntu-24.04-arm` job per such app, in the `manylinux_2_34_aarch64` container, with appimagetool's aarch64
  build. The .deb depends on ExifTool for HomePix (`deb_depends`), which a server without a desktop won't have.
- Folders with no screen (added at the owner's check, "Type the path"): Add folder, Leave out a folder and an
  import's folders ask for the path in a dialog when no folder window can be shown; the server checks it.
