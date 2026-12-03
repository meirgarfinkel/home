# homepix on the phone: one app for Android and iPhone

Date: 2026-12-03. Status: approved by the owner (2026-12-03, "Approved, write the plan"); built (plan
`docs/superpowers/plans/2026-12-03-homepix-phone-app.md`) and merged (PR #19); checked on Android by the owner
("share and delete work, merge"); the signed APK released
(homepix-android-0.3); the iPhone app built
on GitHub's Macs (the owner's Mac is too old for current Xcode) and installed with Sideloadly, checked by the owner.

Part 2 of the imports design (`2026-11-29-phase3-imports-design.md`). Part 1, everything on the computer, is
merged (PRs #12, #14, #15, #16): a paired phone already has its two sending routes and its own import
(ADR 0021).

## Intent

The owner: "make it the most simple setup for any user to use with their phone and to be able to view all their
server photos from their phone. So whatever accomplishes that is what I want." And: "I do want to build it for
iPhone as well even if it's just free Dev account ... I just want to see if it works but Android as well."

One HomePix app on the phone that (1) shows the whole library, the same HomePix page the computer serves, and
(2) sends the phone's new photos and videos to the computer by itself. Tailscale is inside the app, so the phone
needs nothing else installed.

## Goals

- Setup in three steps, nothing typed: install the app; **Sign in with Tailscale** in it; scan the code on the
  computer's **Use on your phone** page. After that the app shows the library and sends on its own.
- The library on the phone is the HomePix page itself (timeline, viewer, Settings as a visitor sees them), so
  every change to the page reaches the phone without a new app.
- New photos and videos are sent in the background, resumed after any interruption, never sent twice, and
  land in the phone's own import (`<first library folder>/<phone name>`).
- Android, and iPhone on a free Apple developer account, from one shared core.
- **Share from the app** (the owner: "open a photo and click share and the normal phone share menu should pop
  up"): the viewer's Share opens the phone's own share menu with the original photo or video.
- **Delete works from the app** (and rotate, when the page has it): they're the page's, so they come with it.
  Delete takes a photo out of the library only (to the computer's Trash, undoable); the phone's own copy stays
  and isn't sent again (the owner, "Library only").
- **Everything already on the phone is sent** the first time, then new photos as they're taken (the owner,
  "Everything on the phone"); what the library already has is skipped by its fingerprint (`/api/phone/have`).

## Non-goals

- App stores. Android: a signed APK from the releases page. iPhone: installed from Xcode on the owner's Mac
  (a free account: only the owner's devices, reinstalled every 7 days).
- A second library viewer in native code, the phone's own photos shown in the app, search on the phone, edits
  made on the phone (all dropped by ADR 0012).
- Sending from apps other than HomePix (WebDAV, ADR 0021).

## Anti-goals

- **A photo deleted or changed on the phone because of HomePix.** The app only reads the phone's photos.
- Anything reachable from outside the tailnet (ADR 0011): the app is a tailnet device, nothing listens for the
  internet, and the page it shows is reached only through its own Tailscale.
- A setup that asks a non-technical person for an address, a port, a code to type or a Tailscale app.
- Sending eating mobile data unasked: Wi-Fi (or another unmetered network) only, unless the person turns on
  mobile data.

## Constraints

- iPhone apps are built on a Mac with Xcode (the owner has one). A free account has no paid capabilities;
  built-in Tailscale (`tsnet`, in the app's own process, no VPN) needs none.
- iOS decides when an app runs in the background: sending there comes in bursts (often charging, on Wi-Fi), and
  at once whenever the app is open. Android runs it soon after a photo is taken (as the old app did).
- Licences (ADR 0016): the app is `apps/` (AGPL-3.0). The Go core may use `packages/tailnet` (Apache-2.0).
- The computer's routes, tokens and checks are ADR 0021's; this design adds pairing, not new ways in.

## Approaches

- **A. One shared Go core, two thin native apps** (the owner's choice, "A"). The core, built with `gomobile`
  for both phones, runs `tsnet`, gives the app's screen a private way to the computer, and does all the
  sending. Each native app (Kotlin, Swift) does only what only the phone can: the full-screen page, the camera
  for the pairing code, listing photos, asking for background time. The hard part is written and tested once,
  on Linux.
- B. The same core inside Capacitor: one JavaScript project makes both apps, but the screen is the web page
  anyway, photo access and background work stay native per platform, and it's another layer to keep up.
- C. Fully native: port the old `Sending.kt`, write a Swift copy. Reuses the most code, but two senders to
  keep alike and test twice.
- Sending the old app's way (reassessed at the owner's request): straight to the computer over the home
  network, found by mDNS, with its own TLS key from the QR. It needs the computer listening on the home network
  (ADR 0011: no open home network), works only at home, and brings back the discovery and key code ADR 0012
  dropped. Through `tsnet` the phone and computer connect directly on the same Wi-Fi, so it's close in speed,
  and the app needs Tailscale for the page anyway. Kept from the old app: ask first what's needed (batches of
  20), sending soon after a photo is taken, Wi-Fi only, never sending deletes.
- Ruled out: React Native or Flutter (a second way to make screens, when the screens are the HomePix page); a
  home-screen web app (no background sending, no Tailscale inside).

## Design

### Pieces

```
apps/homepix/phone/core/      Go, built by gomobile into an Android .aar and an iOS .xcframework
apps/homepix/phone/android/   Kotlin app (Gradle)
apps/homepix/phone/ios/       Swift app (Xcode project)
```

### The core (Go)

- **Tailscale:** `tsnet` with the host name `homepix-<phone name>`, state in the app's private storage. Not
  signed in: it gives a sign-in link, which the app opens in the phone's browser; the core notices when it's
  in. Signing out forgets the state.
- **The page's way in:** a small HTTP server on `127.0.0.1` (a random port, a random per-run path secret) that
  forwards every request to `https://homepix.<tailnet>.ts.net` over `tsnet`, streaming both ways (videos,
  Range requests). It rewrites `Host` and `Origin` to the computer's, so the gatekeeper sees an ordinary visit
  from this phone's tailnet device (kind `tailnet`, as a phone's browser is today). The app's web view loads
  `http://127.0.0.1:<port>/<secret>/` and nothing else; other apps on the phone don't know the secret.
- **Share:** given an item's id, it fetches the original over `tsnet` into the app's cache (one at a time,
  removed after) and gives the app its path, name and type.
- **Pairing:** given the code read from the QR (`homepix://pair?host=<homepix.<tailnet>.ts.net>&code=<one-time
  code>`), it calls `POST /api/phone/pair` over `tsnet` and keeps the computer's address and the token it gets.
- **Sending:** given the list of the phone's photos and videos (path, size, modified time, a way to read the
  bytes), it does what ADR 0021's routes expect: quick fingerprint and SHA-256 for files it hasn't seen
  (remembered in a small SQLite file by path, size and time, so nothing is read twice), `POST /api/phone/have`
  in batches, then `PUT /api/phone/file/<sha256>` in chunks, resuming from what the computer has. It stops
  cleanly when the phone takes its time back, and reports progress and the last problem in words.
- Its API to the apps is a few calls (start, sign-in state, page address, pair, send this list, status), small
  enough for `gomobile`'s types.

### The Android app (Kotlin)

- One activity: the first-run screens, then the full-screen web view on the core's address. The phone's Back
  goes back in the page.
- Share: the page calls the app (a JavaScript bridge, `window.HomePixApp.share(id)`); the app has the core
  fetch the file and opens Android's share menu (`ACTION_SEND` through a `FileProvider`).
- The camera for the QR: Google's code scanner (no camera permission needed).
- Photos: everything in `DCIM` that the gallery lists, as the old app did (`MediaStore`, `RELATIVE_PATH LIKE
  'DCIM/%'`), the place sent as `Camera/IMG_1.jpg`.
- Background: WorkManager, a job when the gallery changes (content trigger) and every few hours, on an
  unmetered network unless mobile data is turned on, not on low battery. Ported from `Sending.kt`'s scheduling.
- Asks for photo access after pairing, saying why in one line.

### The iPhone app (Swift)

- The same screens, `WKWebView` on the core's address; the camera through `AVFoundation` for the QR.
- Share: the same bridge (a `WKScriptMessageHandler`), opening iPhone's share sheet
  (`UIActivityViewController`) on the fetched file.
- Photos: the whole photo library (`PhotoKit`), each original exported to a temporary file for the core; the
  place sent as `<year>/<original file name>`. Full access asked for; with limited access, only the chosen ones.
  **Photos kept only in iCloud are skipped** (the owner, "Skip them": no downloading from iCloud); the app's
  screen says how many weren't sent for that reason.
- Background: `BGProcessingTask` (needs network) and `BGAppRefreshTask`, plus sending whenever the app is open.
- Installed from Xcode on the owner's Mac with a free account; the build steps written in the app's README.

### On the computer

- `POST /api/phone/pair` (the code, over the tailnet): the code must be one shown in the last 10 minutes and not
  used; the phone's login and device come from the helper (`WhoIs`), as ADR 0021 requires; it calls
  `phones.pair` with the device's name, and answers the token once.
- **Use on your phone** (the computer only): today it signs homepix into Tailscale and shows two codes (get
  Tailscale, open the page). It becomes: (1) a code to get the HomePix app (the releases page; on iPhone, a line
  that the app is installed from the Mac for now); (2) the pairing code, made fresh when shown, with "Scan this
  with the HomePix app". The page says when the phone is paired, with its name.
- **New import automation** starts with "Where do new photos come from? A phone / A folder on this computer"
  (the owner chose this for part 2); "A phone" goes to Use on your phone.
- **The page's Share** (viewer menu): in the app, it calls the app's bridge; in a phone's browser, the Web
  Share API with the file, where the browser can share files; hidden where neither works (so a computer's
  browser without file sharing doesn't show it).
- A phone's import keeps its place in Settings (Imports): its name, what it sent and when, Pause, Remove
  (Remove unpairs: the token stops working).

### First run (both phones)

```
HomePix
  Sign in with Tailscale          ← opens the sign-in page; back in the app when done
  Scan the code on your computer  ← "On your computer, open HomePix → ☰ → Use on your phone"
  Send new photos to HomePix?     ← photo access; Wi-Fi only (mobile data can be turned on later)
→ the library
```

The app's own settings (☰ in the page can't reach them) live on one screen opened from the app: sending on or
off, mobile data, what was sent last and any problem in words, sign out.

## Done when

1. On an Android phone with nothing but the APK installed, the three setup steps end on the library, with no
   address or code typed.
2. A photo taken on that phone appears in the library on the computer within a few minutes on Wi-Fi, in the
   phone's import, without opening the app.
3. Sending survives being stopped halfway (airplane mode, the phone restarting) and resumes without sending
   bytes twice; a file already in the library isn't sent.
4. The same on an iPhone installed from Xcode with a free account, with the iOS background limits: sent at
   once when the app is open, otherwise when iOS allows.
5. In the app, a photo's Share opens the phone's share menu with the original; Delete takes it out of the
   library (undoable) and leaves the phone's copy, which isn't sent again.
6. Nothing the app does changes or deletes a photo on the phone; mobile data isn't used unless turned on.
7. The pairing code works once, for 10 minutes; another device on the tailnet without a token can't send
   (ADR 0021's tests still pass).
8. The core's tests run on Linux in CI (sending against a fake computer, the page's forwarding, pairing); the
   Android app builds in CI; so does the iPhone app (an unsigned .ipa, which Sideloadly signs and installs).

## Calls made in writing this (not yet the owner's)

- **Same Tailscale account as the computer.** The app's sign-in screen says so; if the computer named in the
  code can't be reached after sign-in, the app says "Sign in with the account your computer uses" and offers
  to sign out. (Sharing a computer with another account is Tailscale's own feature, not set up by HomePix.)
- **The phone's name** is the phone's own (Android's device name; on iPhone, which only gives "iPhone", the
  model, "iPhone 15"). It names the import and its library folder, and can be changed in Settings on the
  computer like any import's name.
- **The browser way stays possible:** nothing on the computer stops a phone with the Tailscale app from opening
  the page in its browser, but Use on your phone shows only the app's way, so there's one way to follow.
- **The page's Back** inside the app: the phone's Back button (Android) and a swipe from the edge (iPhone) go
  back in the page; at the library they leave the app (Android).

## Left to the builder

- How the core's state and the sent-list are laid out; batch and chunk sizes (start from `Sending.kt`'s).
- Whether `packages/tailnet` is split so the core can import its pieces, or the core has its own small copy.
- The exact `gomobile` API shape and the app's minimum Android and iOS versions.
- How the app is signed for Android releases (a key kept outside the repo) and how the release is built.
