# HomePix for iPhone

The iPhone app (Swift): the first-run screens, the library (the HomePix page in a web view, through the app's own
Tailscale), Share, and sending in the background. The Go core (`../core`) does Tailscale, the page's way in and the
sending; it's built into `HomePix/Frameworks/Homepixcore.xcframework` here.

It's installed from Xcode on a Mac with a free Apple ID: only on your own iPhone, and reinstalled every 7 days
(a free account's apps stop opening after that; Run again from Xcode).

## Install without Xcode (any Mac, or Windows)

GitHub builds the app on every change to `apps/homepix/phone/`, once on a pull request and again on main (docs and the
SideStore source don't count; `.github/workflows/phone-ios.yml`: the core, the
unit tests on a simulator, an unsigned `HomePix.ipa`). Releases named `homepix-ios-*` carry it.

1. Install Sideloadly (<https://sideloadly.io>); on a Mac, Control-click it → Open the first time.
2. Plug in the iPhone, drag `HomePix.ipa` into Sideloadly, enter your Apple ID, Start.
3. On the iPhone: Settings → General → VPN & Device Management → your Apple ID → Trust; Settings → Privacy &
   Security → Developer Mode → on.
4. A free Apple ID's signature lasts 7 days: install the same file again before then (sign-in and pairing stay).

## Updates through SideStore

With SideStore on the iPhone (see HomePlay's iPhone README for setting it up), add this source once, in SideStore →
Sources → +:

    https://raw.githubusercontent.com/meirgarfinkel/home/main/apps/homepix/phone/ios/sidestore-source.json

Install HomePix from there (Browse, or the source's page), not from an .ipa file: SideStore offers updates only to
an app it installed from a source, and one installed from a file stays at its version (it is then installed once
more from the source, and keeps its data). HomePix is then in SideStore's Browse; each new `homepix-ios-<version>` release shows as an update in My Apps, and
SideStore re-signs it with the 7 days' refresh. A release adds itself to the source with
`python3 apps/phone-shell/sidestore_source.py homepix HomePix.ipa "What changed"` (the release's own .ipa; the version
comes from it, so raise `CFBundleShortVersionString` and `CFBundleVersion` in `project.yml` first), committed to main
with the release.

## Build and install with Xcode (a Mac new enough for current Xcode)

One-time:

1. Install Xcode (App Store), open it once and let it install its components.
2. Install Homebrew (<https://brew.sh>), then: `brew install go xcodegen`
3. `go install golang.org/x/mobile/cmd/gomobile@latest golang.org/x/mobile/cmd/gobind@latest`, and add
   `~/go/bin` to your `PATH` (`echo 'export PATH="$HOME/go/bin:$PATH"' >> ~/.zshrc`, then open a new Terminal).
4. Xcode → Settings → Accounts → + → Apple ID: sign in. Your free "Personal Team" appears.
5. Your team's ID: Xcode → Settings → Accounts → your Apple ID → the team's row (ten letters and digits), or
   leave `HOMEPIX_TEAM` empty below and choose the team in Xcode (HomePix target → Signing & Capabilities).

Each build, in this folder (`apps/homepix/phone/ios`):

```bash
./build-core.sh                                              # the core (a few minutes)
HOMEPIX_TEAM=ABCDE12345 HOMEPIX_BUNDLE_ID=app.homepix.yourname xcodegen   # makes HomePix.xcodeproj
open HomePix.xcodeproj
```

The bundle ID must be one nobody else has used: `app.homepix.` and your name is fine. Then in Xcode:

1. Plug in the iPhone (or choose it over Wi-Fi), pick it at the top as where to run.
2. Product → Run. The first time, the iPhone says the developer isn't trusted: on the iPhone, Settings → General
   → VPN & Device Management → your Apple ID → Trust. Then Run again. (iOS 16 and later also ask for Developer
   Mode: Settings → Privacy & Security → Developer Mode → on, and restart.)
3. Product → Test runs the unit tests (on a simulator is fine).

## What it does

- Sign in with Tailscale (the account your computer uses), Scan the code on your computer (HomePix → ☰ → Use on
  your phone), Send new photos to HomePix (photo access: all photos, or only the ones you choose).
- Sends at once whenever the app is open, and in the background when iOS allows (often at night, charging, on
  Wi-Fi). Wi-Fi only unless mobile data is turned on in ☰ → Sending from this phone.
- Photos kept only in iCloud aren't downloaded or sent; the app says how many.
- It only reads your photos: nothing on the iPhone is changed or deleted.
