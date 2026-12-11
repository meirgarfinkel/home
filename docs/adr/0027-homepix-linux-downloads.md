# 0027. homepix's Linux downloads: an AppImage and a .deb, built in a glibc 2.34 container

- Status: accepted
- Date: 2026-12-09

## Context

ADR 0013 puts each app in one download per system: the server, its tray and the Tailscale helper. The installers
spec (`docs/superpowers/specs/2026-12-09-homepix-installers-design.md`) takes Linux first.

## Decision

- One PyInstaller one-folder bundle; the AppImage and the .deb are both packed from that folder.
- Built inside a `quay.io/pypa/manylinux_2_34_x86_64` container, so the bundle needs glibc 2.34 at most. The
  build image's own libgcc is left out (every Linux system has one).
- Released from a tag `homepix-<version>` by CI (`.github/workflows/release-linux.yml`, which builds homedocs
  from `homedocs-<version>` the same way: ADR 0030), with `SHA256SUMS`.

## Consequences

- Windows needs its own installer slice, checked on a Windows machine.
- Updates (verify against SHA256SUMS, then offer in the tray) are a later slice; nothing installs itself.
- Ubuntu 22.04 (glibc 2.35) is too new as a build image, so builds don't run on it.
