# HomePlay for iPhone

The whole app is the shared Kotlin code (`../shared`: the screens, YouTube Music, the playlists, the queue's rules)
and the iPhone's player over it (`IosPlayback`: AVPlayer, the lock screen's controls, playing on with the screen off).
This folder only holds the Swift that shows the shared screens, the icon, and the Xcode project as text.

It has the Playlists page, search, playlists, the radio and saved Mixes; not the Songs page (an iPhone's own music
isn't open to other apps).

## Install (any Mac, or Windows)

GitHub builds the app on every change to its code, once on a pull request and again on main (docs and the SideStore
source don't count; `.github/workflows/phone-ios-homeplay.yml`): an unsigned `HomePlay.ipa`.
Releases named `homeplay-ios-*` carry it.

1. Install Sideloadly (<https://sideloadly.io>); on a Mac, Control-click it → Open the first time.
2. Plug in the iPhone, drag `HomePlay.ipa` into Sideloadly, enter your Apple ID, Start.
3. On the iPhone: Settings → General → VPN & Device Management → your Apple ID → Trust; Settings → Privacy &
   Security → Developer Mode → on.
4. A free Apple ID's signature lasts 7 days: install the same file again before then (the saved playlists stay).

## Install from Linux: iloader

iloader (<https://github.com/nab138/iloader>, AppImage for Linux) signs in with an Apple ID and installs any `.ipa`
over USB: plug in the iPhone, Trust, sign in, Import IPA, pick `HomePlay.ipa`. To re-sign before the 7 days end, do
the same again with the same Apple ID: the app is installed over itself and keeps its playlists and liked songs.

## Updates through SideStore

With SideStore on the iPhone (installed with iloader, signed in), add this source once, in SideStore → Sources → +:

    https://raw.githubusercontent.com/meirgarfinkel/home/main/apps/homeplay/phone/ios/sidestore-source.json

Install HomePlay from there (Browse, or the source's page), not from an .ipa file: SideStore offers updates only to
an app it installed from a source, and one installed from a file stays at its version (it is then installed once
more from the source, and keeps its data). HomePlay is then in SideStore's Browse; each new `homeplay-ios-<version>` release shows as an update in My Apps, and
SideStore re-signs it with the 7 days' refresh. A release adds itself to the source with
`python3 apps/phone-shell/sidestore_source.py homeplay HomePlay.ipa "What changed"` (the release's own .ipa; the
version comes from it, so raise `CFBundleShortVersionString` and `CFBundleVersion` in `project.yml` first), committed
to main with the release.

## Build with Xcode (a Mac new enough for current Xcode)

One-time: Xcode, Java 17, the Android SDK (the shared module is built from the Android project; `ANDROID_HOME` set),
and `brew install xcodegen`. Then, in this folder:

```bash
./build-shared.sh                 # the shared code into Frameworks/ (./build-shared.sh simulator for the simulator)
HOMEPLAY_TEAM=ABCDE12345 HOMEPLAY_BUNDLE_ID=app.homeplay.yourname xcodegen   # makes HomePlay.xcodeproj
open HomePlay.xcodeproj
```
