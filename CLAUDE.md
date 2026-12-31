# home

Four separate apps. Three are installed on one's own computer: each is a local server opened at `localhost` on that
computer and from the person's other devices over Tailscale, never exposed to the public internet. The fourth,
homeplay, is only an Android app. They share one tactile design language and nothing else the user can see.

- **homepix**: photos and videos (faces, search, duplicates, organizing)
- **homedocs**: questions answered from one's own documents (local RAG)
- **homeview**: home camera viewer
- **homeplay**: music player for Android: the phone's own songs and web playlists (no server, no Tailscale; ADR 0037)

Status: phases 0 (decisions), 1 (the design system) and 2 (homepix's skeleton) are done. Phase 3, homepix's
screens: the timeline and the viewer are done; import automations are under way (slice 1, safe file changes,
merged; slice 2, folder settings, merged; slice 3, imports, merged; slice 4, receiving from the phone, merged; part 2,
the phone app, merged (PR #19) and checked on Android; its APK released (homepix-android-0.3), the iPhone app built in CI and sideloaded (homepix-ios-0.1)); search (people, dates, descriptions) merged (PR #23); people, part 1 (faces in new photos) merged (PR #24), part 2 (the People pages) merged (PR #25), part 3 (faces in the viewer) merged (PR #26); duplicates (with the ☰ menu redesign) merged (PR #27); Declutter merged (PR #28). Phase 4, homedocs, started (design approved 2026-12-08); slice 1, the engine and its bake-off, merged (PR #30; ADR 0026, `docs/apps/homedocs/BAKEOFF.md`); slice 2, the app's pages, with its own Android app (ADR 0028, 0029), merged (PR #33) and checked on the owner's computer and phone; slice 3, the written answer (Qwen3.5 2B in llama-server, ADR 0034), several parts, tell me about and follow-ups, merged (PR #42) and checked on the owner's computer and phone; questions needing several documents (the eval's multi-doc questions; a question about several things reads the search's best besides the quotes) merged (PR #44); a blind set of new kinds of files confirms it, and counting instructions were tried and dropped (PR #48); downloads for both apps (AppImage, .deb, Windows installer) from one packaging, with the update check, merged (PR #34; the Windows installer untested on a real Windows); HomeDocs' Android app released (homedocs-android-0.1); Mac downloads (ADR 0031) merged (PR #35), untested on a Mac; updates on each app's Settings page (ADR 0032) merged (PR #36); the portable copy in each library folder (PIX-1.5, ADR 0033) merged (PR #37); Rotate, Organize library, Share size and multi-select merged (PR #38; phone app 0.5 on the owner's phone, not released). HomeDocs: opening a quote's source, and Ask as a send button, merged (PR #39; HomeDocs app 0.2 built, not released). Phase 5, homeview (ADR 0035, 0036): the server, page, Android app and downloads merged (PR #40), checked on the owner's camera; released (homeview-0.1.0, homeview-android-0.1); its phone app is next to check. First computer releases of HomePix and HomeDocs (0.1.0); a README with download buttons. HomePlay (ADR 0037): merged (PR #43, #45), checked on the owner's phone and released (homeplay-android-0.1). Releases of 2026-12-16: the computer apps 0.2.0 and 0.2.1; HomePix app 0.5 and 0.6, HomeDocs app 0.2 and 0.3, HomeView app 0.2, HomePlay 0.2 (each updating itself from then on). The phone apps' own updates (ADR 0038), centred bar titles, following a renamed computer, and Updates in a source copy: merged (PR #51). HomePlay 0.3: song search, a song's radio (spread across artists,
drifting, never from a skipped song) and saved Mixes, merged (PR #53) and checked on the owner's phone; released
(homeplay-android-0.3). HomePlay on iPhone (ADR 0039): one Kotlin Multiplatform code base for both phones, with Liked songs,
merged (PR #54), released (homeplay-android-0.4, homeplay-ios-0.1); on the owner's iPhone through SideStore, with the
song lengths fixed, the reason songs stop shown, and a SideStore source for updates (PR #55); released (homeplay-ios-0.2,
homeplay-ios-0.3: the next song right at a song's end) and in the source; HomePix's iPhone app through SideStore too
(homepix-ios-0.2, its own source; PR #58; Share for a selection, homepix-ios-0.3, PR #67); renaming and moving a saved playlist (PR #62; homeplay-android-0.5,
homeplay-ios-0.4); songs play again after YouTube began giving a phone set to Hebrew only its own streaming
(sabr://), plain audio only (PR #69, homeplay-android-0.6; iPhone 0.5 not yet released); the lock screen's controls are next. HomePix on a computer with no screen (a Raspberry Pi over SSH)
and Linux ARM downloads, folders typed where no folder window shows (ADR 0040): merged (PR #65), released
(homepix-0.3.0); a friend's Pi is the first to try it. The setup, a fresh install's first screens shared by the
three computer apps (Auto start, Tailscale, the app's own step): merged (PR #66), released (homepix-0.4.0,
homedocs-0.3.0, homeview-0.3.0).

## Read at the start of every session, in this order

1. `docs/SESSION-LOG.md`: the last entry, which says the exact next step (a start-up hook puts it, with the
   branch and git status, into context; don't reread the file)
2. `docs/TODO.md`
3. `docs/ROADMAP.md`
4. `docs/VISION.md`
5. Whatever the next step touches: `docs/ARCHITECTURE.md`, `docs/DESIGN-SYSTEM.md`,
   `docs/apps/<app>/REQUIREMENTS.md`, `docs/adr/`, `docs/GLOSSARY.md`

## Layout (see ADR 0001 and 0005)

```
packages/design/   tokens (one JSON source), textures, base components, the style page
packages/core/     shared Python: folders, the request gatekeeper, the Tailscale helper's supervisor, one copy
                   only, auto start, tray, start-up
packages/tailnet/  the Tailscale helper (Go, tsnet, tailnet only; ADR 0017)
apps/<app>/server/ the app's backend (FastAPI)
apps/<app>/web/    the app's web UI
docs/              the project's memory (see the reading order above)
```

So far: `packages/design`, `packages/core`, `packages/tailnet`, `apps/homepix` (with `phone/`: the Go core, one for
every phone app, the Android app, the iPhone app), `apps/homedocs` (the server, the web page, `phone/android`: its
Android app), `apps/homeview` (the same three parts; go2rtc does its camera work, ADR 0035),
`apps/homeplay/phone/` (HomePlay: `shared`, all of it that both phones share; `android`; `ios`; ADR 0039),
`apps/phone-shell/android` (what the Android apps share; ADR 0029) and `apps/phone-shell/paper` (the design system's
native controls, Compose Multiplatform, HomePlay's).

## Running and testing

Node 24 and Go 1.27 come from mise (`mise.toml`); pnpm 10.12.1 from the `packageManager` field; Python 3.13
and its packages from uv (`pyproject.toml`, a workspace of `packages/core` and each app's server).

```bash
pnpm install && uv sync

pnpm --filter @home/design dev                      # the style page, http://localhost:4317
pnpm --filter @home/design test                     # tokens, textures, contrast, components (Vitest)
pnpm --filter @home/design typecheck
pnpm --filter @home/design exec playwright test     # screenshots and browser behaviour
pnpm --filter @home/design exec playwright test --update-snapshots   # after an intended look change; look at every image
```

`dist/` (generated tokens) and `textures/` (generated PNGs) are rebuilt by `test`, `dev` and `build:page`.

homepix, run from source (the helper and the web page are built first; it opens the browser and a tray icon):

```bash
(cd packages/tailnet && go build -o bin/home-tailnet .)
pnpm --filter @home/homepix-web build
uv run python -m homepix_server                      # http://localhost:47250
```

homeview, run from source (go2rtc is fetched once into `~/.cache/homeview-dev/go2rtc/`):

```bash
uv run python apps/homeview/server/tools/fetch_go2rtc.py   # go2rtc's pinned build, sha256-checked
pnpm --filter @home/homeview-web build
uv run python -m homeview_server                     # http://localhost:47270
pnpm --filter @home/homeview-web test                # the page (Vitest)
pnpm --filter @home/homeview-web exec playwright test   # the page in a browser, real server, fake go2rtc
```

homepix's phone app (`apps/homepix/phone/`: the Go core, the Android app; the iPhone app is built on a Mac, see
its README). One-time set-up: Java 17 comes from mise; the Android SDK lives in `~/.cache/android-sdk`
(`ANDROID_HOME`, set by mise): unzip Google's command-line tools into `cmdline-tools/latest` there, then
`sdkmanager "platforms;android-35" "build-tools;35.0.0" "platform-tools" "ndk;29.0.14206865"` (it needs the
network outside the sandbox); `go install golang.org/x/mobile/cmd/{gomobile,gobind}@latest`.

```bash
(cd apps/homepix/phone/core && go test ./...)        # the core, against a fake computer
apps/homepix/phone/android/build-core.sh            # the core into app/libs/homepixcore.aar (~2 min)
(cd apps/homepix/phone/android && ./gradlew test lintDebug assembleDebug)   # tests, lint, app-debug.apk
apps/homepix/phone/android/release.sh               # the signed release APK (arm64), build/HomePix-<version>.apk
apps/homedocs/phone/android/build-core.sh           # HomeDocs' app: the same core into its homedocscore.aar
(cd apps/homedocs/phone/android && ./gradlew test lintDebug assembleDebug)
apps/homedocs/phone/android/release.sh              # its signed release APK, build/HomeDocs-<version>.apk
apps/homeview/phone/android/build-core.sh           # HomeView's app: the same core into its homeviewcore.aar
(cd apps/homeview/phone/android && ./gradlew test lintDebug assembleDebug)
apps/homeview/phone/android/release.sh              # its signed release APK, build/HomeView-<version>.apk
(cd apps/homeplay/phone/android && ./gradlew test lintDebug assembleDebug)   # HomePlay, and its shared module's tests
apps/homeplay/phone/ios/build-shared.sh             # (on a Mac) the shared code as the iPhone app's framework
(cd apps/homeplay/phone/android && ./gradlew test -Pscreens)   # its screens, day and night, into app/build/screens/
(cd apps/homeplay/phone/android && ./gradlew test -Plive)      # its YouTube reading, against the real YouTube
apps/homeplay/phone/android/release.sh              # its signed release APK, build/HomePlay-<version>.apk
```

The computer apps' downloads (ADR 0027, 0030) are built by CI from a tag: `git tag homedocs-0.1.0 && git push
origin homedocs-0.1.0` gives the AppImage, .deb, Windows installer and Mac disk image (ADR 0031) on that release.
To try a bundle here: `apps/packaging/build-bundle.sh homedocs` (output in `apps/packaging/dist/homedocs/`); on a
Mac, `apps/packaging/build-mac.sh homedocs 0.0.0`.

The release key lives outside the repo, in `~/.config/homepix/` (`release.keystore`, and `release.properties`
with its passwords); keep a backup: every later release must be signed with the same key, or phones can't update.
A release goes on GitHub's releases page as `homepix-android-<version>`, `homedocs-android-<version>`, `homeview-android-<version>` or
`homeplay-android-<version>`
(`gh release create`; HomePlay's iPhone app as `homeplay-ios-<version>`, the CI's unsigned .ipa, then added to SideStore's
source with `apps/phone-shell/sidestore_source.py`; HomePix's as `homepix-ios-<version>`, the same way), which each app's "Get the app" code points at.

Formatting is automatic (ADR 0018): the pre-commit hook formats what you commit (ruff, Biome, gofmt).

```bash
pnpm format                                          # format and fix the whole repo
pnpm lint                                            # check it, as CI does
```

Tests:

```bash
(cd packages/tailnet && go test ./... && go vet ./...)
uv run pytest -q && uv run ruff check .              # core and the apps' servers
pnpm --filter @home/homepix-web test                 # the page (Vitest)
pnpm --filter @home/homepix-web exec playwright test # the page in a browser, real server, fake helper:
                                                     # "e2e" on a small synthetic library, "speed" on
                                                     # 250,000 photos (the fixture is built once, ~35 s,
                                                     # into ~/.cache/homepix-dev). With `vite build --watch`
                                                     # running, add E2E_SKIP_BUILD=1
```

homedocs' models and eval (development tools; the models live in `~/.cache/homedocs-dev/models`, or
`$HOMEDOCS_MODELS`; the eval's documents, indexes and results in `~/.cache/homedocs-dev/evals`):

```bash
uv run python apps/homedocs/server/tools/fetch_models.py [KEY ...]  # download models.json's models, sha256-checked
uv run python apps/homedocs/server/tools/fetch_llama.py   # llama.cpp's pinned build (runs the chat model; ADR 0034)
uv run python -m homedocs_server.evals                # the tuning questions with the chosen models (config.CHOSEN)
uv run python -m homedocs_server.evals --held-back    # the held-back ones: only to report, never to tune on
uv run python -m homedocs_server.evals --choose rerank=gte-reranker --set MARK_MIN=0.5   # try a model or setting
uv run python -m homedocs_server.evals --parts        # the re-ranker and the marker each on fixed inputs
uv run python -m homedocs_server.evals --financebench # FinanceBench, from ~/.cache/homedocs-dev/financebench
uv run python -m homedocs_server.evals --scale 620000 # time and memory on a made-up large library
uv run python -m homedocs_server.evals --written --every 3 --choose chat=KEY   # written answers, on a sample
uv run python -m homedocs_server.evals --fake         # the plumbing with fake models (as CI's tests)
```

## Hard rules

- **Never view, open or read the owner's real photos or videos.** Visual checks use synthetic test images only.
- **Never enter the owner's private folder** in their Pictures folder. Its name is kept out of this repo; a
  user-level hook in `~/.claude/` blocks it. No listing, reading, sizing or touching it; exclude it from every
  `find` and `du`.
- **Generic names only** in tests, docs and examples ("Ann Lee", "Sam Porter"): never a real person's name from
  the owner's family, library or words, and no personal details (private folders, devices, places).
- **No hover tooltips** in the UI. Information is visible text. Only an icon-only control may keep one, with
  the owner's approval.
- **No command-line tools for the apps** unless the owner asks for one.
- **Work on branches, never on main.** New work goes on a regular new branch checked out in `~/dev/home` itself,
  not a hidden worktree, and stays uncommitted until the owner approves it, so they can edit it with me, see every
  change in their editor's Source Control tab, and see it in the running apps (the owner, 2026-12-15). Keep the
  design tokens rebuilding while working (`node --watch-path=tokens scripts/build-tokens.ts` in
  `packages/design`). When the owner approves: commit, push, open the PR, and once every check passes, **squash
  and merge** it (the owner's standing instruction, 2026-11-28). Otherwise push only when asked.
- **Never delete or rewrite the old repos** (`~/dev/homepix`, `~/dev/homedocs`, `~/dev/homeview`, `~/dev/ytm-android`). Code is
  copied in from them; they stay as they are. Never copy homeview's `.env` (it holds camera passwords).
- **Never exposed to the public internet.** No Tailscale Funnel, no port forwarding, no open home network
  (ADR 0011).
- **Licences:** `apps/` is AGPL-3.0, `packages/` is Apache-2.0. Never copy app code into `packages/` (ADR 0016).

## Claude Code here (ADR 0020)

- Code questions (where is X defined, who calls it, what type) go to the language servers (Pyright, TypeScript,
  gopls) before grep-then-read. Broad searches go to an Explore subagent, which returns only what it found.
- Hooks enforce the git rules: no commit or push on main, no `gh pr merge` unless every check passes, and a
  merge is held once to look at the status docs (`# docs-status: checked` once they're looked at).
- Project skills: `merge-approved` (the PR flow above), `end-session` (TODO and SESSION-LOG).
- New work follows superpowers: brainstorm, spec in `docs/superpowers/specs/`, plan in
  `docs/superpowers/plans/`, then execute with tests first. Small fixes skip straight to the fix.

## Docs rules

- Docs say what is true now. When something changes, update the doc in the same change; no stale text with a
  note under it.
- Each real decision gets a record in `docs/adr/NNNN-title.md`.
- Before ending a session, update `docs/TODO.md` and append to `docs/SESSION-LOG.md`, unasked.
- Doc changes are committed with the code they describe.
- Names follow `docs/GLOSSARY.md`.

# Compact instructions

Keep: the current branch and task, the owner's decisions and words from this session, files changed, test
results, and the exact next step. Drop: file contents already read, passing test output, exploration dead ends.
