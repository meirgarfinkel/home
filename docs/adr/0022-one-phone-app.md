# 0022. One HomePix app on the phone: Tailscale inside, the page inside, a Go core

- Status: accepted
- Date: 2026-12-03

## Context

ADR 0012 had every phone use the library in its browser, with the Tailscale app installed, and a small Android
app that only sent photos. The owner wants "the most simple setup for any user to use with their phone and to
be able to view all their server photos from their phone", on Android and, on a free Apple developer account
for now, iPhone. The design is `docs/superpowers/specs/2026-12-03-homepix-phone-app-design.md`.

## Decision

- **One HomePix app** per phone. Setup: install, Sign in with Tailscale in the app, scan the pairing code on
  the computer's Use on your phone. It shows the HomePix page itself (so page changes reach it without a new
  app), with Share through the phone's own share menu, and sends everything in the photo library to the
  phone's own import in the background (Wi-Fi only unless mobile data is turned on; iCloud-only iPhone photos
  skipped).
- **A shared Go core** (`apps/homepix/phone/core`, built by `gomobile`): `tsnet` (the phone is its own tailnet
  device, `homepix-<phone name>`), a localhost forwarder for the page, pairing, sending over ADR 0021's routes,
  fetching an original for Share. **Two thin apps** (Kotlin, Swift) do the screens, the QR camera, listing
  photos and background time.
- **Pairing** (PIX-9.14): a one-time code in a QR, sent back by the app as a Bearer token from its own tailnet
  device.

## Alternatives

- The same core in Capacitor: the screen is the web page anyway; photos and background work stay native.
- Fully native, the old `Sending.kt` ported and a Swift copy written: two senders to keep alike.
- Sending the old app's way (straight over the home network, mDNS, its own TLS key): needs a listener on the
  home network (ADR 0011), only works at home, brings back what ADR 0012 dropped.
- React Native or Flutter: a second way of making screens. A home-screen web app: no background sending.

## Consequences

- Use on your phone no longer shows the Tailscale app's QR or the address; a phone's browser with the Tailscale
  app still works, it just isn't the way shown.
- The phone app is released on its own: a signed APK (releases page), and on iPhone, built from Xcode on a Mac.
- The page gets a JavaScript bridge to the app (`window.HomePixApp.share(id)`).
