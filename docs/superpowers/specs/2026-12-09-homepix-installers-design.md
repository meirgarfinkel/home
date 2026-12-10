# homepix installers (phase 3, the install work)

Date: 2026-12-09. Decided with the owner: the downloads are back in scope (2026-12-09), Linux first.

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
  `homepix_<version>_amd64.deb` and `SHA256SUMS`. (The Android release is `homepix-android-<version>`; it stays.)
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
  runner (`windows-latest` in `.github/workflows/homepix-windows.yml`) and produces `dist\homepix\`.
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
