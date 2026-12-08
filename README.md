# home

Three apps anyone can install on their own computer. Each runs on that computer, opened in the browser there and
from the person's other devices over [Tailscale](https://tailscale.com), never on the public internet.

- **HomePix**: your photos and videos (the timeline, search by people, dates and descriptions, faces, duplicates,
  imports, photos sent from your phone).
- **homedocs** and **homeview**: coming later.

## Get HomePix

From the [releases page](https://github.com/meirgarfinkel/home/releases), the latest `homepix-<version>`:

- **Windows 10 and 11:** `HomePixSetup.exe`. Windows may say "Windows protected your PC": choose **More info**,
  then **Run anyway**. It installs for you alone, with no administrator password.
- **Linux** (Ubuntu 22.04 and newer, Debian 12+, Fedora, Arch): `HomePix-x86_64.AppImage`. Once, allow it to run
  (right-click, **Properties**, **Permissions**, **Allow executing file as program**), then open it.

The phone app is there too (`homepix-android-<version>`).

## For developers

`CLAUDE.md` has how to run and test everything; `docs/` is the project's memory (start with `docs/VISION.md` and
`docs/ARCHITECTURE.md`); `apps/homepix/packaging/BUILDING.md` builds the downloads.

Licences: `apps/` is AGPL-3.0, `packages/` is Apache-2.0 (`LICENSE`).
