# Updates in the app (short design)

Status: merged (PR #36); a real update not yet tried (it needs two releases).

**Why**: the owner's list of 2026-12-11, item 2, "updates in-app". The tray already offers a checked update
(ADR 0030); the owner spends their time in the app's page, so the page shows and chooses it too.

**What**: Settings, under "This computer" (on the computer only): "HomePix 1.1.0", then either Check now, or
"HomePix 1.2.0 is ready." with Update and restart (Open the installer for a .deb). While it updates: "HomePix is
updating and will open again in a moment.", and the page reloads once the new version answers.

**Approaches**
1. The page asks the server, which uses the tray's updater (chosen): one offer, one download, the tray and the
   page always agree.
2. The page checks GitHub itself: a second check and download, and the page can't run an installer.
3. Only a link to the release page: no update at all, just a download by hand.

**Non-goals**: phone apps (the owner: not needed yet); updating from a phone.

**Calls made here** (not asked): the place (Settings, This computer); a Check now button; owner-only; the page
reloads itself after a restart.
