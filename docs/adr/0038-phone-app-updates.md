# 0038. The phone apps update themselves from the releases page

## Status
Accepted (2026-12-16).

## Context
The computer apps offer their own updates on their Settings page (ADR 0032). The four Android apps had none: a new
version meant finding its release on GitHub and installing the APK by hand. The owner asked that every app, HomePlay
included, have its updates built in (2026-12-16). Earlier (2026-12-04) the owner had put it off, since HomePix's,
HomeDocs' and HomeView's pages come from the computer and change without a phone update.

## Decision
- **One way for all four, in `apps/phone-shell/android` (`AppUpdates`)**: the app reads the project's releases list
  (the same one the computer apps read), takes the newest `<app>-android-<version>` that is newer than its own
  `versionName` and has an APK, and skips drafts and pre-releases. It downloads the APK, checks it against the
  `SHA-256:` line in that release's notes, and hands it to Android's own installer (`PackageInstaller`).
- **Nothing installs itself.** The person presses Update. Android asks once to allow the app to install apps, then
  asks to confirm the update, and refuses an APK that isn't signed with the app's own key (the release key outside the
  repo).
- **Where it shows**: HomePlay has ☰ → Updates, a page of its own. HomePix, HomeDocs and HomeView show the computer's
  page, so the phone app gives the page `window.HomeAppUpdates`. The page's Settings shows Updates with the app's
  version, Check now and Update (`AppUpdateOffer` in `packages/design`). It shows only inside the app.
- **Releases keep their `SHA-256:` line** in their notes, as they do now.

## Consequences
- Every Android app asks for `REQUEST_INSTALL_PACKAGES`.
- The first version with this still has to be installed by hand. Updates after it come from inside the app.
- A development build (debug key) can find an update but can't install it: Android refuses the release key over it.
