# 0026. homepix's downloads: PyInstaller, Linux built in containers, Windows on GitHub

- Status: accepted
- Date: 2026-12-07

## Context

The apps are for anyone (ADR 0010): one download per system, nothing else to install (ADR 0013). homepix is the
first app to ship; doing it before homedocs and homeview are built shows packaging problems early (ROADMAP phase
3). The design is `docs/superpowers/specs/2026-12-07-homepix-downloads-design.md`. The old homepix shipped the same
libraries with PyInstaller, an AlmaLinux 9 AppImage and an Inno Setup installer.

## Decision

- **PyInstaller, one folder**, with what homepix finds beside its program when built (`homepix_server/bundle.py`):
  `web/` (the page), `home-tailnet` (the helper, built with cgo off) and `exiftool/` (pinned and checksummed; on
  Linux with a Perl of its own).
- **Linux: an AppImage built in AlmaLinux 9** (glibc 2.34; runs on Ubuntu 22.04+, Debian 12+, Fedora, Arch), on the
  owner's computer with Podman (`build_in_container.sh`) and on GitHub for a release, checked by its `--self-test`
  in five Linuxes (`smoke_test.sh`).
- **Windows: an Inno Setup installer built on GitHub's Windows machines** (`homepix-downloads.yml`), installed
  silently there and its installed copy self-tested with the models, then tried by hand on the owner's PC. Per-user,
  no administrator password, its own installer ID.
- **A release is a `homepix-<version>` tag**: both files and their SHA-256s on GitHub's releases page.
- **`--self-test`** (like `--at-login`, never shown to people): a throwaway data folder, the libraries, the helper,
  ExifTool, the server and page, and the models when present.
- **Quit and Start with this computer are also in the ☰ menu** on this computer: some desktops (plain GNOME) show
  no tray icons, and without them HomePix couldn't be quit.
- **No code for moving off the old apps** (the owner, 2026-12-07: only the owner ever installed them; the repo stays
  free of legacy code). The new HomePix starts at 0.1.0; the owner removes the old one by hand. The old homepix's
  bring-in code (its settings, people, faces and readings) is removed too; what it brought in stays as data.

## Alternatives

- Building the Windows installer by hand on the owner's PC: Python, Go, Node and Inno Setup kept current there for
  every release. GitHub does it with no set-up, free since the repo is public.
- **Wine** (asked by the owner): it can build, but not check. Wine brings its own system libraries, so a download
  missing one passes under Wine and fails on a real PC, and Wine's own gaps (the tray, the Recycle Bin, drives)
  make failures Windows never has. It's also a second recipe to keep working.
- Nuitka: slower builds, rougher with onnxruntime, OpenCV and pystray, for a little speed and size.

## Consequences

- Not yet: the Mac disk image (the owner has an Intel Mac; the libraries need Apple chips), the .deb, checking for
  updates, code signing (Windows says "Windows protected your PC" → More info → Run anyway).
- The AppImage is about 124 MB (OpenCV is the largest part); the models still download on first use.
- The server's tests also run on Windows in CI (`homepix.yml`).
