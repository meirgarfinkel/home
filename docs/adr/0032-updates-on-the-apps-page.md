# 0032. Updates on the app's own page

## Status
Accepted (2026-12-11).

## Context
The update check (ADR 0030) offers a downloaded, checked update in the tray only. The owner asked for "updates
in-app": seen and chosen from the app's own page, where they spend their time, not only from the tray.

## Decision
- **The same offer, on the page.** `home_core/update_api.py` adds `GET /api/update` (the version, whether this
  copy can update, the offer, whether updating restarts the app), `POST /api/update/check` (Check now) and
  `POST /api/update`. Both apps register it; the shared `UpdateOffer` in `@home/design` shows it in Settings,
  under "Updates", on the computer only.
- **Only the computer chooses.** Anyone can see the version; checking and updating are owner-only (a phone
  can't restart the computer's app).
- **Updating from the page does what the tray's item does**: the updater applies the offer, and an update that
  restarts the app (AppImage, Windows, Mac) closes it a second later through the tray's new stop function (the
  Linux tray wakes its own loop with a D-Bus Ping; pystray's `stop`). A .deb opens the system's installer and
  the app stays open. The page waits for the new version to answer, then reloads.
- **One check at a time**: the daily check and Check now share a lock, so an update is downloaded once.
- Phone apps: no in-app update (the owner said on 2026-12-04 it isn't needed yet).

## Consequences
- A copy run from source says it runs from source and updates with its code; its Check now says what the newest release is (the owner wanted a manual check in every app, 2026-12-16).
- After an AppImage or Mac update the app comes back in the tray (`--at-login`), so the page reloads itself;
  after a Windows update the installer starts the app again.
