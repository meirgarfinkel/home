# Building homepix's downloads

Two files people download and open, each holding everything homepix needs (its own Python and libraries, the web
page, the Tailscale helper and ExifTool); only the models download later, on first use. ADR 0026 says why it's
built this way.

- **Linux:** `HomePix-x86_64.AppImage`, built in AlmaLinux 9 (glibc 2.34), so it runs on Ubuntu 22.04 and newer,
  Debian 12+, Fedora and Arch. x86_64 only.
- **Windows 10 and 11:** `HomePixSetup.exe`, a per-user installer (no administrator password).

Each build ends with the program's `--self-test` (a throwaway data folder, never yours): the libraries, the helper,
ExifTool, the server and the page, and the models when they're there. It prints `SELF-TEST OK`.

## Linux, on this computer

Once: `sudo apt install podman`. Then, from the repo:

```bash
bash apps/homepix/packaging/build_in_container.sh      # → apps/homepix/packaging/dist/HomePix-x86_64.AppImage
```

It builds the web page and the helper here, then the rest inside AlmaLinux 9, and stops if any bundled file needs a
newer glibc than 2.34. The first run takes a while (the build machine and Python are downloaded); later ones a few
minutes. Then check it on other Linuxes (each in a fresh container, as an ordinary user, nothing installed); with a
models folder it also checks search and faces:

```bash
for image in debian:12 ubuntu:22.04 ubuntu:24.04 fedora:latest archlinux:latest; do
  bash apps/homepix/packaging/smoke_test.sh "$image" apps/homepix/packaging/dist/HomePix-x86_64.AppImage ~/.local/share/homepix/models
done
```

Trying something quickly without the container: `build_linux.sh` runs directly (set `HOMEPIX_BUILD` to a folder
holding `home-tailnet` and `requirements.txt`, as `build_in_container.sh` makes them); that AppImage may not run on
Linuxes older than this one.

## Windows, on GitHub

`.github/workflows/homepix-downloads.yml` builds `HomePixSetup.exe` on GitHub's Windows machines for every branch
push that touches packaging, and by hand (Actions → homepix-downloads → Run workflow). It installs it silently, runs
the installed copy's self-test with the models, and keeps the installer under the run's **Artifacts** for 7 days.
Download it from there and try it on a PC.

On a Windows PC with uv, Node 24, pnpm, Go and Inno Setup 6:
`powershell -ExecutionPolicy Bypass -File apps\homepix\packaging\build_windows.ps1`.

The installer isn't signed, so Windows says "Windows protected your PC" the first time: **More info**, then **Run
anyway**. Signing needs a yearly certificate.

## A release

1. Raise `__version__` in `apps/homepix/server/homepix_server/__init__.py` and `version` in
   `apps/homepix/server/pyproject.toml` together (a test keeps them equal).
2. Tag it and push the tag: `git tag homepix-<version> && git push origin homepix-<version>`.
3. The workflow builds both files (Linux in the same container, checked on the five Linuxes), checks that the tag
   matches the version, and publishes the release `homepix-<version>` with both files, `SHA256SUMS` and
   `release-notes.md`.

Updating keeps everything: the library, index and names live in the data folder (`~/.local/share/homepix`,
`%LOCALAPPDATA%\homepix`), apart from the program. On Windows the installer's ID (in `homepix.iss`) must never
change, or an update installs beside the old copy.

## Pins

Each is pinned and checked, and updated by hand:

- PyInstaller: `build-requirements.txt`. The app's own packages: `uv.lock`.
- ExifTool: `VERSION`/`SHA256` in `bundle_exiftool.sh` and `$Version`/`$Sha256` in `bundle_exiftool.ps1`, all four
  together (checksums at exiftool.org/checksums.txt). On Linux it runs on its own trimmed Perl, found by watching it
  read and write every kind of file; the build checks it works with nothing but the bundle.
- appimagetool and its runtime: the four lines at the top of `build_linux.sh`.
