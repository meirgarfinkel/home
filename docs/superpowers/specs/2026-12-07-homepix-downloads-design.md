# homepix: the downloads (Linux AppImage, Windows installer)

Date: 2026-12-07. Status: design, for the owner's approval (questions answered 2026-12-07). ROADMAP phase 3's last item.

## Why

The apps are for anyone (ADR 0010): someone who has never seen this repo downloads one file, double-clicks it
and has homepix, with nothing else to install. Doing it now, while homepix is the only app on `packages/core`,
makes packaging problems show before homedocs and homeview are built on the same base (ROADMAP).

## Goals

- **Linux:** `HomePix-x86_64.AppImage`, one file, made executable once, then double-clicked. Runs on Ubuntu
  22.04 and newer, Debian 12+, Fedora, Arch (built against glibc 2.34, AlmaLinux 9).
- **Windows 10 and 11:** `HomePixSetup.exe`, installs for the person without an administrator password, Start
  menu shortcut (desktop shortcut optional), uninstalls cleanly, an update installs over the old version.
- Each download holds everything: Python and every library, the built web page, the Tailscale helper
  (`home-tailnet`) and ExifTool (ADR 0025). Only the models download later, as now (pinned, checksummed).
- Both work as running from source does: one copy only, the browser opened, the tray (Open, Use on your phone,
  Start with this computer, Quit), Start with this computer starting the download (not a temporary path), the
  phone reaching it over the tailnet, details written through the bundled ExifTool, Delete to the system Trash /
  Recycle Bin.
- Published on GitHub's releases page as `homepix-<version>` (the phone app's are `homepix-android-<version>`).
- **It replaces the old HomePix (1.17.4)** (the owner, 2026-12-07): installed over it, taking over its entries,
  keeping the library (both already use the same data folder).
- **Quit and Start with this computer are also in the page's ☰ menu** (the owner, 2026-12-07), shown only on
  this computer (localhost), so they're there on desktops that show no tray icons (plain GNOME on Fedora and
  Debian).

## Non-goals (this round)

- The Mac disk image (the owner has only an old Intel Mac; the libraries need Apple chips and macOS 14), the
  .deb, checking for updates, code signing (Windows shows "Windows protected your PC" → More info → Run anyway;
  said on the release page), making the download smaller (OpenCV's size stays).

## Anti-goals

- A download that works on the builder's computer only (a library found on the machine, not in the bundle).
- A self-test or first run that touches the person's own data folder or photos.
- Anything that opens homepix beyond localhost and the tailnet (ADR 0011).

## Approaches

1. **Port the old homepix's packaging (`~/dev/homepix/packaging/`), Linux built and checked locally in
   containers, Windows built on GitHub.** Chosen by the owner.
2. Build the Windows installer by hand on the owner's PC (`build_windows.bat`): Python, Go, Node and Inno Setup
   set up on Windows and kept current for every release. GitHub does the same with no set-up, free now the repo
   is public.
3. Nuitka instead of PyInstaller: slower builds, rougher with onnxruntime, OpenCV and pystray; gives up a recipe
   that already shipped on the same libraries.

Also considered, at the owner's question: **Windows through Wine.** It can build, but it can't check: Wine brings
its own system libraries, so a download missing one (onnxruntime's C++ runtime is the usual one) passes under
Wine and fails on a real PC, and Wine's own gaps (tray, Recycle Bin, drives) make failures Windows never has. It's
also a second recipe to keep working. Real Windows is GitHub's runner, then the owner's PC.

## The design

### What's in a build

- PyInstaller, one folder (`dist/HomePix/`), windowed (no console on Windows), from a small entry script that
  runs `homepix_server.__main__`. A spec file `apps/homepix/packaging/homepix.spec` (AGPL, it's the app's), ported
  from the old one minus Qt (the new app has no window of its own; pystray draws the tray).
- Inside it, next to the executable: `home-tailnet` / `home-tailnet.exe` (Go, built with `GOOS`/`GOARCH` for the
  target; `home_core.helper.find_helper` already looks there when frozen), the built web page (`web/dist`), the
  icon, and `exiftool/` (pinned version and SHA-256, ported `bundle_exiftool.sh` for Linux with its own trimmed
  Perl, `bundle_exiftool.ps1` for Windows' official build).
- The server finds bundled things through one place when frozen: `WEB_DIR` (today a repo path in
  `__main__.py`) and ExifTool (`media/exiftool.py`: bundled copy first, then `HOMEPIX_EXIFTOOL`, then the PATH).
- **Start with this computer** writes the stable path: on Linux the AppImage's own file (`$APPIMAGE`), not the
  temporary mount `sys.executable` points into; on Windows the installed `.exe`.
- **The AppImage** adds HomePix to the applications menu on its first run (a `.desktop` entry and icon in the
  person's own folders, pointing at `$APPIMAGE`), as the old one did. If the AppImage is moved, the next run
  rewrites the entry.
- **The version** lives in one place (`homepix_server.__version__`), used by the installer (Inno's `AppVersion`,
  so an update replaces the old one) and checked against the release tag.

### Replacing the old HomePix

- **Version 2.0.0**, so it reads as an update over 1.17.4 (the old numbering continues; `pyproject.toml`'s
  0.1.0 becomes 2.0.0).
- **Windows:** the old installer's AppId (`{8B6C7A51-3E2D-4F7B-9C1A-6D5E4F3A2B10}`), name and folder
  (`%LOCALAPPDATA%\Programs\HomePix`, `HomePix.exe`), so Inno installs over it and the installed-apps list shows
  one HomePix. The installer removes what the old app left that the new one doesn't use: its Start-up
  `HomePix.vbs` and its "Open with" registry entries (the full list from `~/dev/homepix/packaging/homepix.iss`
  and the old app's code). The old app's in-app updater stays the old app's.
- **Linux:** the new app's menu entry and login entry use the same file names as the old app's
  (`homepix.desktop`), so they're rewritten to point at the new AppImage; the AppImage's file name stays
  `HomePix-x86_64.AppImage`. An old AppImage left on disk still runs if double-clicked; one copy only
  (the shared port and lock) keeps two from running at once on the same data folder: the builder checks the old
  app's lock and port and, if they differ, the new app says plainly that the old HomePix is running.
- **The old repo** gets one last release, `v2.0.0`, holding the new files under the old updater's names
  (`HomePixSetup.exe`, `HomePix-x86_64.AppImage`), so old installs update themselves into the new app (the old
  updater takes the highest `vX.Y.Z` and checks GitHub's checksum). Published only with the owner's go-ahead.
- The hand check's "update over an older version" is the new installer over the old 1.17.4 install.

### Quit and Start with this computer in the ☰ menu

On this computer only (requests from localhost, as Show in folder is, ADR 0013): "Start with this computer"
(on/off, as the tray's) and "Quit HomePix" (asks first: phones lose it until it's started again). Both act through
the same code as the tray's items. The menu's existing look and wording rules apply (DESIGN-SYSTEM).

### Windows on the server itself

The server has never run on Windows. A `windows-latest` pytest job is added to `homepix.yml`, and what it turns
up is fixed in this work (my call: the self-test and a hand check alone would miss the Windows-only paths:
Recycle Bin, drives, `winreg` autostart, the instance lock). Known already (TODO): the helper needs
`CREATE_NO_WINDOW`; "Show in folder" with spaces in the path.

### Self-test

`HomePix --self-test` (like `--at-login`, for builds and checks only, never something people type): runs with a
throwaway data folder (never the person's), starts the server and the helper, fetches the page and an API route,
opens ExifTool and reads a bundled test image, imports onnxruntime, OpenCV, pillow-heif, and loads the models
if they're in the throwaway folder's `models/`, and runs `home-tailnet --version` (the helper has no offline
mode, and a fresh one would contact Tailscale; my call: the self-test proves the bundled helper runs on that
system, the hand check proves the tailnet); prints `SELF-TEST OK` and exits 0, or what failed and exits 1. No
browser, no tray, no network beyond localhost.

### Building and checking

- **Linux, locally** (the owner installs Podman once: `sudo apt install podman`):
  - `apps/homepix/packaging/build_in_container.sh`: builds the web page, the helper and the AppImage inside an
    AlmaLinux 9 image (Python 3.13, Node 24, Go from the repo's pins), and stops if any bundled library needs a
    newer glibc than 2.34. A few minutes after the first time.
  - `apps/homepix/packaging/smoke_test.sh`: runs the AppImage's self-test in fresh Debian 12, Ubuntu 22.04 and
    24.04, Fedora and Arch containers, optionally with the models folder.
  - Then the owner tries it by hand on the desktop.
- **Windows, on GitHub** (`.github/workflows/homepix-downloads.yml`): on pull requests that touch packaging (and
  by hand from the Actions tab), a `windows-latest` job builds the installer, installs it silently, runs the
  installed app's self-test with the models, and keeps the installer as a run artifact. The owner downloads it
  and tries it by hand on the PC.
- **A release** (a `homepix-<version>` tag, e.g. `homepix-2.0.0`): the same workflow builds both (Linux through the same container
  script on an Ubuntu runner, plus the distro self-tests), checks the tag matches `__version__`, and publishes
  the release `homepix-<version>` with both files and their SHA-256s.

### Tried by hand (the owner)

On Linux and on the Windows PC: install or run (on Windows, over the old 1.17.4); the browser opens on the timeline; add a library; the tray's
four items; Start with this computer, then log out and in; the phone reaches it over the tailnet; Delete and
Undo; a duplicate's details written (ExifTool); Quit and Start with this computer from the ☰ menu;
Quit; on Windows, uninstall; the library kept across the update from the old app.

### Docs

`apps/homepix/packaging/BUILDING.md` (how to build, check and release); ARCHITECTURE (the frozen layout);
ADR 0013's and 0025's "left for the downloads" lines made current; README's download section; CLAUDE.md's
commands; REQUIREMENTS' "Decided, not ported yet" item narrowed to what's left (Mac, .deb, updates).

## Left to the builder

The spec file's excludes and hidden imports, trimming what PyInstaller pulls in, the container image's exact
set-up, the self-test's test image, the AppImage tool (appimagetool, pinned and checked), the workflow's caching,
and how a release's notes read (they say the Windows warning and the AppImage's one-time "Allow executing").
