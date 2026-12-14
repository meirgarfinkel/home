# 0029. The HomeDocs phone app: its own app, sharing HomePix's core and Android parts

## Status
Accepted (2026-12-10).

## Context
The owner wants HomeDocs on the phone "just like homepix": no separate Tailscale install, and HomePix and HomeDocs
each working alone and both at once. They chose a separate app over one app for both, knowing it makes the phone
two Tailscale devices. They don't want duplicate code.

## Decision
- **A separate HomeDocs Android app** (`apps/homedocs/phone/android`, `app.homedocs`, 0.1), signed with HomePix's
  release key. Its first run: sign in with Tailscale, scan the code on the computer (HomeDocs → ☰ → Use on your
  phone), then the HomeDocs page itself in a web view. The page's file buttons open the phone's file picker, so
  documents are added from the phone.
- **One phone core for both** (`apps/homepix/phone/core`, Go). It gained `NewDocs` and `Connect`; HomeDocs' app binds
  it with its own Java package (`app.homedocs`, `build-core.sh`). Each app is its own tailnet device
  (`homepix-<phone>`, `homedocs-<phone>`) with its own state, so neither depends on the other. Two embedded
  Tailscale clients cost little: each is idle without traffic (a keep-alive now and then), and neither runs in the
  background except HomePix's sending.
- **No pairing for HomeDocs**: its code is `homedocs://connect?host=<tailnet name>`. `Connect` checks HomeDocs
  answers `/api/status` there over Tailscale and remembers the computer. Who's asking is Tailscale's to say
  (ADR 0017); HomeDocs takes nothing from a phone but documents.
- **Shared Android parts** in `apps/phone-shell/android` (an Android library, AGPL: app code, so not in
  `packages/`, ADR 0016): giving the core the network (`Net`), the page in a web view (`WebPage`, with the file
  picker), the design system's colours (`HomeTheme`) and native controls (`PaperTheme`, ADR 0037), and the first run's
  screen (`SetupColumn`). Both apps include
  it from their Gradle settings. HomePix's app now uses it.

## Consequences
- The core keeps its HomePix name (`homepixcore`, module `home/phonecore`) to avoid moving the iPhone app's build;
  HomeDocs calls `Homepixcore.newDocs`. Moving the core to a neutral folder is a later rename, not a redesign.
- Each app's .aar carries the whole core (sending included), about 75 MB per debug APK for two ABIs.
- The iPhone HomeDocs app is not built yet; it would reuse the core the same way.
- CI builds and tests both Android apps (`phone-android.yml`, a matrix).
