# 0012. homepix on phones: the browser shows the library, a small Android app only sends

- Status: superseded in part by ADR 0022 (one app with the page and Tailscale inside, for Android and iPhone)
- Date: 2026-11-27

## Context

The old Android app (Kotlin, about 3,900 lines, phone app 0.9) did two jobs: it **sent** new photos to the
computer over the home network after QR pairing, and it **showed the phone's own photos** with the library's
people and search (a library file sent back to the phone, MobileCLIP's text model run on the phone).

With the tailnet (ADR 0011) the phone's browser reaches the whole library from anywhere. A web page can't read
the phone's photos in the background (on Android or iPhone), so automatic upload still needs a native app.
There is no iPhone app; one would need Swift, a paid Apple developer account and App Store review, and iOS
limits background work.

## Options

1. Keep the Android app as it is (sender and viewer), ported to the tailnet.
2. **The browser shows the library; a small native Android app only sends.**
3. Browser only: upload by hand from the phone's browser, nothing automatic.

## Decision

Option 2.

- **Every phone** (Android and iPhone) uses the library through the browser, installed to the home screen.
- **Android:** a small native app that only sends new photos and videos to
  `https://homepix.<tailnet>.ts.net`, ported from the old `Sending.kt` (WorkManager, small batches, background
  priority, quick fingerprint first so nothing is sent twice, uploads that resume). Wi-Fi only by default.
- **Dropped from the Android app:** the viewer of the phone's own photos, the on-phone search model, the
  library file sent back to the phone, and QR pairing with its own TLS key and mDNS (the tailnet replaces them).
- **iPhone:** no native app for now. Photos come in through an import automation's Import from folder, filled
  by another app (iCloud for Windows, icloudpd). A native iPhone sender is decided later, once real users ask
  for it.

## Consequences

- About three quarters of the Kotlin code goes; the old requirements' sections 10–11 shrink to a sender
  section in homepix's requirements.
- Photos taken away from home can be sent from away (the old "Later" item), if the owner allows mobile data.
- Photos still only on the phone aren't seen in homepix until they're sent.
- The Android app is a fourth thing to build and release: a signed APK, released on its own.
