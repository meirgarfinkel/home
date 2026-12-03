# HomePix Phone App (part 2) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** One HomePix app for Android and iPhone: Tailscale inside, set up in three steps (install, sign in,
scan), showing the library (the HomePix page) with Share, and sending everything in the phone's photo library to
its own import in the background.

**Architecture:** A Go core (`apps/homepix/phone/core`, package `homepixcore`, built by `gomobile bind` into an
Android `.aar` and an iOS `.xcframework`) runs `tsnet`, serves the page to the app's web view through a
localhost forwarder that rewrites `Host`/`Origin`, pairs with the computer, sends files over ADR 0021's routes,
and fetches originals for Share. Two thin apps (Kotlin, Swift) do the first-run screens, the web view, the QR
camera, listing photos, Share and background scheduling. On the computer: a one-time pairing code and
`POST /api/phone/pair`, the new Use on your phone page, a phone choice in New import automation, and Share in
the viewer.

**Tech Stack:** Go 1.27 (`tailscale.com/tsnet`, `golang.org/x/mobile`, `modernc.org/sqlite`); Kotlin (Android
SDK 35, min 30, WorkManager, Play services code scanner); Swift (iOS 17, PhotoKit, BackgroundTasks, AVFoundation,
WKWebView); Python/FastAPI and React for the computer side; pytest, Vitest, Playwright, `go test`, JUnit.

**Spec:** `docs/superpowers/specs/2026-12-03-homepix-phone-app-design.md` (approved 2026-12-03). ADR 0021 for
the two sending routes; ADR 0017 and `packages/tailnet` for `tsnet` use; the old app
(`~/dev/homepix/android`, read only, never changed) for `Sending.kt`'s scheduling and DCIM listing.

## Global Constraints

- Never exposed to the public internet: the core listens only on `127.0.0.1`; no Funnel; no listener on the
  home network (ADR 0011).
- The apps never change or delete a photo on the phone (spec anti-goal). Photos only read.
- Sending only on an unmetered network unless the person turns on mobile data; never on low battery (Android).
- iPhone photos whose original is only in iCloud are skipped (never downloaded); the count is shown.
- Everything already on the phone is sent the first time; what the library has is skipped by `have`.
- Licences: `apps/homepix/phone/**` is AGPL-3.0 (SPDX header in every source file). Never copy app code into
  `packages/`. The old repo's files are read, never changed; no shell copies out of it (the guard hook).
- Visual checks use synthetic images only; never the owner's photos (CLAUDE.md).
- No hover tooltips; every control's words visible.
- Words on screens follow the spec: "Sign in with Tailscale", "Scan the code on your computer", "Send new
  photos to HomePix?", "Scan this with the HomePix app", "A phone / A folder on this computer", "Share".
- iPhone code is written here and built by the owner on their Mac (Xcode, free account); tasks that need the Mac
  end at "hand to the owner" with exact steps.

## Review Focus

1. The forwarder as a way in: a request to the core's port without the per-run path secret, or from another app
   on the phone, gets 404 and reaches nothing; the forwarder never forwards to any host but the paired
   computer's. Test in Task 6.
2. Pairing code misuse: a code used twice, after 10 minutes, from the owner's own browser (no tailnet identity),
   or a made-up one: 403, no phone made. Test in Task 1.
3. Sending interrupted at every point (mid-chunk, between `have` and `PUT`, the app killed): the next run
   resumes from the computer's `received` and never re-reads a file whose size and time didn't change. Test in
   Task 7.
4. A phone file that changes or disappears between listing and sending (edited, deleted by the person): skipped
   for this run, no error loop, nothing half-sent counted as sent. Test in Task 7.
5. The page in the app doing a state-changing request (Delete): it passes the gatekeeper's Origin check through
   the forwarder, while a page on another origin still can't. Test in Task 6.

---

## Slice 1: the computer side

### Task 1: One-time pairing codes and `POST /api/phone/pair`

**Files:**
- Modify: `apps/homepix/server/homepix_server/phones.py`, `apps/homepix/server/homepix_server/phone_api.py`,
  `apps/homepix/server/homepix_server/app.py`
- Test: `apps/homepix/server/tests/test_phone_api.py`, `apps/homepix/server/tests/test_phones.py`

**Interfaces:**
- Produces: `phones.Codes` (in memory, per server run): `new() -> str` (`secrets.token_urlsafe(16)`,
  valid 10 minutes, replaces the previous one), `take(code) -> bool` (true once, if
  current and unexpired). `POST /api/phone/pair` with `Authorization: Bearer <code>` from a tailnet visitor:
  `{"token": str, "phoneId": int, "name": str}`; else 403 "That code isn't valid any more. Show a new one on
  your computer." The phone's name: the device name from the visitor, with a leading `homepix-` removed.
- `GET /api/phone/pair-code` (owner only): `{"code": str, "host": str, "expires": float}`; `GET /api/qr?for=pair`
  (owner only): the QR of `homepix://pair?host=<host>&code=<code>` for the current code.
- `GET /api/phone/paired?since=<float>` (owner only): `{"name": str} | null`, the newest phone paired after
  `since` (the page says when the phone is paired).

- [ ] **Step 1: Failing tests**: `test_a_code_pairs_once` (code from `pair-code`, tailnet visitor `VISITOR`
  device `homepix-pixel`: 200 with a token; same code again: 403); `test_a_code_expires` (monkeypatch time +601
  s: 403); `test_a_new_code_replaces_the_old`; `test_the_owner_cant_pair_itself` (owner headers, valid code:
  403); `test_a_made_up_code_is_refused`; `test_pairing_names_the_phone_after_its_device` (`phones` row name
  "pixel", its import into `<library>/pixel`); `test_the_token_sends` (the returned token works with
  `PhoneClient.have`); `test_paired_says_when` (`paired?since=` before: `{"name": "pixel"}`; after: null);
  `test_pair_code_is_the_owners_only` (tailnet: 403).
- [ ] **Step 2: Run** `uv run pytest -q apps/homepix/server/tests/test_phone_api.py`. Expected: new tests FAIL
  (404).
- [ ] **Step 3: Implement.** `/api/phone/pair` is under `/api/phone/`, so the gatekeeper's `token_paths` already
  lets the Bearer request skip the Origin check. `Codes` lives on the app's state, made in `create_app`.
- [ ] **Step 4: Run** `uv run pytest -q && uv run ruff check .`. Expected: all pass.
- [ ] **Step 5: Commit** `homepix: pairing a phone with a one-time code`.

### Task 2: Use on your phone shows the app's way

**Files:**
- Modify: `apps/homepix/web/src/Phone.tsx`, `apps/homepix/web/src/api.ts`, `apps/homepix/web/src/app.css`
  (only if needed); `apps/homepix/server/homepix_server/app.py` (`TAILSCALE_DOWNLOAD` → `APP_DOWNLOAD`, the
  GitHub releases page of this repo)
- Test: `apps/homepix/web/test/phone.test.tsx`, `apps/homepix/web/e2e/` (the existing phone page spec, if any)

**Interfaces:**
- Consumes: Task 1's `pair-code`, `qr?for=pair`, `paired`.
- Produces: the ready state shows two steps: "1. Get the HomePix app" (QR `/api/qr?for=app`; "On iPhone, the app
  is installed from a Mac for now.") and "2. Scan this with the HomePix app" (QR `/api/qr?for=pair`, refreshed
  every 9 minutes and whenever paired); once `paired` answers, "Paired with {name}. Its photos will arrive in
  your library." The Tailscale-app QR and the address QR go.

- [ ] **Step 1: Failing tests** in `phone.test.tsx`: the two step headings in order; the pair QR's `src`
  changes after a mocked new code; "Paired with pixel." shown when `paired` answers; no "Install Tailscale".
- [ ] **Step 2: Run** `pnpm --filter @home/homepix-web exec vitest run test/phone.test.tsx`. Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** `pnpm --filter @home/homepix-web test && uv run pytest -q`. Expected: all pass.
- [ ] **Step 5: Commit** `homepix: Use on your phone shows the app and the pairing code`.

### Task 3: New import automation starts with "A phone / A folder on this computer"

**Files:**
- Modify: `apps/homepix/web/src/settings/ImportForm.tsx`, `apps/homepix/web/src/settings/Imports.tsx`
- Test: `apps/homepix/web/test/imports.test.tsx`

**Interfaces:**
- Produces: a new automation's dialog opens on one question, "Where do new photos come from?", with two big
  choices, "A phone" and "A folder on this computer". A folder: today's steps. A phone: the dialog closes and the
  page goes to `/phone` (Use on your phone). Editing an existing one skips the question.

- [ ] **Step 1: Failing tests**: the question and its two choices; "A folder on this computer" shows "1. Name";
  "A phone" navigates to `/phone`; Edit opens straight on the steps.
- [ ] **Step 2: Run** `pnpm --filter @home/homepix-web exec vitest run test/imports.test.tsx`. Expected: FAIL.
- [ ] **Step 3: Implement.** (Existing tests that open the form click "A folder on this computer" first.)
- [ ] **Step 4: Run** `pnpm --filter @home/homepix-web test`, then
  `E2E_SKIP_BUILD=1 pnpm --filter @home/homepix-web exec playwright test --project=e2e --project=changes`.
  Expected: all pass.
- [ ] **Step 5: Commit** `homepix: a new import automation asks phone or folder first`.

### Task 4: Share in the viewer

**Files:**
- Create: `apps/homepix/web/src/viewer/share.ts`
- Modify: `apps/homepix/web/src/viewer/ViewerChrome.tsx`
- Test: `apps/homepix/web/test/share.test.ts`, `apps/homepix/web/test/viewer.test.tsx`

**Interfaces:**
- Produces: `canShare(): boolean` (the app's bridge `window.HomePixApp?.share` exists, or
  `navigator.canShare?.({files: [new File([], "x.jpg", {type: "image/jpeg"})]})`); `share(item: {id: number;
  name: string; type: string}): Promise<void>`: with the bridge, `window.HomePixApp.share(String(id))`; else
  fetch `/media/<id>/download` into a `File` and `navigator.share({files: [file]})`; a user cancel
  (`AbortError`) is quiet; other failures say "Couldn't share this photo." The viewer menu gets "Share" first,
  only when `canShare()`.
- The bridge's contract (the apps implement it): `window.HomePixApp = { share(id: string): void }`, injected
  before the page loads.

- [ ] **Step 1: Failing tests**: `share.test.ts`: with a fake bridge, `share` calls it with "7" and fetches
  nothing; with `navigator.share`/`canShare` stubbed, it fetches the download and shares a File named as the
  item; an AbortError resolves quietly; neither: `canShare()` false. `viewer.test.tsx`: "Share" in the menu with
  the bridge, absent without either.
- [ ] **Step 2: Run** `pnpm --filter @home/homepix-web exec vitest run test/share.test.ts`. Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** `pnpm --filter @home/homepix-web test && pnpm --filter @home/homepix-web exec tsc --noEmit -p .`.
  Expected: pass.
- [ ] **Step 5: Commit** `homepix: Share in the viewer (the phone's share menu)`; docs: REQUIREMENTS (pairing,
  Share), ARCHITECTURE (pairing route), GLOSSARY ("pairing code"), ADR 0012 marked superseded in part by a new
  ADR 0022 "One HomePix app on the phone: Tailscale inside, the page inside, a Go core" (the spec's Approaches).

**Slice 1 ends:** the owner checks Use on your phone and the import dialog on the computer; merge with
`merge-approved`. The pairing route is ready for the core.

---

## Slice 2: the Go core

### Task 5: The core's module, pairing client and its `gomobile` surface

**Files:**
- Create: `apps/homepix/phone/core/go.mod` (module `github.com/meirgarfinkel/home/apps/homepix/phone/core`),
  `core.go`, `pair.go`, `pair_test.go`, `README.md`; root `mise.toml` unchanged (Go comes from it)
- Modify: `.github/workflows/homepix.yml` (a `phone-core` job: `go test ./... && go vet ./...` in
  `apps/homepix/phone/core`), `docs/ARCHITECTURE.md` (the core)

**Interfaces:**
- Produces (package `homepixcore`, only `gomobile`-friendly types: string, bool, int64, []byte, error, and
  interfaces):
  - `type Core struct` with `func New(stateDir, deviceName string) *Core`;
  - `func (c *Core) Start() error` (brings `tsnet` up, host name `homepix-<deviceName>` cleaned to
    `[a-z0-9-]`), `func (c *Core) Stop()`;
  - `func (c *Core) SignIn() string` (`"in"`, or the sign-in URL to open, or `""` while starting);
    `func (c *Core) SignOut() error`;
  - `func (c *Core) Pair(qr string) (string, error)` (parses `homepix://pair?host=&code=`, calls
    `POST https://<host>/api/phone/pair` with `Bearer <code>`, saves `{host, token, name}` to
    `<stateDir>/paired.json` (0600), returns the phone's name); errors in words ("That code isn't valid any
    more. Show a new one on your computer.", "This phone isn't signed in to the same Tailscale as your computer.");
  - `func (c *Core) Paired() bool`.
- Internal seam for tests: an `http.RoundTripper`/`Dial` field set by `New` to `tsnet`'s and by tests to plain
  `httptest` servers.

- [ ] **Step 1: Failing tests** `pair_test.go`: a fake computer (`httptest.NewTLSServer` with the dial seam)
  checks the Bearer code and answers a token: `Pair` saves `paired.json` with mode 0600 and `Paired()` is true;
  403 gives the "isn't valid any more" error and saves nothing; a QR that isn't `homepix://pair` with both
  fields errors "That isn't a HomePix code."; host name cleaning (`"Meir's Pixel 8"` → `homepix-meirs-pixel-8`).
- [ ] **Step 2: Run** `cd apps/homepix/phone/core && go test ./...`. Expected: FAIL (no package).
- [ ] **Step 3: Implement.** `tsnet.Server{Hostname, Dir: stateDir/tailscale, Ephemeral: false}`; `SignIn`
  reads `LocalClient().StatusWithoutPeers` (`NeedsLogin` → `AuthURL`). Android interface listing: export
  `SetInterfaces(list string)` that feeds `netmon.RegisterInterfaceGetter` from a JSON list the app gives
  (Android 11+ blocks Go's own listing); a no-op on iOS and in tests.
- [ ] **Step 4: Run** `go test ./... && go vet ./...`. Expected: pass.
- [ ] **Step 5: Commit** `homepix phone: the core (Tailscale, pairing)`.

### Task 6: The page's forwarder

**Files:**
- Create: `apps/homepix/phone/core/page.go`, `page_test.go`

**Interfaces:**
- Produces: `func (c *Core) PageAddress() (string, error)`: starts (once) an HTTP server on `127.0.0.1:0` and
  returns `http://127.0.0.1:<port>/<secret>/`; it serves only paths under `/<secret>/`, strips the prefix,
  forwards to `https://<paired host>` over the dial seam, sets `Host` and, when present, `Origin` to the
  computer's, removes `Authorization` and any `Tailscale-*`/`X-Home-*` headers from the web view, streams bodies
  both ways (no buffering; `Range` passes through), and rewrites `Location` headers pointing at the computer back
  under the prefix. Cookies aren't used by the page.

- [ ] **Step 1: Failing tests**: a request without the secret → 404 and the fake computer sees nothing; with it,
  `GET /<s>/api/me` reaches `/api/me` with `Host` the computer's; a `POST` with `Origin: http://127.0.0.1:<port>`
  arrives with `Origin: https://<host>`; an incoming `Authorization` header doesn't reach the computer; a
  `Range: bytes=0-9` request returns 206 and 10 bytes; a 50 MB response streams with the forwarder's memory not
  growing past a few MB (read through, checking `runtime.MemStats` loosely); a `Location: https://<host>/x` comes
  back as `/<s>/x`.
- [ ] **Step 2: Run** `go test ./...`. Expected: FAIL.
- [ ] **Step 3: Implement** with `httputil.ReverseProxy` (`Rewrite`, `FlushInterval: -1`).
- [ ] **Step 4: Run** `go test ./... && go vet ./...`. Expected: pass.
- [ ] **Step 5: Commit** `homepix phone: the page's forwarder`.

### Task 7: Sending

**Files:**
- Create: `apps/homepix/phone/core/send.go`, `sent.go` (the sent-list, SQLite), `fingerprint.go`,
  `send_test.go`, `fingerprint_test.go`

**Interfaces:**
- Consumes: ADR 0021's routes as `tests/phone_client.py` uses them (`have` body `{"files": [{sha256,
  fingerprint, size, path, time}]}` → `{"want": [{sha256, received}]}`; `PUT /api/phone/file/<sha>?path=&time=`
  with `Content-Range`, answer `{"received": n}`; 409 answers the received count; 507 means stop).
- Produces:
  - `type Files interface { Read(key string, offset int64, size int64) ([]byte, error) }` (the app's reader:
    Android content URIs, iOS exported temp files);
  - `func (c *Core) Send(list string, files Files) error`: `list` is JSON `[{key, path, size, time}]` (time in
    seconds); for each entry not in the sent-list with the same `size` and `time`, reads it to compute the quick
    fingerprint (the same as `media/fingerprint.py` `quick_hash`: SHA-1 of the size's decimal string, the first
    64 KiB, and when size > 128 KiB the last 64 KiB) and SHA-256; asks `have` in batches of 20; sends wanted
    files in 4 MiB chunks from `received`; marks each file sent (path, size, time, sha) once the computer
    answers `received == size` or doesn't want it; returns `nil` when done, an error in words otherwise;
  - `func (c *Core) StopSending()` (the current chunk finishes, then `Send` returns);
  - `func (c *Core) Status() string`: JSON `{"sending": bool, "done": n, "left": n, "lastSent": time,
    "problem": str}`.

- [ ] **Step 1: Failing tests** against a fake computer keeping files in memory: `fingerprint_test.go` checks
  `quickHash` against values computed by `homepix_server.media.fingerprint.quick_hash` for a 100 KB and a
  300 KB synthetic file (the expected hex strings written into the test); `send_test.go`:
  `TestSendsWhatsWanted` (3 files, computer wants 2: exactly those arrive, whole); `TestResumesFromReceived`
  (computer says `received: 5 MiB` of 9: only the rest is read and sent); `TestStopsAndResumes` (`StopSending`
  after the first chunk; a second `Send` finishes without re-sending chunk 1);
  `TestUnchangedFilesArentReadAgain` (second run with the same list: the `Files` fake records zero reads);
  `TestAChangedFileIsSentAgain` (size or time changed: read and asked again); `TestAVanishedFileIsSkipped`
  (`Read` errors: the others are sent, it isn't marked sent, `Status().problem` empty);
  `TestDiskFullStops` (507: `Send` returns "Your computer's disk is full." and marks nothing);
  `TestBatchesOf20` (45 files: three `have` calls).
- [ ] **Step 2: Run** `go test ./...`. Expected: FAIL.
- [ ] **Step 3: Implement.** The sent-list: `modernc.org/sqlite` (pure Go, so `gomobile` needs no C), one table
  `sent(path PRIMARY KEY, size, time, sha256)` in `<stateDir>/sent.db`.
- [ ] **Step 4: Run** `go test ./... && go vet ./...`. Expected: pass.
- [ ] **Step 5: Commit** `homepix phone: sending (ask first, chunks, resume, remembered)`.

### Task 8: Fetching an original for Share, and an end-to-end check against the real server

**Files:**
- Create: `apps/homepix/phone/core/share.go`, `share_test.go`,
  `apps/homepix/server/tests/test_phone_core_e2e.py`

**Interfaces:**
- Produces: `func (c *Core) Fetch(itemID string, dir string) (string, error)`: GETs `/media/<id>/download`,
  writes it to `dir/<the name from Content-Disposition>` (any old file in `dir` removed first), returns
  `{"path": ..., "type": ...}` JSON.
- The e2e test (skipped when `go` isn't on PATH): builds a test-only Go program
  (`apps/homepix/phone/core/cmd/coretest`) that uses the core with the
  dial seam pointed at a running `uvicorn` homepix on localhost (helper headers faked as the existing e2e does),
  pairs with a real code, sends two synthetic photos, and the test asserts they're in the phone's import folder
  and then in the library.

- [ ] **Step 1: Failing tests**: `share_test.go` (the file lands with the server's name and bytes; a second
  fetch removes the first); `test_phone_core_e2e.py` as above.
- [ ] **Step 2: Run** `go test ./...` and `uv run pytest -q apps/homepix/server/tests/test_phone_core_e2e.py`.
  Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** `go test ./... && uv run pytest -q`. Expected: pass.
- [ ] **Step 5: Commit** `homepix phone: Share's fetch; the core against the real server`.

**Slice 2 ends:** final review of the core; merge (the owner has nothing to see yet; say so and merge on their
OK).

---

## Slice 3: Android

### Task 9: Toolchain and the `.aar`

**Files:**
- Modify: `mise.toml` (`java = "temurin-17"`), `CLAUDE.md` (Running and testing: the Android build), 
  `.github/workflows/` (new `phone-android.yml`: setup-java 17, Android SDK via `android-actions/setup-android`,
  NDK, `gomobile bind`, `./gradlew test assembleDebug`, uploads the debug APK)
- Create: `apps/homepix/phone/android/build-core.sh` (`gomobile bind -target android -androidapi 30 -o
  app/libs/homepixcore.aar ../core`)

- [ ] **Step 1:** Install locally: JDK via mise; Android command-line tools into `~/.cache/android-sdk`
  (`ANDROID_HOME` in `mise.toml`'s `[env]`), `platforms;android-35`, `build-tools;35.0.0`, `ndk;27.*`;
  `go install golang.org/x/mobile/cmd/gomobile@latest && gomobile init`.
- [ ] **Step 2: Run** `apps/homepix/phone/android/build-core.sh`. Expected: `app/libs/homepixcore.aar` exists
  (git-ignored).
- [ ] **Step 3: Commit** `homepix phone: Android toolchain and the core's .aar`.

### Task 10: The Android app: first run, the page, Share

**Files:**
- Create: `apps/homepix/phone/android/` Gradle project (`settings.gradle.kts`, `build.gradle.kts`,
  `app/build.gradle.kts`: `applicationId "app.homepix"`, min 30, target 35, Compose for the first-run screens),
  `app/src/main/java/app/homepix/MainActivity.kt`, `Setup.kt` (the three screens), `Page.kt` (the web view, the
  `HomePixApp` bridge, Back), `CoreHolder.kt` (one `Core` per process, `stateDir = filesDir/core`), the launcher
  icon from `apps/homepix/web/src/assets/homepix-icon.svg` (unchanged), `res/xml/file_paths.xml`
- Test: `app/src/test/java/app/homepix/SetupTest.kt` (JVM unit tests of the screen-state logic)

**Interfaces:**
- Consumes: the core's `Start`, `SignIn`, `Pair`, `Paired`, `PageAddress`, `Fetch`, `SetInterfaces`.
- Produces: `SetupState` (`Starting`, `SignIn(url)`, `Scan`, `AskPhotos`, `Library`) chosen by a pure function
  `setupState(signIn: String, paired: Boolean, askedPhotos: Boolean)`; the sign-in opens a Custom Tab; Scan uses
  `GmsBarcodeScanning` (QR only); after Library, Back in the page goes back, at the top leaves the app; Share:
  the bridge calls `Fetch` into `cacheDir/share`, then `ACTION_SEND` with a `FileProvider` URI.

- [ ] **Step 1: Failing tests** `SetupTest`: each combination gives the right state (`""` → Starting; URL →
  SignIn; `"in"` + not paired → Scan; paired + not asked → AskPhotos; paired + asked → Library).
- [ ] **Step 2: Run** `cd apps/homepix/phone/android && ./gradlew test`. Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** `./gradlew test assembleDebug`. Expected: pass; the APK builds.
- [ ] **Step 5: Commit** `homepix phone: the Android app (setup, the library, Share)`.

### Task 11: Android sending in the background

**Files:**
- Create: `app/src/main/java/app/homepix/Photos.kt` (MediaStore listing of `DCIM/` images and videos, finished
  writing, no hidden parts; place = `relativePath.removePrefix("DCIM/") + name`, the old app's `placeOf`
  including the SD-card prefix), `Sending.kt` (WorkManager: a content-URI-triggered one-time job and a periodic
  one every 6 hours; constraints unmetered unless "mobile data" is on, battery not low; runs `Core.Send` with a
  `Files` that reads content URIs by offset), `AppSettings.kt` (the one screen: sending on/off, mobile data,
  last sent and the problem in words, sign out)
- Test: `app/src/test/java/app/homepix/PhotosTest.kt`, `SendingTest.kt`

**Interfaces:**
- Consumes: `Core.Send`, `StopSending` (from the worker's `onStopped`), `Status`.
- Produces: `placeOf(volume, relativePath, name)`; `constraintsFor(mobileData: Boolean)`.

- [ ] **Step 1: Failing tests**: `placeOf` cases from the old `SendingTest.kt` (`Camera/IMG_1.jpg`, the SD card
  prefix); hidden files and folders left out; `constraintsFor(false)` is `UNMETERED` + battery not low,
  `constraintsFor(true)` is `CONNECTED`.
- [ ] **Step 2: Run** `./gradlew test`. Expected: FAIL.
- [ ] **Step 3: Implement.** Photo access asked on the AskPhotos screen (`READ_MEDIA_IMAGES`,
  `READ_MEDIA_VIDEO`; `READ_EXTERNAL_STORAGE` below 33), one line saying why.
- [ ] **Step 4: Run** `./gradlew test assembleDebug`. Expected: pass.
- [ ] **Step 5: Commit** `homepix phone: Android sends in the background`; docs: REQUIREMENTS (the phone app's
  section from old sections 10–11, as shrunk), TODO, SESSION-LOG.

**Slice 3 ends:** the owner installs the debug APK on their Android phone (the CI artifact or `adb install`):
done-when points 1, 2, 3, 5, 6 checked by the owner with real use (Claude never looks at the photos). Merge on
their OK.

---

## Slice 4: iPhone

### Task 12: The `.xcframework` and the iPhone app

**Files:**
- Create: `apps/homepix/phone/ios/build-core.sh` (`gomobile bind -target ios,iossimulator -o
  HomePix/Frameworks/Homepixcore.xcframework ../core`), `apps/homepix/phone/ios/HomePix.xcodeproj` (generated
  from `project.yml` with XcodeGen so the project is text: `brew install xcodegen` on the Mac),
  `HomePix/HomePixApp.swift`, `Setup.swift`, `PageView.swift` (`WKWebView`, `HomePixApp` bridge through a
  `WKScriptMessageHandler` plus an injected `window.HomePixApp.share`), `Scanner.swift` (`AVCaptureMetadataOutput`
  QR), `Photos.swift` (PhotoKit: all assets, originals with `PHAssetResourceManager` to `tmp/`,
  `isNetworkAccessAllowed = false` so iCloud-only ones fail fast and are counted as skipped; place =
  `<year>/<originalFilename>`), `Sending.swift` (`BGProcessingTask` `app.homepix.send` with
  `requiresNetworkConnectivity`, `BGAppRefreshTask`, and a run on every foreground), `AppSettings.swift`,
  `README.md` (the Mac steps). The phone's name given to the core: the model
  ("iPhone 15", from `utsname` mapped to a name), as the spec says
- Test: `HomePixTests/SetupTests.swift` (the same state table as Android), `PhotosTests.swift` (the place)

- [ ] **Step 1:** Write the tests and code here (no Mac in this session; Swift isn't compiled here).
- [ ] **Step 2: Hand to the owner** with the README's steps: on the Mac, install Go and gomobile, run
  `build-core.sh`, `xcodegen`, open the project, sign with the free Apple ID ("Personal Team"), choose the
  iPhone, Run; then `Product → Test` for the unit tests. Expected: builds, tests pass. Fix what they report.
- [ ] **Step 3: Commit** `homepix phone: the iPhone app`; docs: README for the iPhone build, TODO, SESSION-LOG.

**Slice 4 ends:** the owner checks done-when point 4 on the iPhone; merge on their OK.

---

## Docs that change with this plan

Each slice's last task updates, in the same commits: `docs/apps/homepix/REQUIREMENTS.md` (pairing, Share, the
phone app's section), `docs/ARCHITECTURE.md` (the core, the forwarder, pairing), `docs/GLOSSARY.md` ("pairing
code", "the core"), ADR 0022 (Task 4), `CLAUDE.md` (layout: `apps/homepix/phone/`; the Android and iPhone
builds; status), `docs/ROADMAP.md`, `docs/TODO.md`, `docs/SESSION-LOG.md`, and the spec's `Status:` line.
