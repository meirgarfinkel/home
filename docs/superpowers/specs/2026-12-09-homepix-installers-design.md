# homepix installers (phase 3, the install work)

Date: 2026-12-09. Decided with the owner: the downloads are back in scope (2026-12-09), Linux first.
Status: built for both apps with the update check, merged (PR #34); Windows and a real update not yet tried by hand.

## Goal

One download per system that a person installs and runs: the homepix server, its tray icon, the Tailscale helper
and the web page, in one folder. Linux gets an AppImage and a .deb; Windows gets an installer after the Linux
path is checked. Updates are checked against SHA-256 before anything is offered (ADR 0013 consequences).

## Decisions

- **One build, several wrappers.** PyInstaller builds a one-folder bundle (`homepix/`) with the Python code,
  dependencies, `web/dist`, the icon and `home-tailnet` (found next to the executable by `find_helper`). The
  AppImage and the .deb are both packed from that folder, so they can't drift apart.
- **Linux first.** AppImage, then .deb. The owner's order is not stated; this is the choice. Windows (installer
  built with Inno Setup or NSIS, Start with this computer through the existing Run key) is the next slice and is
  checked on a Windows machine before it ships. macOS is not in this spec.
- **glibc floor 2.34.** The bundle is built in a container with glibc 2.34 or older so it runs on older
  distributions too. Ubuntu 22.04 is glibc 2.35, so it is too new: the first bundle needs 2.35 (checked by
  reading its symbol versions). The build moves to `quay.io/pypa/manylinux_2_34` (glibc 2.34) and is checked again.
- **Release naming:** GitHub release `homepix-<version>` with assets `HomePix-<version>-x86_64.AppImage`,
  `homepix_<version>_amd64.deb` and `SHA256SUMS`, and for Linux on ARM (ADR 0040) `HomePix-<version>-aarch64.AppImage`,
  `homepix_<version>_arm64.deb` and `SHA256SUMS.arm64`. (The Android release is `homepix-android-<version>`; it stays.)
- **Built in CI**, not on the owner's computer: a workflow on tag `homepix-<version>` builds, tests the bundle
  starts and answers at `localhost`, and attaches the files and `SHA256SUMS`.
- **Updates (a later slice):** the tray checks the latest release once a day, downloads the file for this
  system, verifies it against `SHA256SUMS`, and only then says "Update to x" in the tray for the owner to choose.
  Nothing installs itself.
- **Start with this computer** already works per user on Linux (a `.desktop` autostart file, `autostart.py`);
  the AppImage path must be stable so the entry keeps working after updates.

## Slices

1. **Bundle (this branch's first slice):** a PyInstaller spec and build script; the bundle starts from its own
   folder, finds the helper and the web page, and passes a smoke test (`--version`-free: start, wait for the
   port, request `/`, stop). Tests first where code is written.
2. **AppImage:** packed from the bundle; checked by running it on this machine.
3. **.deb:** packed from the bundle; installs to `/opt/homepix` with a menu entry; checked with `dpkg -i` here.
4. **CI release workflow** on tag, with `SHA256SUMS`.
5. **Windows installer** (section below, started 2026-12-09).
6. **Update check** in the tray (verify-then-offer).

## Out of scope

Code signing (Linux has none; Windows and macOS need certificates the owner hasn't got yet), macOS, automatic
installing, telemetry.

## Risks

- PyInstaller with onnxruntime, OpenCV, pillow-heif and ExifTool needs each native library listed; a missing one
  fails only at runtime, so the smoke test must exercise faces, search and thumbnails.
- The bundle must never include the owner's private folder or real photos (hard rules); the smoke test uses the
  synthetic library only.

## Windows installer (slice 5)

Started 2026-12-09 (the owner: "start the windows installer").

- **Build on Windows only.** PyInstaller can't cross-compile, so `packaging/build-windows.ps1` runs on a Windows
  runner (`windows-latest` in `.github/workflows/release-windows.yml`) and produces `dist\homepix\homepix\`.
- **Installer: Inno Setup** (`packaging/windows/homepix.iss`), compiled on the same runner. Per person, no
  administrator rights: installed to `%LOCALAPPDATA%\Programs\HomePix`, a Start menu entry, an uninstaller. Start
  with this computer stays the app's own setting (`autostart.py`, the per-user Run key), so the installer adds no
  startup entry.
- **Release:** the same tag `homepix-<version>` as the Linux files; the Windows job adds `HomePix-<version>-Setup.exe`
  and the SHA-256 line to `SHA256SUMS`.
- **Checked:** the runner starts the installed copy's `homepix.exe` at localhost (throwaway data folder) and reads
  its page. Not yet checked: a real Windows 10 and 11 install, the tray, and Start with this computer.
- **Not in this slice:** code signing (Windows SmartScreen will warn "unknown publisher" until signed), the update
  check.

## homedocs too, from the same scripts (2026-12-10)

The owner: "finish installers" for homedocs as well, with no duplicate code. The packaging moved to
`apps/packaging/` (ADR 0030): one set of scripts (`build-in-container.sh`, `make-linux.sh`, `build-windows.ps1`,
`windows/app.iss`) and one entry per app in `apps.json`; output in `apps/packaging/dist/<app>/`. The release
workflows (`release-linux.yml`, `release-windows.yml`) build whichever app the tag names (`homepix-0.2.0`,
`homedocs-0.1.0`; the phone apps' `<app>-android-…` tags don't match), and on a pull request that touches the
packaging they build both apps as a trial, releasing nothing. homedocs' bundle holds no models: its first run
downloads them, as from source.

## The update check (slice 6, 2026-12-10)

As planned above, in `home_core/update.py` for both apps. An installed copy knows its version (`version.txt`,
written into the bundle at build time) and how it was installed (AppImage, .deb, Windows); from source there is no
check. A minute after start and then once a day it reads the project's GitHub releases, takes the newest
`<app>-<version>` above its own (not pre-releases), downloads the file for its system, and checks it against the
release's `SHA256SUMS` (`SHA256SUMS.windows` for the installer). Only a file that matches is offered, as a tray
item "Update to <Name> <version>". Choosing it:

- **AppImage**: the new one replaces the running one at the same path (so Start with this computer keeps
  working), the app quits, and the new one starts quietly in the tray.
- **Windows**: the installer runs silently (`/SILENT`), closes the app, installs over it, and starts it again.
- **.deb**: it opens in the system's software installer, which asks for the owner's password (a .deb needs root).

Not checked yet: a real update from one release to the next (it needs two releases); Windows on a real machine.
