# Session log

Newest last. Each entry: what was done, what was decided, what's unfinished, and the exact next step.

## 2026-11-27

**Done**
- Read the three old repos (READMEs, requirements, architecture docs, git logs, code layout; homeview's
  `.env` not opened). Findings:
  - homepix: PySide6 desktop app (about 18,500 lines; `core/` is 8,300 and Qt-free) plus a Kotlin Android app
    (about 3,900 lines). The most mature of the three.
  - homedocs: also PySide6, not only homepix. `core/` is 3,700 lines and Qt-free; a tuned pipeline (FTS5 plus
    vectors, re-ranker, Qwen3.5-2B through its own llama.cpp bindings) with a 185-question eval.
  - homeview: the Electron app. Already a local server with a web UI: Fastify (TypeScript), React and Vite, a
    Go helper for Tailscale Funnel. Its own Kasa protocol client and fMP4 muxer.
  - Against the earlier direction: homeview uses Funnel (public); homeview's backend is TypeScript; homedocs
    already chose llama.cpp and NumPy vectors over Ollama and `sqlite-vec`; both Qt apps' look is flat
    "Paper", the opposite of the new direction; browsers can't show HEIC and Firefox can't play HEVC.
- Created this repo (`~/dev/home`, branch `docs/foundation`, nothing committed) and its docs.
- Ported homepix's still-valid requirements to `docs/apps/homepix/REQUIREMENTS.md`.

**Decided**
- [ADR 0001](adr/0001-fresh-monorepo.md): a fresh monorepo, code copied in. Accepted.
- The earlier session's direction recorded as [0002](adr/0002-web-ui.md) (web UI),
  [0003](adr/0003-python-backends.md) (Python backends; homeview proposed),
  [0004](adr/0004-tailscale-serve.md) (`tailscale serve`, no Funnel; identity headers proposed),
  [0005](adr/0005-monorepo-rules.md) (monorepo rules), [0006](adr/0006-design-tokens.md) (tokens; Style
  Dictionary proposed).
- [ADR 0007](adr/0007-react.md): React with Vite, React Aria Components, Motion. Accepted (the owner: more jobs
  ask for React, and it's mature).
- [ADR 0008](adr/0008-speed-from-the-start.md): speed designed in from the start, measured on a synthetic
  250,000-photo library. Rules accepted; budget numbers proposed. The photo grid's tiles have no styling at
  all (the owner's call); the tactile style is for the chrome around it.
- [ADR 0009](adr/0009-three-separate-apps.md): three fully separate apps that feel like one family: three
  addresses, three icons, no shared login, shell, switcher or links, each installable without the others.
  Accepted.
- [ADR 0010](adr/0010-for-anyone.md): the apps are for anyone, "lots of random people on random machines".
  Installers, updates, non-technical setup, Windows and Mac servers and households come back into scope.
  Accepted.
- [ADR 0011](adr/0011-access-localhost-and-tailnet.md): localhost on the app's own computer, the tailnet for
  every other device, never Funnel or the open home network. Asked whether Funnel really breaks the rule:
  yes, not for encryption but because it gives every install a public, findable front door. Speed on the home
  network should match; measured in phase 2. Accepted.
- [ADR 0012](adr/0012-homepix-phone.md): homepix on phones: the browser shows the library; a small native
  Android app only sends new photos; iPhones through an Import from folder for now. Accepted.
- Noted for homedocs (phase 4): look at Semantica (knowledge graphs, GraphRAG), in TODO "Later".
- Merged two TODO questions (a Tauri wrapper for file actions; installing and the tray) into one: is there a
  desktop part.
- [ADR 0013](adr/0013-server-with-tray.md): each app is one program, its server plus a tray icon, opened in
  the default browser; no Tauri or Electron. The server makes every file change on its own computer
  (organize, rename, delete to the system Trash), whichever device asked; show in folder and open in another
  app only on localhost; files on the clipboard dropped for now. Accepted.
- [ADR 0014](adr/0014-homeview-carry-over.md): homeview keeps its camera work (Kasa client, RTSP/ONVIF, fMP4
  muxer and live hub, player, sound meter, pan and tilt, setup logic, fake cameras); drops Electron, the
  Funnel helper, the password and pairing, and the look. Python preferred but not at the cost of hacky code;
  decided in phase 5 after testing go2rtc. Accepted.
- [ADR 0015](adr/0015-one-shared-library-per-install.md): one install, one shared library for the household;
  Tailscale invites and machine sharing decide who gets in; the journal records who made each change.
  Accepted.
- [ADR 0016](adr/0016-licences.md): AGPL-3.0 for `apps/`, Apache-2.0 for `packages/` (the owner asked about
  AGPL with Apache; a dual licence would in practice be Apache only, so a split by folder). Accepted.
- Phase 0 done; ROADMAP now at phase 1.
- Phase 1 design language, in browser mockups: paper (over instrument and clay), with clay's round "pebble"
  for every icon-only button; cool grey day paper with fibre texture; night "E" (layers separated by contrast,
  clean cool greys); one terracotta accent; Inter; "crisp" motion; text buttons pressed straight in (label never
  moves, top edge turns dark); hover brightens; a thin light-blue focus ring (deeper by day for 3:1); fine line
  icons; a medium fine grain on every button's own face (no dish); night controls raised with light (brighter top edge,
  face lit from above). All written up in `docs/DESIGN-SYSTEM.md`, with my contrast adjustments to the accent and night muted.

- Phase 1 built on branch `phase1/design-system` (native execution of the plan): `packages/design` with the
  token build, contrast tests for every token pair, seeded paper textures, Button, Pebble, Segmented control,
  Switch, Checkbox, Slider, Text and Search fields, Progress line, Bar, Menu, Dialog, the style page, Playwright
  screenshots (day, night, system dark, 320 px) and behaviour checks, a CSS literal check, and CI. Rulings are in
  the plan's ledger and the final message.
- Final review by a fresh reviewer found `--ds-color-shadow-deep` was never defined (most surfaces had no
  shadow; pressed states didn't sink). Fixed with seven other findings, each with a failing test first;
  baselines regenerated. Deferred: a disabled pebble keeps its layer-2 background.

**Unfinished**
- Budget numbers in ADR 0008 not yet confirmed.
- The owner approved DESIGN-SYSTEM.md ("done"); I wrote the phase 1 build plan, with final contrast fixes
  (day muted `#5a6067`, night accent text `#efb08c`).
- Everything is committed: docs on `docs/foundation`, phase 1 on `phase1/design-system` (branched from it).

**Next step**
- Owner looks at the style page and decides on merging `phase1/design-system`; then brainstorm phase 2.

## 2026-11-27 — Git setup

**Done**
- `main` is now the trunk, created at the docs commit (`7db78cc`). Work goes on branches and reaches `main`
  through pull requests.
- Remote: private GitHub repo `meirgarfinkel/home`, default branch `main`.
- Phase 1 merged through PR #1 with a merge commit, after CI passed (including the screenshot tests on
  GitHub's Ubuntu runner, so the local baselines hold there). The `phase1/design-system` branch is deleted.

**Next step**
- Owner looks at the style page and confirms the ADR 0008 budgets; then brainstorm phase 2.

## 2026-11-28 — Flat switch, finer grain

**Done** (branch `design/flat-switch-fine-grain`, merged through PR #3)
- The owner asked, for both themes: no glare or white shadow on the switch and slider; the switch doesn't
  press in, it only slides; a much tighter, closer grain, "more like matte sheen". (They first said day only,
  then changed it to both.)
- New tokens `elevation.thumb` and `elevation.track`. The switch's pressed style is gone; the slider thumb
  still squishes when dragged.
- Textures are now drawn at twice their shown size, one value per pixel, with narrower contrast; the fibre is
  shorter and softer. I checked 1× and 2× close-ups against the old look.
- New tests: `e2e/flat-thumbs.spec.ts` and two texture checks. 144 Vitest, 54 Playwright, typecheck clean.
  Only the day switch screenshot baseline changed; texture changes stay under the 0.2% screenshot tolerance,
  so the screenshots don't guard the grain (the texture unit tests do).

- Then, same branch: the switch track and the checkbox now always look like a pressed button
  (`elevation.pressed`), on or off; a checkbox only brightens on hover. Text fields and the segmented
  control sit a little deeper (new `elevation.field`). The slider and progress tracks are unchanged.
  New test `e2e/sunk-controls.spec.ts`; 144 Vitest, 60 Playwright. By night the extra depth is faint,
  because the well is near-black and a black shadow barely shows on it.
- Fixed flaky browser tests: locally, Playwright was reusing a dev server left running on 4317 (stale
  textures, extra load), so tests now serve the built page on their own port, 4327. Three runs in a row,
  60/60 each. The old dev server is still running (stopping it was not allowed); restart it to see the new
  textures.

- The horizontal fibre streaks still felt too loose. Compared horizontal, woven (both ways) and no fibre;
  the owner chose woven, with the day paper (layer 0) a tiny bit lighter: `#e6e8ea` → `#e9ebed`. Contrast
  tests still pass. New texture test: the fibre runs across and down about equally.
- On the owner's request, made the installed HomePix the default app for picture types (`xdg-mime`; before:
  GIMP for most, Atril for TIFF). Videos unchanged.

- Night sunk parts looked too dark and hidden. Compared medium and strong lit lower edges; the owner chose
  strong. New themed token `light.sunkEdge` (night: white 32% inside the lower edge, 16% just below it; day:
  nothing) added to the switch track, checkbox, fields, segmented well, slider and progress tracks. This
  overrides the earlier "no white on the switch and slider" for their tracks at night only; thumbs stay
  without glare. 145 Vitest, 63 Playwright.

- The night page looked too dark. Compared three lighter steps, then three tints of the middle one (it read
  slightly green); the owner chose `#1b1c21`, a cool blue-grey (was `#0e0f11`). Contrast tests still pass.
  The night controls (`#2a2c30` and up) share the old slight green lean; not changed, offered if they look
  green next to the new page.

**Next step**
- Owner looks at the style page; then commit, and brainstorm phase 2.

## 2026-11-28 — Speed judged by feel

**Done** (branch `docs/speed-by-feel`, not committed)
- The owner has no speed numbers in mind; they want it to feel very quick and to tweak and test until it does.
  ADR 0008 updated: the budgets are starting targets Claude owns and the tests measure; the owner's feel wins
  over any number. Removed the "confirm the budgets" TODO.

- Phase 2 brainstorm started. Decided: Tailscale built into each app through a Go `tsnet` helper, based on
  the old homeview helper, tailnet only ([ADR 0017](adr/0017-embedded-tailscale.md)); ARCHITECTURE, ADR 0011
  and ROADMAP updated.

- Systems: Linux and Windows (the owner has both); Mac waits for a Mac.
- The owner rejected a throwaway hello-world app as too much work for a test: phase 2 is now homepix's
  skeleton (its real server with only the shared base), tested on the phone before anything complex is built.
  Downloads and the Windows test move to phase 3, after the timeline works. ROADMAP updated; design in
  `docs/superpowers/specs/2026-11-28-phase2-homepix-skeleton-design.md`.

- The owner approved the design and chose native execution. Plan:
  `docs/superpowers/plans/2026-11-28-homepix-skeleton.md`; branch `phase2/homepix-skeleton`.

- Built plan Tasks 1–7 (native): `packages/tailnet`, `packages/core`, `apps/homepix` (server and page), CI
  (`homepix.yml`), docs. Final review (fresh reviewer): no Critical; three Important fixed with tests (a quick
  restart moved homepix to a random port; the helper's error was wiped by its restart; WebSockets skipped
  the Origin check). Minors and set-aside items are in TODO. Tests: Go 13, Python 58 (+1 Windows-only skip),
  web 8, browser 4; design 145 + 63 still pass.

- The owner's phone check (Task 8), homepix run from source on Linux:
  - The QR codes didn't show: the server sent an SVG fragment without `xmlns`, which `<img>` refuses. Fixed
    with a test (standalone SVG); the old test only checked for `<svg`.
  - Signed into Tailscale from Use on your phone; homepix joined as `homepix.<tailnet>.ts.net`.
  - On the phone over mobile data it opened and showed who was signed in. The owner: "it felt quick".
  - With Tailscale off it didn't load; on the home Wi-Fi without Tailscale, `http://<LAN IP>:47250` didn't
    load either.
- Phase 2 done.

- Owner's standing rule: approved work goes to a PR and is squash-merged once every check passes (CLAUDE.md).
- Start with this computer now waits quietly in the tray (owner's choice): the autostart entry adds
  `--at-login`, an internal marker, not an option for people; tests added.

- Phase 2 squash-merged (PR #4) after all checks passed.
- Automatic formatting (owner's ask): ruff (Python), Biome 2.6.7 (TypeScript, CSS, JSON; Markdown excluded
  after it touched two docs, which were restored), gofmt (Go); a pre-commit hook formats what's committed;
  `pnpm format` / `pnpm lint`; CI `format.yml`. ADR 0018. The existing code was formatted once (cosmetic).

- Deleted the old local branches `docs/foundation` and `docs/speed-by-feel` (both fully in `main`).

## 2026-11-28 — Phase 3, first slice: the timeline

**Done** (branch `phase3/timeline`)
- Brainstormed with the owner: a fresh database is fine (reindexing is fine); Add folder opens the
  computer's own folder window (rejected: a folder browser inside homepix, "people are familiar with their own
  computer's file system"); removable drives must work; the Balanced look; − and + for the grid size (plus
  pinch and Ctrl + wheel), no tooltips on them; TanStack Virtual (approach A). Design:
  `docs/superpowers/specs/2026-11-28-phase3-timeline-design.md`; plan:
  `docs/superpowers/plans/2026-11-28-homepix-timeline.md` (native execution).
- Built (plan Tasks 1–8): the photo core copied from the old homepix (dates, video, photos, fingerprint,
  scan with hidden folders never entered); a synthetic library generator; the index and drive identity;
  thumbnails (WebP, measured against AVIF) and the background indexer (offline, never deleting; the old
  motion-photo rule); `pick_folder()` in `packages/core` (portal, zenity, kdialog; Windows dialog); the API;
  the timeline page (grid, − / +, status lines, Add folder in the bar) and the scrubber.
- Speed on 250,000 synthetic photos (local): first screen 0.2–0.3 s (target 1 s), jump to the oldest year
  0.07–0.1 s (0.3 s), a fast 21,600 px scroll with no tile ever blank.
- Found by the tests on the way: Add folder only existed in the empty state (moved to the bar); the scrubber
  named the month before at the very end; Biome's hook stopped two commits on lint errors (fixed).

- Final review (fresh reviewer): two Critical, seven Important, all fixed with tests that failed first:
  same-name Live Photos lost their motion on every rescan; each poll threw the view back to the month's top
  (polls now keep the same list, and resizing keeps your place within a month); a drive pulled mid-read left
  photos "unreadable" for good (now: offline, and read errors retried); same-name files (RAW + JPEG) were
  dropped (every file is now an item); a changed month's tiles stayed blank; motion clips weren't paired after
  an interrupted index (pairing now runs over the whole library each pass); one unexpected error stopped
  indexing for good (now shown, and retried); nothing showed for up to 15 s after Add folder ("Looking
  through …" at once); Fedora-style disks marked a new library offline (paths now relative to the filesystem
  root). Also: pinch reaches the grid (`touch-action: pan-y`), and homepix refuses to add a hidden folder.
  Minors in TODO. Tests: Python 137 (+1 skip), page 32, browser 12; speed unchanged (first screen ~0.26 s).

- The owner asked why the scrubber wasn't the old homepix's: ported it (year shares with a 30 px minimum,
  ticks, current year in the accent, visible-range bar, click a year, live drag). The month shows only while
  pressing or dragging (owner chose A: no hover tooltip).

- Owner's check, first notes (phone, real library, indexing 5,600 of 7,129): the bar should say "HomePix" and
  not show the user and device; status lines belong in the menu, not above the library (desktop too). Done:
  "HomePix" everywhere people see the name (bar, tab title, tray, messages; machine names stay lowercase);
  the signed-in name and device are gone from the bar; a ☰ menu pebble lists the status (indexing, looking
  through, unplugged drives, unreadable files, errors, or "Up to date").

- Owner on the phone: "It's quick", but the scrubber took too much room. On touch screens it's now a small
  oval handle with up and down marks that shows while scrolling and fades after 1.5 s; dragging it follows
  live with the years and the month shown only while dragging. The photos use the full width. Computers keep
  the full scrubber.

- Owner: the phone handle should touch the screen's right edge; only the month should follow it (no column
  of years); the month must sit clear of the dragging thumb. Done: the handle is flush with the edge (rounded
  on the left), the years column is gone, and the month sits a thumb's width to the left and just above.
- Found: the 250,000-photo speed fixture (hard links, about 500,000 entries per copy, two copies) filled
  `/tmp`'s inode limit (tmpfs, 1,048,576). Asked the owner before deleting the test leftovers; the fixture
  is to move to a cache folder on disk and test runs are to clean up after themselves.

- The owner said to clear /tmp: deleted only the test leftovers (two fixture copies, 30 temporary test
  libraries), not other programs' files; /tmp back to 4%. The speed fixture now lives in
  `~/.cache/homepix-dev/speed-fixture` (on disk, one reused copy); the small e2e library is remade each run
  in the git-ignored `apps/homepix/server/tests/e2e-library/` (not under a hidden folder: HomePix refuses
  those). The owner saw no change on the phone because the page hadn't been rebuilt; rebuilt.

- Owner: Add folder and Use on your phone belong in the menu on desktop too (the bar is HomePix, −, +, ☰);
  a folder that can't be added is explained in a small dialog. Tiles show a light grey box until their
  thumbnail is there (the alt text was showing as "Photo"/"Video"); a missing thumbnail is asked for again
  every 4 s. `loading="lazy"` dropped (a deferred review minor). The viewer (full-size photos) is the next
  slice, to brainstorm after this one merges.
- The owner runs `vite build --watch` while editing; the browser tests can skip their own build
  (`E2E_SKIP_BUILD=1`) so the two don't collide.

- The owner approved the slice ("good"): PR and squash-merge.

**Next step**
- Brainstorm the viewer (full-size photos, PIX-2.8) with the owner.

## 2026-11-29 — Faster scrolling over the tailnet; phone library edge to edge

**Done** (branch `perf/scrolling`)
- The owner felt a slight delay scrolling, on the phone and on the computer. Over the tailnet the helper
  served HTTP/1.1 only (tsnet's `ListenTLS` offers no HTTP/2), so the phone fetched about six thumbnails at a
  time, each a tailnet round trip. The helper now serves HTTPS with HTTP/2 (`listen.go`, tested) and keeps up
  to 64 connections to the server (Go's default is 2).
- On the computer (localhost, no tailnet) the delay didn't reproduce: wheel scrolling on 250,000 photos ran at
  a steady 60 fps with no grey tiles, at 1x and 2x density, also after making the fixture's thumbnails as
  big and detailed as real photos' (fixture version 2). Asked the owner what the delay looks like.
- On touch screens the library is edge to edge (no side padding); the bar keeps a margin; the handle stays
  flush with the edge.
- For the viewer: Space and Enter should both play and pause a video (the owner).

- Merged (PR #7); restarted the owner's HomePix with the new helper.
- The desktop delay is a lag in the scrolling itself. Cause: the Ctrl + wheel size change kept a wheel listener
  that may cancel scrolling on the window all the time, which makes the browser wait for the page before every
  scroll step. It's now added only while Ctrl is held (test), and the grid no longer forces a synchronous
  render in every scroll event (`useFlushSync: false`).
- Viewer brainstormed and designed (`docs/superpowers/specs/2026-11-29-phase3-viewer-design.md`), approved.

- Merged the scroll-lag fix (PR #8).

## 2026-11-29 — Phase 3, second slice: the viewer

**Done** (branch `phase3/viewer`; plan `docs/superpowers/plans/2026-11-29-homepix-viewer.md`, native)
- Server: item info (`info.py`, with a resolver that never leaves the library or follows a link); screen
  images (2,048 px WebP) and full photos (JPEG for HEIC/DNG) made on first ask and kept by fingerprint;
  videos as they are with byte ranges; download; open and show on the computer (owner only).
- Page: `/photo/<id>` over the timeline; previous/next across months with the neighbours loaded ahead; zoom
  and pan (`zoom.ts`, `@use-gesture/react`); the computer's fading bar and info panel; the phone's back
  arrow and info sheet; videos with our own controls (Space/Enter, J/L, M).
- Found by the browser tests: keys pressed faster than the viewer redraws (a held arrow key) moved from a
  stale photo; fixed. Speed: opening a camera-sized photo ~85 ms, the next ~30 ms (targets 300 and 100).
- Playback itself can't be tested in Playwright's Chromium (no H.264): the browser test covers the "can't
  play" message; the page tests cover the controls and keys.

- Final review (opus): 7 important findings fixed with tests (pinch ending in a swipe, trackpad double zoom,
  focus left on the tile, column keys under the viewer, video scrub swiping, unplugged items silent, the
  thumbnail's size shown as the photo's); 11 minors deferred to TODO.
- The owner's checks: photos opened blurry then sharpened (now black until the sharp image, as the old
  homepix); a drag after zoom didn't pan (the browser's own image drag); Space was lost when the video's
  controls had faded (a listener re-added mid-key; also I and +); ~3 s to open on the phone (phones preloaded
  the neighbours' full originals; the screen image now takes ~145 ms to make, not ~450); zooming flashed
  white (the full photo now decodes out of sight). A temporary timing log on the phone then showed opens of
  0.12–0.47 s and moves of 0.06–0.16 s ("felt very fast"); removed.
- The owner asked for Google Photos' slide on the phone: built (the neighbour beside it, past a quarter or a
  flick moves on), with the neighbours' info loaded ahead.

**Next step**
- Merge the viewer (PR); then brainstorm the next slice of phase 3 (folders, people, or the downloads).

- After the merge the owner saw, on the phone, the first photo stay black, a slid-in photo go dark for ~5 s,
  and videos glitch. Cause found: the same screen image is now asked for from several places at once (the
  photo beside it, loaded ahead, the stage), and two requests making one image raced on a shared temporary
  name: 2 of 3 answered 500. Now one request makes it and the others wait for it (`views._made_once`), each
  temporary file has its own name. Branch `fix/viewer-same-image-at-once`; waiting for the owner's check.
- On mobile data the owner saw the same photo slide in again and again while swiping quickly. Cause: the
  neighbour's image element was reused, and a browser shows its old picture until the new one arrives. Now
  each neighbour is a new image, out of sight until it has arrived; the photo's own image loads first
  (fetchpriority high, neighbours low); nothing is loaded through `new Image()` (it can't be cancelled when
  swiped past); the photo's own sharp image is asked for at once, before its info. Checked on an emulated
  phone at 160 kbit/s: no stale photo, ends on the photo swiped to.
- The owner: "speed is critical". Reworked loading (ADR 0019): a 480 px preview made while indexing (and
  backfilled), 1,440 px for phones, the photo's shape in the month list, one rectangle that sharpens in place,
  the photo you're on first, loading on touch, nothing downloaded twice. Emulated phone at 1.5 Mbit/s and
  150 ms: preview ~0.18 s after the tap, sharp ~0.1 s later; quick swipes land sharp. Waiting for the owner's
  check on mobile data; then PR and squash-merge.
- The owner: "much much better"; asked for no black blink between the blurry and the sharp image. Cause: the
  sharp image was shown as soon as it had downloaded, before it was decoded, with the preview already hidden.
  Now it shows once decoded, and the preview stays under it.
- Merged the phone speed work (PR #10). The owner: closing the viewer after swiping should leave the timeline
  at the last photo seen, not the one opened. Done: the timeline scrolls just enough to show it and focuses its
  tile (the focus given back on closing no longer scrolls to the opened one). Also fixed: Home/End pressed
  before their month has loaded now wait for it (up to 2 s). One unexplained failure of the Home/End browser
  test (Home not reaching the first photo) in ~25 runs; not reproduced in 20 more under load.
- The owner: the info doesn't go away once opened, and the computer's panel is too wide. Now a swipe down on the
  phone's sheet, or a tap/click anywhere on the photo (or video), puts the info away; the panel is 260 px
  (was 340).
- The owner: on the computer a click on the photo should keep the info panel (only the phone's tap closes
  it); and with Info pressed, the arrow keys moved the focus along the top bar (a toolbar) instead of changing
  photo. Now the viewer takes its movement keys first (capturing), except in a slider, menu or text field.

## 2026-11-29 — Phase 3: import automations, designed; slice 1 (safe file changes) built

**Done**
- Merged the viewer's follow-ups (PRs #10, #11). The owner: folders matter as settings, not for browsing; chose
  import automations next. Brainstormed and designed (`docs/superpowers/specs/2026-11-29-phase3-imports-design.md`,
  approved): one HomePix app on the phone later (part 2); part 1 on the computer in four slices. The owner
  switched over from the old homepix (its auto import stopped; its rules and what it imported to be carried
  over in slice 3).
- Slice 1, safe file changes (branch `phase3/safe-file-changes`, plan
  `docs/superpowers/plans/2026-11-29-homepix-safe-file-changes.md`, native): `safefs`, `trash` and `fileops`
  ported from the old homepix and adapted to the new index (index version 2: the journal); `changes.py` (one
  at a time, the indexer held off); routes for delete, the last change, undo and redo; Delete in the viewer's
  ☰ menu, the last change with Undo/Redo in the app's ☰ menu. Tests never touch the real Trash (their own
  `XDG_DATA_HOME`).
- Found while testing: undo gave a restored photo a new id (links to it broke); now it keeps its own.

**Next step**
- Final review of the branch; then the owner's check; then PR and squash-merge; then slice 2 (folder settings).

## 2026-12-02 — Claude Code setup (ADR 0020)

**Done**
- The owner asked for a production-ready, token-efficient Claude Code setup. Checked four AI answers against
  Anthropic's docs and this repo, and kept only what this repo lacks (ADR 0020, branch `chore/claude-code-setup`):
  the language-server plugins (Pyright, TypeScript, gopls) in `.claude/settings.json`; a start-up hook that puts
  this log's last entry and the git state into context; a git guard (no commit or push on main, no `gh pr merge`
  until every check passes, since GitHub can't protect main on this plan); the `merge-approved` and `end-session`
  skills; `[tool.pyright]` in `pyproject.toml`. The owner's machine-wide rules (the private folder, the old repos,
  homeview's `.env`) are enforced by a hook and deny rules in `~/.claude/`. Hooks tested on 31 cases.
- Rejected, with reasons in the ADR: Serena, jCodeMunch, code graphs, Spec Kit, format-on-edit, tests on every
  turn, extra subagents, the security-guidance plugin.

**Next step**
- The owner's check of this setup, then PR and squash-merge. Then back to homepix: the final review of
  imports slice 1 (`phase3/safe-file-changes`), the owner's check, PR and squash-merge, then slice 2 (folder
  settings). Branch `quick/remove-folder` (Remove a folder from the library) also waits for the owner's check.

## 2026-12-02 — Tests rerun after the sandbox fix; a damaged pnpm store

**Done**
- Between sessions: slice 1 (safe file changes) merged (PR #12); Remove folder built quickly on branch
  `quick/remove-folder` at the owner's request (untested).
- After the owner's sandbox fix, every suite passes inside the sandbox: Go, pytest and ruff, both Vitest suites,
  the design typecheck, the design page in a browser (63) and homepix in a browser (27, 1 skipped).
- homepix's browser tests at first didn't start: Playwright's `babelBundle.js` in the pnpm store had two flipped
  bits (its content no longer matched its hash). Removed from the store and fetched again; the store and all
  of `node_modules` now match their hashes. Earlier and later runs of `pnpm store status` named other packages
  (react, react-aria) whose files then checked out fine: likely this machine's memory. The owner is testing it
  (the kernel's start-up memory test, `memtest=17`, then memtest86+ if needed).
- Inside the sandbox, `pnpm lint` fails only on the sandbox's stand-in files in the repo root (`.claude/*`,
  `.bashrc` and the like, shown as `/dev/null`), and `pnpm install` can't run its `git config` step
  (`.git/config` is locked there). Neither happens outside the sandbox.

**Next step**
- The owner's RAM check. Then test Remove folder, the owner's check, PR and squash-merge; then slice 2 (folder
  settings).
- After the restart, the kernel's memory test found bad RAM. Testing sticks one by one: only two sticks passed;
  any third or fourth stick (three different ones) failed, so the old computer's board was at fault. The owner
  moved the system disk and the Quadro to another OptiPlex 7060; its memory test is clean (40 GB). The pool's
  disks are not connected yet.
- Merged the Claude Code setup (PR #13); rebased `quick/remove-folder` on it.
- Remove folder, tested: it now asks first (the folder's name and photo count; the files stay; Add folder brings
  them back) and says so if it fails. Found and fixed: removing a folder while it was being indexed stopped
  indexing with an error (its next batch had no folder to belong to); the pass now just drops it. After a
  removal a new pass runs, so the status stops mentioning the folder.

**Next step**
- The owner's check of Remove folder; then PR and squash-merge; then slice 2 (folder settings).

## 2026-12-03 — Phase 3, imports slice 2: folder settings (with Remove folder)

**Done**
- Hardware: the old OptiPlex's board failed with more than two RAM sticks; everything moved to another OptiPlex
  7060 (memory test clean, 40 GB). `tank` is a two-disk mirror; its scrub repaired some data and left 4
  permanent errors, which the owner chose not to chase now ("not interested in doing that now"). The photos are
  also copied to a 512 GB SSD.
- Sandbox: the conflicting AppArmor profile `bwrap-userns-restrict` was moved to `/root/`; sandboxed commands
  work again without prompts.
- Claude Code setup merged (PR #13). Remove folder folded into slice 2 (the owner: "Merged into one, native").
- Slice 2 built on branch `phase3/folder-settings` from `docs/superpowers/plans/2026-12-03-homepix-folder-settings.md`:
  left-out folders in the index (index version 3, hidden at once, never read, kept until Bring back), the
  folders API (Remove and Bring back for anyone, Add and Leave out a folder… on the computer only), the old
  homepix's excluded folders carried over once per library folder (its settings.json only read), and ☰ →
  Settings (the ☰ menu now has Settings and Use on your phone; Add folder and Remove moved into Settings).
- Final whole-branch review: fixed three findings with tests (a visible clip could pair with a left-out photo
  and vanish; the unreadable count included left-out folders; Remove then Add again skipped the carry-over).
  The rest are in TODO. All suites pass (pytest 260, web 139, design 145, browser 28).

**Next step**
- The owner's check: on the computer, ☰ → Settings, leave out a folder and see its photos go and come back with
  Bring back, Remove and Add again; on the phone, "Choose folders on the computer" instead of those buttons
  (and whether showing each folder's full path there is fine). Then PR and squash-merge; then slice 3, imports.

## 2026-12-03 — Slice 2 merged; slice 3 (imports) begins

**Done**
- The owner checked folder settings ("All good, could merge"); squash-merged as PR #14.
- Branch `phase3/imports` from main; docs brought up to date (slice 2 merged).

- Plan for slice 3 written: `docs/superpowers/plans/2026-12-03-homepix-imports.md` (9 tasks; the journal fix
  first).

**Next step**
- The owner reviews the plan and picks how it's executed (subagent-driven or native); then Task 1.

## 2026-12-03 — Slice 3 (imports) built and reviewed

**Done**
- The owner approved the plan, "Native, approved"; all 9 tasks on `phase3/imports`
  (`docs/superpowers/plans/2026-12-03-homepix-imports.md`): journal steps keep their drive (undo after a
  remount), index version 4, imports in the index, checks every minute and hour, one undoable change per batch,
  Review for ask-first, the old homepix's rules carried over paused, Settings → Imports (form and Review).
- Final review (fresh reviewer) fixes: a step whose drive isn't connected is never done on another drive mounted
  in its place (recover waits, Undo skips it); what an import finished is remembered from the journal (a crash
  in copy mode no longer imports twice); a batch whose import was paused, changed or removed since, or a file
  changed since it was found, isn't done; a check waits for a queued Review; "Rename and organize" now goes into
  Goes into's year folders (spec and PIX-9.2 updated).
- Suites: pytest 312 passed, Vitest 147, Playwright 29.

- The owner checked it, "All good, push"; squash-merged as PR #15.

**Next step**
- Slice 4, receiving from the phone: write its plan from the spec
  (`docs/superpowers/specs/2026-11-29-phase3-imports-design.md`), on a new branch from main.

## 2026-12-03 — Slice 4 (receiving from the phone) built and reviewed

**Done**
- Plan `docs/superpowers/plans/2026-12-03-homepix-phone-receive.md`, approved by the owner ("Yes"); all 7 tasks
  on `phase3/phone-receive`, run inline: the gatekeeper's `token_paths` (Bearer routes skip the page Origin);
  index version 5 (`phones`, `imports.phone`); `phones.pair` (a phone's own import, from `<data dir>/phones/<id>/`
  into `<first library folder>/<phone name>`, imported at once with no settling); `receive.py` (part-file,
  resume, SHA-256 check, never overwrites, paths checked part by part, 507 when the disk is full);
  `POST /api/phone/have`, `PUT /api/phone/file/<sha256>`, only for the paired phone (`tests/phone_client.py`
  stands in for the app); a phone's import in Settings ("Photos sent from …", no Comes from, always emptied;
  Remove unpairs); ADR 0021, ARCHITECTURE, REQUIREMENTS (PIX-9.13), GLOSSARY.
- Final review (fresh reviewer) fixes: a whole part left by a restart is finished when the phone next asks; a
  wild time from the phone is left out; a name this computer can't make lands as `<sha256 start><ext>` instead
  of failing forever; a part keeps its 7 days from when it was written, not its photo's time; one writer per
  file (the lock could be held twice). Minors in TODO.
- Suites: pytest 373 passed, Vitest 149, Playwright e2e and changes 26 passed (1 skipped).

- Running from source for the owner (their request): the old homepix's login entry moved to
  `~/.config/autostart-disabled/`; the server runs detached with `watchfiles` (restarts on Python changes) and
  `vite build --watch` (logs in `~/.cache/homepix-dev/`), on the real index (now version 5).
- From the owner's checks on the phone, on the same branch: Settings had no side margins on phones (fixed);
  Settings and Use on your phone put their title in the bar ("Title in the bar"); Back replaced by the logo as a
  home button ("Maybe put the app logo there that acts as a home button"); the logo is the old homepix's, copied
  unchanged ("Use the old homepix logo, don't change it at all"), also the page's icon and in the library's bar
  in place of the name; the viewer shows the day at the top, plain text ("No background, just plain text: Dec 2,
  2026"). The owner: "Looks great". The owner copied `homepix-icon.png` in (the old repo's guard blocks Claude
  from copying out by shell); the tray icon is now that logo too.
- The import form, from the owner's checks ("not user friendly at all"; "a non-technical user will have trouble
  deciding which folder"): "New import automation" in numbered steps; name first; Comes from chosen already
  (photo-sync folders found on this computer, else a new folder `~/HomePix imports/<name>`, made on saving);
  Goes into "<library>/<name>" or "Renamed by date, into year folders" (no folder to choose), the library asked
  only when there's more than one; the move warning set apart as a warning. `GET /api/imports/suggest`. The
  owner chose: "Found folders, else a new one", "Name first, smart default", phone set-up "Add it with part 2".
  Suites: pytest 378, Vitest 158, Playwright 27.
- After the merge: the specs' `Status:` lines brought up to date (PR #17). Then, the owner asking how to keep the
  status docs current ("dont make change required ... just require a check if it should change"): the
  `merge-approved` skill's first step is now deciding each status doc; `guard-git.sh` holds a merge once when
  a status doc is unchanged or still says it's waiting, and lets it go with `# docs-status: checked` (ADR 0020).

**Next step**
- Merged as PR #16 (the owner: "merge it"). Next: part 2, the phone app (pairing's screens, background
  sending); brainstorm it first. Then New import automation gets "A phone / A folder on this computer".


## 2026-12-03 — Part 2: the phone app, built

**Done**
- The owner: "start part 2, the phone app" ("the most simple setup for any user ... view all their server photos
  from their phone"; Android and iPhone on a free Apple account). Chosen: one Go core and two thin apps ("A"),
  everything on the phone sent the first time, iCloud-only photos skipped, Share from the app, Delete "Library
  only", tsnet kept over the old app's LAN sending. Spec and plan approved ("Approved, write the plan"; "Native,
  go ahead"): `docs/superpowers/specs/2026-12-03-homepix-phone-app-design.md`,
  `docs/superpowers/plans/2026-12-03-homepix-phone-app.md`; ADR 0022.
- `phase3/phone-app` (computer side): one-time pairing codes and `POST /api/phone/pair`; Use on your phone shows
  "1. Get the HomePix app" and "2. Scan this with the HomePix app" and says when it's paired; New import
  automation asks "Where do new photos come from? A phone / A folder on this computer"; Share in the viewer.
- `phase3/phone-core` (stacked): the Go core (`apps/homepix/phone/core`), with an end-to-end test against the
  real server (now run in CI). The fresh final review found the page couldn't load through the forwarder and
  that a QR could point the phone off the tailnet, plus sending gaps; all fixed with tests (cookie after the
  first visit; `*.ts.net` only and Tailscale addresses only; one run at a time; changed/growing/refused files
  wait; fingerprints kept; the sent-list forgotten on re-pairing; only the page's own Origin rewritten; Share in
  a browser asks for a second tap after a slow download). Minors in TODO.
- `phase3/phone-android` (stacked, worktree `~/dev/home-android`): the Android toolchain (Java 17 by mise, the
  SDK in `~/.cache/android-sdk`, gomobile; CLAUDE.md), the Android app (setup, the library, Share, ☰ → Sending
  from this phone, background sending; `phone-android` CI builds the APK), and the iPhone app's code with its
  README (not compiled here: syntax-checked, its pure logic run on Linux).
- A second fresh review (the apps and the core's fixes) found jobs stopping each other's runs on Android,
  Android 14's selected photos lost in the background, iPhone files sharing a place re-read every run, the
  iPhone sending past Wi-Fi or its background time, and its state in iCloud backups; all fixed (tests where they
  run here). Minors in TODO.
- Suites: go test -race ok; pytest 388 passed (2 skipped); Vitest 173; Playwright 30 (1 skipped); Android 17
  unit tests, lint clean, debug APK builds; Swift syntax-checked, its pure logic run on Linux.

**Next step**
- The owner's checks (TODO, Now): slice 1 on the running server; the debug APK on the Android phone; the iPhone
  build on the Mac. Nothing is pushed yet. On their OK, merge `phase3/phone-app`, then `phase3/phone-core`, then
  `phase3/phone-android` (merge-approved, one PR each, in order).

## 2026-12-03 — Part 2: the phone app, on the owner's phone and merged

**Done**
- The debug APK on the owner's Pixel 7. Found and fixed there: the app crashed at start (Tailscale had nowhere to
  keep its logs); the library was blank (the web view loaded the page before it had a size, so `vh`/`dvh` were
  0; and a reload stayed on the secret path); zoomed fully in and back out, part of a photo stayed black
  (`will-change` only while moving now); the phone's viewer had no Share or Delete, now a bottom row of icons
  alone (the owner: "bottom row like google photos, and only icons, no icon labels visible").
- First sending run: 987 files on the phone, 1 new (the rest already in the library). It had waited for the
  battery to pass ~20%.
- The owner: "share and delete work, merge"; the three stacked branches merged as one, PR #19.
- The owner flagged the APK release, then "publish one now": a release key in `~/.config/homepix/` (outside the
  repo), `apps/homepix/phone/android/release.sh` (signed, arm64 only, ~46 MB), published as
  `homepix-android-0.1` on the releases page that "Get the HomePix app" points at.

- Released: `homepix-android-0.1` (https://github.com/meirgarfinkel/home/releases/tag/homepix-android-0.1).
- The owner: "thumbnales seem to be loading too slowly". Found: the page's port changed at every start of the app,
  and the web view's cache (keyed by address) is full at ~46 MB, so the photos opened push the thumbnails out;
  each start fetched them all again over Tailscale. On `phase3/phone-thumbs`: the page keeps its port, and the
  core keeps the thumbnails on the phone. The owner: "I dont think the fix worked"; measured on the phone: the
  thumbnails came in 3–5 ms, but the web view queued the grid's images (low priority) behind every earlier
  screen's, 13–22 s after a few jumps. Now the thumbnails ask at high priority (a jump fills in ~0.6–1 s), and the
  1,500 seen last are held in memory, so scrolling back shows them at once with no request (the owner: "as i
  scroll up and down to spots that I've already been it has to reload ... everytime").

- The owner: "much better, merge and release": `phase3/phone-thumbs` merged (PR #20) and released as
  `homepix-android-0.2` (version code 2).

- The owner: the launcher showed the icon small in a white ring: now an adaptive icon (HomePix's dark fills the
  shape, the mark large in the safe zone); the iPhone's 1024 icon full-bleed dark the same way. The phone's
  scrubber handle sits 10 px in from the edge as a whole pill (it fought the phone's back gesture; the owner:
  "better, move slightly closer to wall"). "merge and release": PR #21, released as `homepix-android-0.3`.

- Android 0.3 released. The owner's Mac is a Monterey-era MacBook Air: no current Xcode. The owner chose the free
  path ("Free"): the `phone-ios` workflow builds the iPhone app on GitHub's Macs (12 unit tests pass; two compile
  fixes: gomobile's text-or-error calls take an error pointer in Swift, a name clash) into an unsigned
  `HomePix.ipa` (without the core's static-library copy, which Sideloadly couldn't sign), released as the
  prerelease `homepix-ios-0.1`; the owner installed it with Sideloadly: "It actually works really well". On a
  phone a video's controls now sit above Share and Delete, and the page reaches the iPhone's bottom edge.
  Merged as PR #22 ("everything looks good").

**Next step**
- The owner asked "faces? search?": choose the next piece of phase 3 (the roadmap has people/faces, PIX-2.3,
  next), then brainstorm it.

## 2026-12-04 — Phase 3: search

**Done**
- Search (PIX-2.4, PIX-7.1), from the owner's words: "Meir Garfinkel and Rachel Porter on a boat in 2026",
  "may 4, 2026", stand-in dates as regular dates. Spec `docs/superpowers/specs/2026-12-04-homepix-search-design.md`
  (approach 1, "bring the old app's data in once"), plan `docs/superpowers/plans/2026-12-04-homepix-search.md`,
  ADR 0023. On the real index: 57 people, 75,115 faces and the old app's readings brought in; the rest read from
  thumbnails (60,687 searchable).
- Final review (fresh reviewer): a person search walked every face per photo (minutes, the app stalled: the owner
  saw no photos); fixed (each person's photos as a set, 0.14 s). Also: exact first names, filler-only searches,
  the model retried every 10 minutes, the old library brought in after an indexing pass, readings taken in as
  they come.
- From the owner on the phone: "Searching…" and retries (it looked stuck); the scrubber on results in date
  order; the bar one line, the open field in − and +'s place ("logo, search bar, menu"); ✕ or erasing the words
  goes back to the library. "Works great": merged as PR #23.
- The owner learned page changes reach the phone without an app update: in-app updates "good for now".

**Next step**
- Choose the next piece of phase 3 with the owner: people (faces, PIX-2.3: faces in new photos, naming, the
  People page) is next on the roadmap.

## 2026-12-04 — Phase 3: people, slice 1 (faces in new photos)

**Done**
- The owner on people: "Let's just port in what exists, it was 90% of what I wanted." Spec
  `docs/superpowers/specs/2026-12-04-homepix-people-design.md` (three slices), ADR 0024 (the old models through
  OpenCV). Slice 1, plan `docs/superpowers/plans/2026-12-04-homepix-people-1-faces.md`: the old finder, rules and
  recognizing ported (`people/`), a background face reader, the old app's read marks and face sizes brought in.
  On the real library: index version 7, every new photo read, 219 new faces, 1,103 more faces recognized.
- Final review (fresh reviewer): an unplugged drive held up the others; the reader could start before the old
  marks (duplicate faces; checked: none happened); transient errors marked photos read; the unread check held the
  index 0.45 s; recognizing ran every batch. All fixed with tests.
- The owner on the iPhone: the whole page zoomed on a pinch. Now the viewport can't be scaled and iPhone gesture
  events are stopped (the grid's and viewer's pinches are their own).
- "Yes merge part 1": merged as PR #24.

**Next step**
- People slice 2, the People pages: write its plan from the spec (People page with Who is this?, a person's
  photos and faces, naming with the follow-up, rename, merge, forget, all in Undo/Redo), then build it. Ask the
  owner to confirm the iPhone no longer zooms the page.

## 2026-12-04 — Phase 3: people, slice 2 (the People pages)

**Done**
- The owner: "Looks good, proceed" (to building slice 2 from the spec). Plan
  `docs/superpowers/plans/2026-12-04-homepix-people-2-pages.md`, on `phase3/people-pages`: the old app's naming
  ported (`people/naming.py`, each change a `people` step in the journal, in Undo/Redo), what the pages show
  (`people/pages.py`), face pictures (`people/pictures.py`), the API (`people/api.py`); the page: ☰ → People,
  Who is this? with the follow-up, a person's photos (viewer walks them), their faces (Not Ann, Someone else…,
  No one I know, Most like ticked), Rename, Same person as, Forget.
- Measured on the real index (counts only): the People page 2.7 s when Who is this?'s 1,012 groups must be
  worked out again (after a change), 0.16 s otherwise.
- Found by the browser test and fixed: after Undo, Who is this? kept the undone group hidden.

**Next step**
- The final whole-branch review of slice 2, its fixes, then the owner's check on the phone (☰ → People: Who is
  this?, naming, Undo; a person's photos and faces; Rename, Same person as, Forget). Merge on their approval, then
  slice 3 (faces in the viewer). Ask the owner too whether the iPhone still zooms the whole page.


## 2026-12-06 — Phase 3: people, slice 2 (the People pages' look)

**Done**
- The final review of slice 2 and its fixes (commit `cdfa274`): Skip no longer sticks once every group was
  skipped; a face's photo opens over Who is this?, which is as it was on coming back; a person's id is never given
  again (Undo can't rename someone brought in from an old library); renaming to someone else's name goes on to
  them; a tap on an offered name names the ticked.
- The owner, of the pages on the iPhone: "These do not look good at all, needs redesign". Phone mockups on a
  private canvas; the owner chose "Who is this? a, person b but maybe similar to who is this a with buttons", then
  "Sounds good" to the short design `docs/superpowers/specs/2026-12-06-homepix-people-pages-look-design.md`.
  Built on `phase3/people-pages`: every People page has margins on a phone, a title with a muted line, and a bar
  at the bottom with what can be done (the name field and Name button on Who is this?; Rename, Same person as,
  Forget on a person's page; Not Ann… on their faces once one is ticked). A person's page shows a strip of their
  faces most like them first with "Check all N" (the faces API's `best=N`, with `count`).
- Found while checking on a phone-size browser (synthetic library): the strip's class clashed with the viewer's
  `hp-strip`; renamed `hp-facestrip`.

- The owner: "change all language to select instead of tick, also remove the x groups left". Done.
- The owner on a group's order (the old most-different-first "messed up face selection since most of the top rows
  are not of the same person"); of three ways, they chose "1": sure faces first (≥ 0.55 like the group's typical
  face), stepping 1st, 4th, 7th…, then the unsure, most alike first (`pages.sure_first`; the follow-up most alike
  first). On a copy of the real index (counts only): unsure faces in each group's first 12 from 16% to 1%.

- The owner: after scrolling down and Skip, "the next group opens in the scrolled position": each new group (or
  follow-up) now starts at the top.
- The owner checked it on the phone: "All good, pinching is fixed as well" (the iPhone zoom fix from PR #24).
  Merged as PR #25.

**Next step**
- People slice 3, faces in the viewer (the spec's third slice): plan it from
  `docs/superpowers/specs/2026-12-04-homepix-people-design.md` and build it.

## 2026-12-07 — Phase 3: people, slice 3 (faces in the viewer)

**Done**
- Plan `docs/superpowers/plans/2026-12-06-homepix-people-3-viewer.md`; the owner: "Good, but not the addition, if
  no faces don't have anything" (no note on a photo without faces). Built on `phase3/people-viewer`:
  `GET /api/item/{id}/faces`; Faces (the bar's pebble on a computer, the bottom row on a phone, or N; remembered)
  shows a box on each face with its name or "Who is this?"; a tap: an unnamed face asks its name, a named one
  offers "Ann's photos", "Not Ann", "Someone else…", "No one I know" (each undoable); the info panel lists the
  people in the photo, each a link to their page.
- Found while checking in a browser (synthetic library): the class `hp-face` clashed with the People pages'
  (renamed `hp-facebox`); a tap never reached a box (the photo's drag holds the pointer: routed through the
  Stage's tap); the dialog showed under the viewer (design: the dialog's overlay on top); Not Ann on a photo
  opened from her page blanked the viewer (her list is now asked again on closing it); the arrows and Escape
  acted under the dialog. Final review: one fix (Back before a change finished left her page stale). Deferred
  minors: i and + − 0 1 still act behind the face dialog; N on a video flips the setting; the Faces control
  doesn't show on/off; boxes over a photo that failed to load; a failed change says nothing.
- Suites: server 543 passed; page 235; Playwright e2e 39 (the face test runs after Delete's: both use Undo).

**Next step**
- The owner checked it on the phone: "All good". Merged as PR #26; people (all three slices) is done.
- The owner: "Fix or remove flaky fast scroll speed test". Its distance check failed on slow CI runners (fewer
  frames in its 3 s, so less than 15,000 px scrolled; the app wasn't slower): it now scrolls a fixed 180 steps
  (21,600 px), then watches 600 ms more.
- Next: ask the owner what's next on ROADMAP's phase 3 (the downloads, or something else); still open with them:
  the Faces button on photos without faces, Undo inside the viewer.

## 2026-12-07 — Phase 3: duplicates (and the ☰ menu's redesign)

**Done**
- The owner: "Duplicates should have the same form and parameters as old homepix. Best photo auto selected to
  keep … if the smaller worse quality image has better metadata then copy it's metadata into the kept copy … a
  move all to trash"; "keep original if better or equal quality, and install exiftool"; approved the spec and
  plan; then "include in the commit a menu redesign, its cramped … more spacing, maybe hr … simplify wording,
  remove items that should not be there".
- Built on `phase3/duplicates` (spec `docs/superpowers/specs/2026-12-07-homepix-duplicates-design.md`, plan
  `docs/superpowers/plans/2026-12-07-homepix-duplicates.md`, ADR 0025 ExifTool): the menu redesign (sections with a
  line, a note for status, Undo/Redo naming what they take back); perceptual hashes by a background reader; the
  old app's rules; details written through ExifTool as undoable journal steps, with faces, readings, thumbnails
  and "not duplicates" following the file's new fingerprint; Move all with a preview, one change, one Undo; the
  page (☰ → Duplicates). The old app's hashes measured up to 12 bits from the new ones, so every photo is
  hashed again.
- Final review (fresh reviewer): three fixes (a kept photo keeps its Live Photo clip when an extra beside it
  held it; a keeper ExifTool couldn't write is said on the page and in ☰; ☰ names a failed change even when an
  earlier one can be undone); twelve minors deferred to TODO. The faces e2e test was stale after the menu
  redesign (fixed).
- Suites: server 610 passed; page 254; design 146; Playwright homepix 43, design 63; lint clean.

- The owner's check on the phone found: the pixel sizes were the 640 px decode's, not the photos' (fixed: index
  version 9 reads them again); "Will the heic be moved into it's proper year folder?" (now a kept copy outside
  the year folders takes its tidy extra's place); "remove the bottom line in menu about x files couldn't be
  read" (done); the search group "Date guessed from when the file changed" too long (now "Dates guessed",
  headings one line). The owner: "Ok great, merge". Merged as PR #27.

**Next step**
- Declutter (PIX-7.2): brainstorm its design with the owner (the old homepix's, ported as duplicates was).

## 2026-12-07 — Phase 3: Declutter

**Done**
- The owner: "Use the same multiselect as who is this page. When a clutter is selected there should be 2
  buttons up top (sticky) keep on left and delete on right. Start unselected." Spec
  `docs/superpowers/specs/2026-12-07-homepix-declutter-design.md`, plan
  `docs/superpowers/plans/2026-12-07-homepix-declutter.md`; also Duplicates' Move all at its own size at the right
  on a computer (the owner's ask).
- Built on `phase3/declutter`, inline: the old app's `junk.py` scoring over `Search`'s in-memory readings
  (`declutter/find.py`), Keep as a `kept` journal step (`declutter_kept`, index version 10, follows the
  fingerprint), Move to Trash as one change; the page with `TickGrid`'s tiles. Final review (fresh reviewer): two
  fixes (only the photo a tile showed is acted on, if its id now names another; search's readings safe for two
  callers); four minors deferred to TODO.
- The owner's first look: Keep beside Move to Trash on the right (done); not in the top bar (no room on a phone);
  shift-click ranges and the old app's drag rectangle (done, `useSweep.tsx`, also on Who is this? and someone's
  faces); "the entire declutter page feels laggy" (only the rows on screen drawn now: a tap ~15 ms, scrolling
  ~17 ms frames with 16,000); the count and hint on one line in the middle (done); round corners kept (not the
  cost). The owner: "perfect". Merged as PR #28.
- On the real library the old app's bar lists 15,961 of 60,724 photos (open with the owner, in TODO).
- Suites: server 644; page 270; Playwright homepix 42; lint clean (biome over apps and packages: `biome ci .`
  trips on the sandbox's stub files at the repo root).

**Next step**
- The downloads (ROADMAP phase 3): brainstorm with the owner, Linux AppImage and Windows installer.


## 2026-12-07 — Ready for a public repo

**Done**
- The owner wants the repo public (unlimited Actions minutes). Checked all 263 commits: no keys, passwords or
  tokens; tailnet names, IPs and emails in tests are made up.
- The owner: "Remove any mention of the private folder and make it generic … Change the Yedida name to a generic
  one and ensure generic names are used from now on. Apply the license at root fix." Done: the private folder is
  no longer named in the repo (CLAUDE.md's rule says "the owner's private folder"; the user-level hook still
  blocks it); a family member's name in the search tests and docs is now "Rachel Porter"; CLAUDE.md's new hard
  rule: generic names only; a root `LICENSE` points to `apps/LICENSE` (AGPL-3.0) and `packages/LICENSE`
  (Apache-2.0) (ADR 0016); the one source file without an SPDX line has one.
- Earlier commits still hold the old wording (only a history rewrite would remove it).

**Next step**
- Make the repo public once the owner decides about the history; then the downloads (Linux AppImage, Windows
  installer).

## 2026-12-09 — homedocs, slice 1: the engine and the bake-off

**Done**
- The engine (`apps/homedocs/server`): indexing, keyword and meaning search merged by rank, re-ranking, the
  marker, quotes; `POST /api/ask`. The eval ported and extended to 225 questions, with per-search and per-part
  scores, FinanceBench and a 620,000-passage scale fixture.
- The bake-off (`docs/apps/homedocs/BAKEOFF.md`, ADR 0026): arctic-embed-m-v2 (8-bit), keywords at a quarter
  weight, ms-marco-MiniLM re-ranker, verbatim-v2 marker (full), 100-word passages. Expanded words (sparse) and
  every larger re-ranker, mxbai and a two-stage re-rank measured and not kept. The owner chose m-v2 over the
  faster arctic-xs, and three answer levels by the marker's sureness: the answer (0.8+), "this may answer it"
  (0.35-0.8), "your documents don't say" with the 5 closest; each quote with the sentence either side.
- PDF passages cleaned (running headers and footers, page-break joins, unmarked headings): FinanceBench 106 ->
  108 found, 66 -> 73 marked. The dense index loads in place (4.9 -> 3.5 GB at 620,000 passages).
- Held back, once: 46 of 69 right, 14 wrong (5 as the answer), 9 missed; on 0.13's 57, 43 right and 7 wrong
  (0.13: 43 and 12). 1.05 s median, 1.30 s slowest.

- homepix: ONNX Runtime's telemetry turned off too (`ORT_DISABLE_TELEMETRY` at package load; the owner asked),
  on this branch.
- The owner approved the bake-off table (2026-12-09).

- The final whole-branch review (fresh reviewer): 1 critical and 5 important findings, fixed test-first (a
  file saved over another stopped indexing; running-line removal dropped per-page amounts; a long question
  failed the re-ranker; PDF bookmark headings at the page start; "empty" said of a library with passages;
  indexing runs not serialized). Ruled: ask() and index() still share one connection, for slice 2 to give ask
  its own (slice 2 adds the background indexer). Minors deferred in the ledger.

- The fixes re-measured: tuning 117 (the bookmark-heading fix first cost 5 and was narrowed to the bug); held
  back on the shipped code 43 of 69, on 0.13's 57: 40 right, 9 wrong (0.13: 43, 12), short of the design's
  "as many right" by 3. Put to the owner before the PR.

- Merged as PR #30 after the owner's "ship".

**Next step**
- homedocs, slice 2: the app's pages. Brainstorm its short design with mockups first (start-up, tray, helper,
  first run with the model download, Ask with the three answer levels and context, Library, Settings); give
  ask() its own read connection once indexing runs in the background. After that, the engine's next work:
  answers needing two documents, telling look-alikes apart, table rows kept whole with their headings.

## 2026-12-09 — homepix: installers (Linux) and haptics

**Done**
- Linux bundle: PyInstaller one-folder build (`apps/homepix/packaging/build-in-container.sh`, in a
  manylinux_2_34 container, glibc 2.34 floor; the build image's libgcc is dropped so the system's is used). The
  frozen web-page lookup fixed (`apps/homepix/server/homepix_server/__main__.py`).
- AppImage and .deb packed from the bundle (`packaging/make-linux.sh`); both start and answer at localhost in a
  throwaway data folder (under Xvfb). Release workflow `.github/workflows/homepix-linux.yml` on tag.
- Haptics: a short buzz on press (Android; design Button, Pebble and the logo button), no tap flash on buttons,
  VIBRATE permission in the phone app's manifest. The owner checked the buzz on the phone (debug APK over adb).
- Pushed branch `homepix-installers`; PR and merge after the owner's "merge all".

**Decisions**
- Linux first; Windows and the update check later. The bundle is built in a container, not on the owner's machine
  (ADR 0027).

**Unfinished**
- The tray on a real desktop; the Windows installer; the update check; the release APK.

**Next step**
- The owner's tray check on the desktop.
- Windows installer (spec section 5, `apps/homepix/packaging/windows/homepix.iss`): written and merged, not yet
  tried on Windows; the owner will check it on Windows 10 and 11 (install, tray, Start with this computer).

## 2026-12-09 — homepix: the Windows installer (written, not yet run on Windows)

**Done**
- Inno Setup script (per person, `%LOCALAPPDATA%\Programs\HomePix`), a PowerShell bundle build for Windows, and
  `.github/workflows/homepix-windows.yml` (on tag; installs, starts and checks the installed copy, uploads the
  installer). Spec section 5 added.

**Unfinished**
- Untested on Windows: the bundle, the installer and the workflow. Start with this computer and the tray are unchecked.
- Update check. Code signing.

**Next step**
- The owner checks the installer on Windows 10 and 11.

## 2026-12-10 — homedocs, slice 2: the app's pages (in progress)

**Done** (branch `homedocs-app`)
- Design (approved) `docs/superpowers/specs/2026-12-10-homedocs-app-design.md`; plan
  `docs/superpowers/plans/2026-12-10-homedocs-app.md`; ADR 0028.
- Server: start-up with `run_app` on port 47260 (`__main__.py`, `app.py`); settings (`settings.py`); owner-only
  folder and left-out routes, first run, library state (`routes.py`); streamed document upload with dedupe and
  name clashes (`upload.py`). `uv run pytest apps/homedocs/server/tests` 151 passed; ruff clean.
- Web app `apps/homedocs/web`: Ask (three levels), Add, Library, Settings, first run; Vitest 3 passed; typecheck,
  Biome and build clean. Smoke-tested: the server serves `/api/status` and the page.

**Not done**
- The model download in the first run (no route yet); the "start with this computer" switch (the setting exists,
  no route); the phone's QR code on the start page (the tailnet URL is shown as text); Playwright end-to-end tests;
  the tray and the Tailscale helper on a real desktop.
- The app's icon is homepix's logo, copied; a homedocs icon is the owner's call.
- Dependencies: `pnpm install` needs `--ignore-scripts` here because `.git/config.lock` is a sandbox placeholder;
  core.hooksPath is already set.

**Next step**
- Finish the first run's model download, the QR code, and the Playwright tests; then the owner checks the page on
  the phone over Tailscale.

## 2026-12-10 — homedocs, slice 2 continued (branch `homedocs-app-2`, on `homedocs-app`)

**Done**
- The phone QR code: `home_core.qr.qr_svg` (shared; homepix's `/api/qr` uses it too), `GET /api/qr` for the
  tailnet address (409 until Tailscale is ready), shown in Settings.
- Start with this computer: not a new setting. `home_core`'s tray item already owns it; homedocs' Settings
  switch calls the same `autostart.set` (`PUT /api/start-with-computer`, owner only).
- Removed the duplicate `start_with_computer` field from homedocs' settings file.
- Tests: homedocs 154 passed; homepix 587 passed; core passes. Web: 3 tests, typecheck, build.

**Not done**
- The model download in the first run (next). The first-run step still goes straight to Reading.
- The browser end-to-end tests. The QR image shows broken before Tailscale is ready (no placeholder yet).
- Push and PR: waiting on GitHub login; this branch is stacked on `homedocs-app`.

**Next step**
- The model download (reuse `apps/homedocs/server/tools/fetch_models.py`'s sha256 checks, moved into the server),
  then the Playwright tests.

## 2026-12-10 — homedocs, slice 2: the model download and browser tests (branch `homedocs-app-2`)

**Done**
- First run downloads the chosen models: `download.py` (moved from `tools/fetch_models.py`, which now uses it),
  a background `Downloader` with progress and retry; `GET /api/models`, `POST /api/models/download` (owner).
  The engine loads the models after the download (`Engine.load_missing_models`).
- First run page: folders, then "Getting the models" with a progress bar, then reading.
- Browser tests (Playwright, Pixel 7 viewport): tabs, adding a document, the library, against the real server
  (`tests/serve_for_e2e.py`).
- Tests: homedocs 158 passed, core passes, web 3 + 2 browser tests pass.

**Not done / to check**
- The model download has not run against Hugging Face here (the sandbox blocks it). Check it on the owner's
  computer: `GET /api/models` should go to `done`, then the Ask page answers.
- Ask with indexed documents in the browser tests (needs the models).

**Next step**
- Owner checks the first run on a real install; then push and open PRs (`homedocs-app`, then `homedocs-app-2`).


## 2026-12-10 — homedocs: its own phone app (branch `homedocs-phone`, on `homedocs-app-2`)

**Done**
- The phone core (`apps/homepix/phone/core`, one for both apps) gained `NewDocs` and `Connect`
  (`homedocs://connect?host=…`, checked against `/api/status`, no token). Each app is its own tailnet device
  (`homepix-…`, `homedocs-…`). A real name in a core test replaced with a made-up one.
- homedocs' Use on your phone: two codes, get the app (`/api/qr?for=app`) and connect it (`?for=connect`).
- `apps/phone-shell/android`: what both Android apps share (Net, WebPage with the file picker, HomeTheme, the
  first run's screen). HomePix's app moved onto it.
- `apps/homedocs/phone/android`: the HomeDocs app (sign in, scan, the page). ADR 0029. CI builds both apps.
  Installed on the owner's phone; it also takes the computer's address code.
- homedocs indexes at start and every 5 minutes (`keeper.py`); before, only adding a folder or document did.
- The tray's menu on Linux: `home_core.sni` (StatusNotifierItem over D-Bus, jeepney); pystray had no menu
  without PyGObject. Checked on the owner's Xfce panel. Both apps restarted with it.
- Ask: homepix's search field (`SearchField grows`: wraps and gets taller), emptied after asking, the question
  above its answer ("Answer"). The library moved to the top of Settings. Both phone apps may buzz (VIBRATE in
  the shared part).
- The owner checked it all on their computer and Pixel 7 (answers right and quick) and approved the merge.
- Tests: Python 818; design 147; homedocs web 4 + 2 browser; core Go; both Android apps test, lint, assemble.

**Not done / to check**
- The iPhone HomeDocs app isn't built. No release APK yet. No start-menu entry until homedocs' installer.
- Gradle here needs the sandbox's proxy passed as JVM properties and temp files in `$TMPDIR`.

**Next step**
- Slice 2 and the phone app are merged (PR #33, from `homedocs-phone`). Next: homedocs slice 3, the written
  answer and follow-ups: brainstorm and spec first (which chat model, by the eval; how llama.cpp is packaged).

## 2026-12-10 — HomeDocs APK, downloads for both apps, the update check (branch `homedocs-release`)

**Done**
- HomeDocs' Android app released: `homedocs-android-0.1` (signed, arm64, 45 MB), built with the shared
  `apps/phone-shell/android/release-apk.sh` (HomePix's release.sh calls it too). Each app's "get the app" code
  now opens only its own releases.
- `apps/packaging/`: HomePix's packaging made shared (ADR 0030); HomeDocs' bundle builds (203 MB, no models).
  Release workflows for both apps from tags `<app>-<version>`, trial builds on pull requests.
- `home_core/update.py`: the daily update check, verify-then-offer in the tray; tray items that change.
- Tests: Python 827, phone core Go.

**Not done / to check**
- A bundle couldn't be started here (the sandbox has no writable /tmp for a virtual display, and the owner's
  HomeDocs holds the port): the pull request's trial builds start both apps in CI.
- A real update needs two releases: after `homedocs-0.1.0`, a `homedocs-0.1.1` would show "Update to HomeDocs
  0.1.1" in the tray of the installed 0.1.0.

- Later the same session: the Windows trial build hung (the silent install starts the app; the workflow waited for
  it), fixed; a race in the phone core's sending fixed (a send at the moment a stopped run ended was skipped).
  Merged as PR #34 with the owner's approval. Texture comparisons sent to the owner (night "lit grain" liked;
  tighter versions B, C and day "dark hollows" D, E, F awaiting a choice), kept outside the repo.

**Next step**
- The owner approves; merged as PR #34 (2026-12-11).

## 2026-12-11 — The owner's next eight features, in order (branches stacked on `homedocs-release`)

**Done**
- Installers: the Windows trial waits for the installer alone (PR #34's runs hung on the app it starts); built
  apps find their Tailscale helper in the bundle's own folder; Mac downloads (ADR 0031, branch `mac-downloads`).
- Updates in the app (ADR 0032, branch `in-app-updates`): the version, Check now and Update in each app's
  Settings on the computer; the tray can be stopped from the page.
- The portable copy (PIX-1.5, ADR 0033, branch `library-data`): each library folder keeps
  `.homepix/portable.db`, written after each pass and on closing, read before a folder's first pass on a new
  computer (files not read again; names, readings and choices kept).
- Tests: Python 809 (1 fails as root only: root can still write to a locked folder), design 156; homepix web has 4 share
  tests failing here before and after (node 22, the repo wants 24).

**Not done / to check**
- Pushing was refused at first (the GitHub app's access for this organization); later pushed as PRs #35-#37.
- Mac and Windows untested on real machines; a real update needs two releases.

**Later (in this session, after Duet stopped)**
- Duet's branches rebased onto main one at a time and fixed: the Mac runner (`macos-14` no longer offered:
  `macos-15`). Merged with the owner's approval: #35 (Mac downloads), #36 (updates on Settings), #37 (the
  portable copy). Every platform's trial build passed (both apps built, installed where there's an installer,
  started and answering on Linux, Windows and a Mac). Settings' update section checked by screenshot, day and
  night, with a made-up offer.

**Next step**
- The owner chooses the textures (night B or C, day D, E or F; see TODO), then make them the real ones.
- Then the next item on the owner's list: multi-select with long press.

## 2026-12-11 — Rotate and Organize library (branch `organize-rotate`)

**Done**
- The owner narrowed both: "Just do entire library organise and only rotate one direction, don't need flip and can
  rotate all the way around for the other way." Spec and plan: `docs/superpowers/specs|plans/2026-12-11-homepix-organize-rotate*`.
- Organize library (PIX-3.2): ☰ → Organize library, a preview (renamed / moved to year folders / to Unsorted,
  examples, photos still being added left for next time), one change, one Undo. `organize.py` ports the old
  planner onto the index.
- Rotate (PIX-6.1): a quarter turn clockwise, orientation tag only (HEIC: its rotation box); viewer menu, R, and a
  button along the bottom on a phone. Size, face boxes, thumbnails and previews turn with it; Undo turns all back.
  After a rotate the server answers with the photo's new fingerprint and shape and the page swaps that one
  picture (`patch`); its month is asked again only if the rotate was still queued (the owner: reloading the whole
  month was too much).
- The dev server had been running since Dec 10 without its watcher (old server code: no Rotate anywhere);
  restarted with `vite build --watch` and the watchfiles server.
- Tests: Python 879 passed (2 skipped), web 279, browser e2e 45 (a new `organize-changes` project, phone included).

**Not done / to check**
- The owner's check, then the PR. HEIC photos without a rotation box say they can't be rotated.

- Share at Original quality or Smaller, quicker to send (Settings → Sharing from this phone, kept on each phone;
  spec `docs/superpowers/specs/2026-12-11-homepix-share-size-design.md`); "Getting the photo…" at once; the app's
  shared copy deleted when it starts. Phone app 0.4 built (`apps/homepix/phone/android/build/HomePix-0.4.apk`), not
  released. Rotate and Organize: the owner checked ("Ok works").

**Next step**
- When the owner is home and says so: install HomePix 0.4 on their phone with adb (`adb install -r
  apps/homepix/phone/android/build/HomePix-0.4.apk`; Gradle needs `JAVA_TOOL_OPTIONS=-Djava.io.tmpdir=$TMPDIR` in the
  sandbox), check Share both ways, then merge `organize-rotate` (merge-approved). Then multi-select in the library
  (the owner, 2026-12-11: "afterwards do multiselect on library"): brainstorm it first.

## 2026-12-11 — Multi-select (branch `multi-select`, on top of `organize-rotate`)

**Done**
- The owner chose "A": a click opens; Ctrl/⌘-click, Shift-click, a dragged box select; once anything is selected
  a plain click adds or removes; on a phone a long press. "Remove rotate after more than [one] is selected."
  Spec and plan: `docs/superpowers/specs|plans/2026-12-11-homepix-multi-select*`.
- Server: `POST /api/items/delete` (one change, one Undo, Live Photo clips and sidecars with it) and
  `POST /api/items/download` (one as itself, several as a stored, streamed `HomePix N photos.zip`; JSON or the
  page's form). `Picked` moved to `picked.py`.
- Page: `timeline/selection.tsx` (the selection, the box and range arithmetic from the layout),
  `timeline/usePicking.ts` (clicks, long press, `useSweep` box), `timeline/SelectionBar.tsx` (in the top bar's
  place; its actions as icons beside the count, on a phone too; no Rotate: only in the viewer, the owner's call). Works in the library, search results and a person's photos.
- Share of several: the browser's Web Share, or the app's `shareMany` (core `FetchMany`, `ACTION_SEND_MULTIPLE`);
  phone app 0.5 built (`apps/homepix/phone/android/build/HomePix-0.5.apk`), not released. An older app shows no
  Share for several.
- Tests: Python 887 passed (2 skipped), web 309, Go core ok, Android test/lint/assemble ok, browser e2e 49 (a new
  `select-changes` project, phone included).

**Next step**
- Merged (PR #38), with `organize-rotate`. Phone app 0.5 is on the owner's phone (a development build, over 0.3's;
  adb paired over Wi-Fi). Next (the owner, 2026-12-11): "do the source and filename search and then slice 3" of
  HomeDocs: brainstorm opening a quote's source and searching by file name or date first.

## 2026-12-11 — HomeDocs: open a quote's source (branch `homedocs-open-source`)

**Done**
- PR #38 merged (Rotate, Organize library, Share size, multi-select). HomePix 0.5 on the owner's phone (a
  development build over 0.3's; adb paired over Wi-Fi).
- The owner: HomeDocs should be "a better file system"; finding a document by name or contents is a Documents page
  of its own, held back ("I'm not ready to build that"); open a quote's source now (approach A). Spec and plan:
  `docs/superpowers/specs|plans/2026-12-11-homedocs-open-source*`.
- `GET /api/file/{id}` (by index number only; inline; 404 "This document isn't here now." when gone or
  unplugged); quotes carry `file_id`; the page's `Source` link (a PDF at `#page=N`); phone core `FetchDocument`;
  HomeDocs app 0.2 (`HomeDocsApp.open`, `ACTION_VIEW` through a FileProvider), release APK built, not released.
- Ask is a round send button (a filled plane pointing right) inside the question field (the owner's asks); the
  design system's `SearchField` gets an `end` slot.
- Tests: homedocs server 170, its page 8, Go core ok, the HomeDocs app's test/lint/build ok.
- The owner checked it ("It works well", "Perfect, merge"); merged as PR #39.

**Next step**
- HomeDocs slice 3, the written answer and follow-ups (brainstorm first).

## 2026-12-13 — HomeView, built in one go (branch `homeview-viewer`)

**Done**
- The owner: "Build the entire homeview based on the design in one go, server and app"; then "Why not build an app
  just like homepix and homedocs?" → a HomeView Android app as HomeDocs' (ADR 0036). Design approved; ADR 0035
  accepted. Plan: `docs/superpowers/plans/2026-12-13-homeview.md`.
- Server (`apps/homeview/server`): go2rtc v1.10.0 as a child (API only, 127.0.0.1, one supervisor thread: on
  Linux the child dies with the thread that started it), the live WebSocket, Kasa (LINKIE API, pinned TLS,
  discovery, onboarding a new camera with or without an account, following a moved camera), ONVIF and RTSP,
  the pan-and-tilt hold, setup routes (owner only).
- Page (`apps/homeview/web`): the viewer (MSE player near the live edge, sound off with its button or on in the
  app, Full, joystick and arrow keys, a dropped camera in words and reconnecting), Setup's four paths, Settings,
  Use on your phone; the icon.
- Phone: the core's `NewView` (a test holds a WebSocket passing through the page proxy); the Android app
  (`app.homeview` 0.1: screen kept on, `HomeViewApp.fullscreen`).
- Downloads: `apps.json` entry, go2rtc fetched (sha256, retried when cut short) into each bundle; the Linux bundle
  built and started here (page 200). CI: `homeview.yml`, the Android matrix, the release workflows.
- Tests: homeview server 54, page 13 (Vitest) and 5 in a browser (a phone, and Firefox), core ok, the Android
  app's test/lint/build ok.
- The owner's check on their Kasa camera, in Firefox: the joystick didn't move it (the camera refuses a decimal
  target, "The parameter format error"; now whole numbers, and the fake camera refuses decimals too); the sound
  and Full buttons took no clicks (`all: unset` made them inherit the bar's `pointer-events: none`); the owner
  asked for icon-only sound and Full buttons. Then "everything works". The HomeView app (development build)
  installed on the owner's phone over Wi-Fi (adb). The owner's asks for phones: the picture edge to edge, square
  corners, the controls shown on a tap and hidden by themselves (3.5 s). Merged as PR #40.

**Next step**
- The HomeView phone app over Tailscale on the owner's phone, then `homeview-android-0.1` (see TODO, Now).

## 2026-12-13 — Releases, the README (branch `readme`)

**Done**
- HomeView released: `homeview-android-0.1` (the APK) and `homeview-0.1.0` (AppImage, .deb, Windows installer,
  Mac disk image, from CI).
- The owner: "push it and tag both releases": `homepix-0.1.0` and `homedocs-0.1.0` tagged on main; CI builds
  their downloads.
- A README: each app, with download buttons for Linux (AppImage, .deb), Windows, Mac, Android and iPhone; the ones
  not released yet are grey "Coming soon" (iPhone for HomeDocs and HomeView). The buttons are SVGs drawn by
  `docs/readme/make_buttons.py` in the design's accent; the platform marks are Simple Icons (CC0).
- HomeDocs' chat-model bake-off running on the whole tuning set (branch `homedocs-written-answer`).

**Next step**
- The bake-off's table and the chat model's choice with the owner (slice 3, Task 8), then the HomeView phone app
  over Tailscale.

## 2026-12-14 — HomeDocs, slice 3: the chat model and the docked field (branch `homedocs-written-answer`)

**Done**
- The owner chose the chat model from the bake-off: Qwen3.5 2B at 5 bits (143 right, 18 wrong on tuning;
  4.0 s first word, 11.7 words a second, 1.7 GB). BAKEOFF.md has the table of 11 models, the settings runs
  (mark, join and 30 passages stay: dropping unbacked sentences lost 22 right answers) and the held-back run (55
  of 81 right, 11 wrong; on 0.13's 57: 39 right, 7 wrong against 43 and 12).
- The owner, on the phone: the question field docked at the bottom before and after an answer, a shorter
  placeholder ("Ask a follow-up"), the written answer labelled "In short". "Perfect".
- main merged in (HomeView's packaging beside the chat model's); slice 3 merged as PR #42.

**Next step**
- The HomeView phone app over Tailscale on the owner's phone; then a speed check of the written answer on an
  idle computer, and a HomeDocs release carrying slice 3.

## 2026-12-14 — HomePlay: the music player joins the suite (branch `homeplay`)

**Done**
- The owner's YouTube Music playlist player brought in as HomePlay (`apps/homeplay/phone/android`; ADR 0037, design and
  plan in `docs/superpowers/`): its playlists, queue, background playing and failure rules kept, native screens in the
  suite's look, and the songs already on the phone ("just songs that already exist on device") with search and sorting.
- The design system as native Android controls in `apps/phone-shell/android`, drawn from the design package's tokens.
- The icon: the family's roof over a record, the owner's choice of five, in their own colours and size.
- Checked by tests, lint and pictures of the screens, playlists and audio against the real YouTube (it refuses some songs
  to anonymous listeners, which the player skips), and by the owner on their phone ("works great"). They then asked for a
  swipe down to close the full player, and to seek on the player bar; both are in. Merged as PR #43.
- Before the release the owner asked for a choice of music folders and a top bar (icon, Playlists and Songs, ☰) on a sheet
  like HomePix's; checked on their phone ("perfect"), merged as PR #45, and released as `homeplay-android-0.1`, with its
  README section and download button.

**Next step**
- As before: the HomeView phone app over Tailscale on the owner's phone; then a speed check of the written answer on an
  idle computer, and a HomeDocs release carrying slice 3.

## 2026-12-14 — HomeDocs: questions needing several documents (branch `homedocs-multi-doc`)

**Done**
- PR #42 (slice 3) squash-merged.
- The owner: make questions needing more than one document more accurate; first a simple baseline ("just a
  base test"). The eval's 8 `multi-doc` questions (the Porters across four files; sums across the policies) and
  `read_covered` (the share of needed passages the written answer read). Baseline: 1 of 8 right; search found
  them, but the written answer read only the quotes.
- Three fixes run on the same eval (BAKEOFF "Across files"): the search's best 5 always (more made-up answers),
  when quoted (no better), for questions about several things (kept: tuning 143 right, 24 wrong; held back 57,
  12). Merged as PR #44.

**Next step**
- The owner: clearer instructions to the chat model for counts and totals (parents counted as children, a
  six-month premium taken for a year's), then the same eval again (tuning and held back).

## 2026-12-14 — One page layout for the three apps (branch `homepix-phone-address`)

**Done**
- The owner opens the apps on a laptop and found no address in HomePix: Use on your phone now shows it ("On another
  computer"). They asked for the same page width and padding in every app, HomePix's phone page on a card like the
  others', and its QR codes black on white: shared classes in the design package's `base.css` (`ds-page`, `ds-column`,
  `ds-card`, `ds-qr`; DESIGN-SYSTEM "Shape and spacing"). Merged as PR #46.
- HomeView's address is `homeview-1` on the owner's network because the old HomeView app joined as `homeview` first:
  the old one is to be removed and the new one renamed in Tailscale's admin console (the owner's to do).
- HomePix's browser tests don't start from a worktree under `.superpowers` (too few photos found, probably as the
  folder is hidden): set `HOME_DATA_DIR` to an ordinary folder.

**Next step**
- As before: clearer instructions to HomeDocs' chat model for counts and totals (branch
  `homedocs-gather-instructions`), then the same eval again (tuning and held back).

## 2026-12-14 — The bar, Settings and Theme in the three apps (branch `phone-page-wording`)

**Done**
- The owner's asks: Use on your phone ends with "For use without the app"; the bar as wide as that page's card
  everywhere, the library too; Settings on one card of the same width (`ds-settings`, `ds-group`); Theme (`ThemeSetting`)
  in each app; the folder, import and camera cards in it pressed in, as the theme picker is; "Start with this computer" is now Auto start (the
  tray too), and HomePix's Settings has it; HomeView's Full at the picture's top right, the joystick at its bottom right.
- Auto start switched on in an app run with `uv run --with` saved that passing Python's path, gone by the next login: from
  source it now uses the repo's own `.venv` (`launch.start_command`). Merged as PR #47.
- HomeDocs' and HomeView's browser tests use the page as it's built: run `pnpm --filter @home/<app>-web build` first.

**Next step**
- As before: clearer instructions to HomeDocs' chat model for counts and
  totals (branch `homedocs-gather-instructions`), then the same eval again (tuning and held back).

## 2026-12-14 — HomeDocs: counting instructions tried, a blind set (branch `homedocs-gather-instructions`)

**Done**
- The owner: clearer instructions to the chat model for counts and totals, the same eval again. Tried (list each,
  the period of each amount, the sum written out): tuning 144 right, 23 wrong (143, 24 without); held back 56, 12
  (57, 12); the same three still wrong. Dropped.
- The owner: "always keep in mind we are tuning this for general usage, not to get the best results from our
  specific dataset". A blind set: 12 held-back questions (type `blind`) on 11 new files (electric bills, pet
  insurance, appliance and medical receipts), written before any run: quotes only 1 right, the search's best 5
  right, with the instructions 5 (BAKEOFF "A blind set"). The eval's `--set NAME=False` now turns a setting off.
- The owner: done tuning for now. Merged as PR #48.

**Next step**
- None for HomeDocs' answers; what's left (the trigger's words, "medical visits" not finding the receipts, the 2B
  model's counting) is in TODO, to take up only if real use shows it.

## 2026-12-15 — HomePix: the info panel stays open (branch `homepix-info-stays-open`)

**Done**
- The owner: the info panel should stay open for the next photo opened from the library, and the date at the top
  shouldn't show while it's open, since the panel has the date. On the computer, open or closed is remembered
  (`homepix.info`, like the faces' boxes); a phone's sheet still starts put away. The day at the top goes while the
  info is open, on the phone too. Tests in `viewer-app` and `viewer-chrome`. Merged as PR #49.
- The owner: on the phone, a swipe down from anywhere should close the info. On a real phone a swipe down on the
  sheet did nothing: the sheet scrolls, so the browser took the finger's pointer events (a pointercancel). The sheet
  now follows a finger by its touch events (a mouse by its pointer events); begun scrolled down, it only scrolls up.

**Next step**
- None for the viewer's info: merged as PR #49 (the owner's word), to check on the computer and the phone.

## 2026-12-15 — The web page is anodized aluminium; see-through bar, cards and menu (branch `page-aluminum`)

**Done**
- The owner's tuned page texture, both themes: `color.page` and `texture.page` (a tiling feTurbulence SVG
  overlaid on the base, in sRGB) replace the web page's grain and fibre. The owner's light base `#b5b8bc` failed
  contrast for muted text, accent text and the focus ring; the owner kept those colours and the base became
  `#dadbdd`, the first lighter value in its hue that passes. Layer 0 and the phone apps' page are unchanged.
- HomeDocs' dock fades in with the page's own colour and grain (masked), not a flat colour.
- The page's bar, cards and the ☰ menu are 40% opaque (`sheet.opacity`; the owner tried 85%, 50%, 90%) and blur
  what is behind them by 14 px (`sheet.blur`; the owner: see-through, but not distracting).
- The owner: new work always on a regular branch in `~/dev/home`, uncommitted until approved, so they can edit
  it and see it in Source Control and the running apps (CLAUDE.md's branch rule). Merged as PR #50.

**Next step**
- None for the page's look: merged as PR #50. Possible later: the phone apps' native page in the same
  aluminium.


## 2026-12-16 — Releases; the phone apps update themselves; centred bar titles; HomeView's app after the rename (branch `updates-and-centered-bars`)

**Done**
- Released from main (91482b1), at the owner's request ("release whatever has not been released"):
  `homepix-0.2.0`, `homedocs-0.2.0` and `homeview-0.2.0` (CI's downloads), and `homepix-android-0.5` and
  `homedocs-android-0.2`. The APKs were built from a clean copy of main. HomePlay and HomeView's phone app had nothing
  new. The README's buttons point at the new releases (on the branch).
- The owner's HomeView app showed "Webpage not available" after `homeview-1` was renamed `homeview`. The phone keeps the
  computer's name, and the old one no longer answers, so the core's proxy gave an empty 502. Fix: the core follows the
  renamed computer by its Tailscale node (`follow.go`). A pairing from before this finds the one online device named as
  the app. When the computer doesn't answer, the page now says so in words and tries again.
- The owner asked that every app, HomePlay included, have updates built in (ADR 0038). The computer apps already had
  them in Settings. The four Android apps now have them too: HomePlay through ☰ → Updates, the others through a
  "<App> app" section in the page's Settings, shown only inside the app.
- The owner: "the other apps should have top bar headings centered just like homepix". HomeDocs' and HomeView's bar
  titles are now centred, and so are HomePlay's page headings.
- Versions bumped: HomePix app 0.6, HomeDocs app 0.3, HomeView app 0.2, HomePlay 0.2.
- The owner: no manual update check showed in the desktop apps. They run from source, and a source copy's Updates
  section showed nothing. Now it says the copy runs from source and updates with its code, and Check now gives the
  newest release (ADR 0032 updated).
- The owner's HomeView app still showed the error after a restart. Its saved name was already `homeview`, and its node
  is now kept. Over adb, the four apps were updated on the owner's Pixel: HomePix 0.6, HomeDocs 0.3 and HomeView 0.2
  as debug builds, HomePlay 0.2 signed with the release key, so its playlists stay. After the update HomeView showed
  the camera (the web view, checked by remote debugging: the picture playing). The first failure's cause wasn't
  found: the old app wasn't stopped by the restart, or its Tailscale was stuck.

**Next step**
- The owner merged PR #51 by hand, before the Mac and iPhone checks finished. Released from 0b612ce:
  `homepix-android-0.6`, `homedocs-android-0.3`, `homeview-android-0.2`, `homeplay-android-0.2`. The README's buttons
  point at them. The phone app's section in Settings is titled "Updates" (the owner). Merged, then the computer apps
  tagged 0.2.1 (the owner: "yes"). The owner asked whether the Linux tests should run only locally: nothing in the
  docs records that, and CI runs them.

## 2026-12-16 — HomePlay: song search, song radio and saved Mixes (branch `homeplay-radio`)

**Done**
- The owner asked whether a song radio could be done legally and whether HomePlay's YouTube use is legal. Answered:
  it breaks YouTube's terms (a contract matter; the risk is in the public releases), and a Mix radio adds none.
  The owner chose "YouTube mix radio only", then "mixes to be saved as playlists as well", then song search in the
  same piece: "search a song, and then from within homeplay press radio to create and play the mix and then save
  the radio as a playlist".
- Built (uncommitted, HomePlay 0.3): the Playlists field takes a link or words (Add / Search), songs found play on
  their own; Radio in the full player plays the song's YouTube Music Mix after it, Save keeps it in Playlists; pasted
  Mix links are saved; a Mix is read a page at a time, topped up by the playback service from the last song
  (`EndlessQueue.kt`), so it goes on with the screen off. Docs: PLAY-12–14, ADR 0037, GLOSSARY, ROADMAP.
- Tests: 92 (20 skipped: live and screens), lint and the debug build pass. Live: search gives songs with artists, a
  radio reads 25 songs then 7 more. YouTube blocked this computer's anonymous audio ("not a bot"), the old playlist
  live test too. Gradle runs outside the sandbox here (Robolectric and the Kotlin daemon write in the home folder).

- Installed over adb; the owner: "Seems to work well and looks good, however the radio doesn't have enough variety".
  YouTube's Mixes lean on the song's artist (22 of 43 for one rapper, YouTube Music's and YouTube's alike). Added
  (the owner: "3 sounds perfect", then "Change it to 3/6 same artist"): no artist more than 3 times in any 6
  songs, and more is read from the Mix of a
  song by another artist (heard to its end, never one skipped: the owner asked for that too), so the radio drifts.
  Reinstalled on the phone.

- The owner: "Merge". Merged (PR #53).

**Next step**
- Release `homeplay-android-0.3` when the owner asks (the APK is built by `release.sh`; the README's HomePlay button
  then points at it).

## 2026-12-16 — HomePlay on iPhone and Android from one code base (PR #54)

**Done**
- Released `homeplay-android-0.3` (the owner: "Publish"). The owner chose InnerTubeX ("Ok go with innertubex") and
  one code base ("build and push whatever is the best most efficient plan to build both, you may commit and push
  whatever you need to"); the Android app as it was copied to `~/dev/homeplay-old` first.
- `apps/homeplay/phone/shared` (Kotlin Multiplatform): the rules, YouTube Music over InnerTubeX (NewPipe gone), the
  playlists model, every screen (Compose Multiplatform) over a `Playback` interface, and the iPhone's queue
  (`SongQueue`). `apps/phone-shell/paper`: the paper in Compose Multiplatform; the screen pictures are unchanged.
  HomePlay builds with Kotlin 2.5, AGP 9.5, Gradle 9.9, Android 37.2. ADR 0039, PLAY-15.
- HomePlay 0.4 on the owner's phone: search failed ("Can't reach the site"): InnerTubeX sent YouTube the phone's
  whole language tag (`en-US-u-ms-metric-mu-celsius`), refused with HTTP 400; fixed (a plain tag), the owner: "It
  worked". Later builds (the shared screens) not yet installed: the phone was out of reach.
- The iPhone app (`apps/homeplay/phone/ios`): Swift that shows the shared screens, `IosPlayback` (AVPlayer, AAC
  streams, the lock screen, background audio, a Mix topped up), the icon, `project.yml`, `build-shared.sh`, README;
  `.github/workflows/phone-ios-homeplay.yml` builds it, opens it on a simulator and keeps its screen, and makes the
  unsigned `HomePlay.ipa`.
- Liked songs (the owner: "build the liked songs playlist feature"): a heart in the full player, Liked songs first
  in Playlists. The keyboard opening over the full player on coming back to the app (the owner found it): the search
  field lets go when the full player opens. Then search only (no Add button; a link opens unsaved) and Save/Saved
  as an icon at the top (the owner: "Saved should definitely be somewhere else"). Installed on the owner's phone.

- The iPhone app closed on launch in the simulator: its pictures were one folder too high
  (`compose-resources/composeResources/`); fixed. A radio can start from any song, inside a radio too.
- The owner: "Everything looks fantastic", then "Merge and publish": merged (PR #54), released
  `homeplay-android-0.4` and `homeplay-ios-0.1`.

- Installing on the owner's iPhone 13 mini (Israel), from homeserver: iloader 2.4.5 in `~/Applications`; SideStore
  installed with it. LocalDevVPN isn't in Israel's App Store; WireGuard with SideStore's `SideStore.conf` and EMProxy
  on makes the device reachable, but SideStore's Apple ID sign-in is broken upstream (issues #1787, #1790), so
  HomePlay goes in with iloader's Import IPA instead (`~/Downloads/homeplay-ipa/HomePlay.ipa`); README says how.

- On the owner's iPhone, HomePlay played: but the timeline showed each song twice its length and ran on in silence
  after it ended (the iPhone's player reads YouTube's AAC audio file as twice as long). Fixed on
  `homeplay-iphone-install`: the song's own length from YouTube Music (`heard`, `pastEnd` in `Now.kt`) sets the
  timeline and ends the song a second after it. The owner: "Yes" to commit and push it for a new `HomePlay.ipa`.
- SideStore signed in after #1790's anisette settings (Client Info `Mac OS X;`, a Mac anisette server) and a new
  pairing file from iloader; HomePlay installed through SideStore's +, its lengths now right. Then "Stopped: YouTube
  isn't sending the songs" on the iPhone, while the same songs' MP4 audio downloads fine from homeserver (itag 140,
  AAC-LC). The owner: "Build on-screen reason": the full player now says why under "Stopped" (`Now.problem`: the
  web's HTTP answer or the player's code and words; Android's player error too).

- A SideStore source for HomePlay's iPhone releases (`apps/homeplay/phone/ios/sidestore-source.json`, read from main;
  `sidestore_source.py` adds a release); the next iPhone version is 0.2. The owner: "Approved": merged (PR #55).

- With 0.2 installed the songs play (the owner: "the music is playing great"); nothing in 0.2 changed playback, so the
  stop was likely YouTube's for a while. The owner: "Release": released `homeplay-ios-0.2` (the IPA built from the
  same code as main) and added it to the SideStore source.

- The extra second of silence after each song on the iPhone (the owner: "Remove the extra second after a song"): a
  song now ends right at its length (PR #57); released `homeplay-ios-0.3` (the owner: "And release").
- HomePix for iPhone through SideStore (the owner: "Give me the ipa and source for homepix as well"): its version set
  (0.2; it was Xcode's 1.0), one source script for both apps (`apps/phone-shell/sidestore_source.py`), its own source
  (PR #58); released `homepix-ios-0.2` and sent the owner its IPA. The owner merged #57 and #58 without their PR iPhone
  builds; main's builds made both releases' IPAs. The owner asked whether HomePix should move to HomePlay's shared
  base: not now (its Go core and web page are already shared; only thin native parts differ).

**Next step**
- On the owner's iPhone: the lock screen's controls and playing with the screen off. If songs stop again, the
  "Why:" line under "Stopped" names the cause.

## 2026-12-17 — HomePix search: the start of a longer name

**Done**
- On the owner's phone, a search for a person's first two names found far fewer photos than the person has: only
  the first name was read as the person, the second as a description. The start of a longer name (two words or
  more, when only one person's name starts so) is now that person (`search/words.py`, the search spec); the line
  above the results keeps the months' margin on a phone. The owner: "yes" to merge.

- HomePlay: each saved playlist's pencil opens "Edit playlist": its name, and its place in the list (arrows, or a
  typed number, "of N"; 1 is under Liked songs), saved together (the owner: "make sure it is very easy to use and
  clean"). The shared paper's dialog takes any content (`PaperDialogCard`); Robolectric never settles with a text
  field in a dialog's window, so the tests use the card on its own. The owner: "It works, publish": merged (PR #62),
  released `homeplay-android-0.5` and `homeplay-ios-0.4` (in the SideStore source).

**Next step**
- On the owner's iPhone: HomePlay's lock screen controls and playing with the screen off. If songs stop again, the
  "Why:" line under "Stopped" names the cause.

## 2026-12-21 — HomePix on a Raspberry Pi (no screen, Linux ARM)

**Done**
- The owner asked whether a friend's Pi 4 (4 GB, 1 TB SSD, used over SSH) can run HomePix: not with the x86-only
  downloads. Of three ways (no screen over an SSH tunnel; a tailnet login as the owner; Docker) the owner said
  "Build a". Separate lighter models were looked at and not taken: the models are already phone-class (ADR 0040).
  Spec `docs/superpowers/specs/2026-12-21-homepix-on-a-pi-design.md`, plan `docs/superpowers/plans/2026-12-21-homepix-on-a-pi.md`.
- Built: `home_core.desktop.headless`; no tray or browser without a display (prints the address and the SSH
  line); Auto start as a systemd user service with linger; per-processor update files and a headless .deb's
  command on the page; packaging by `uname -m` and an ARM job in `release-linux.yml` (HomePix only); the .deb
  depends on ExifTool. Found before releasing: Add folder opens a folder window on the computer, impossible with
  no screen; the owner chose "Type the path": a dialog asks for it (Add folder, Leave out, an import's folders),
  the server checks it (`home_core.folders.choose`).
- The owner: "Publish with a release and update the readme with new setup for pi": the README's "HomePix on a
  Raspberry Pi" (install, tunnel, Settings, Auto start), a Linux ARM button, HomePix's buttons on 0.3.0; merged
  (PR #65), tagged `homepix-0.3.0`.

**Next step**
- The friend tries 0.3.0 on the Pi by the README's steps; their first index's time and memory say whether the
  8-bit search model is worth adding.

## 2026-12-21 — The setup: a fresh install's first screens, shared by the computer apps

**Done**
- The owner asked for a multi-step setup on first install; "Shared, and yes"; the order is theirs ("auto start and
  tailscale sign in should be first and then add folder, ... Let's keep that for last"); approach A ("Ok a"); then
  "yes, build it and put it on the vm". Spec `docs/superpowers/specs/2026-12-21-first-run-setup-design.md`, plan
  `docs/superpowers/plans/2026-12-21-first-run-setup.md`, built on branch `first-run-setup`; the owner: "approve"; merged (PR #66), released
  `homepix-0.4.0`, `homedocs-0.3.0`, `homeview-0.3.0`.
- `home_core.setup` (the finished flag in `setup.json`, decided once from the app's "already set up" check; `GET
  /api/setup`, `POST /api/setup/finish` for the computer only); the design package's `Setup` and
  `TailscaleSignIn` (+ `usePhone`), on the style page; each app shows the setup to the owner until finished
  (HomePix's new Your photos step; HomeDocs' first run and HomeView's camera setup inside it); the three Use on
  your phone pages share the sign-in. If `/api/setup` can't be asked, the app shows.
- A stand-in Pi for testing: `~/.cache/homepix-dev/pi-vm/pi-vm.sh` (QEMU, Debian 13 arm64, 4 cores, 4 GB, SSH on
  port 2222, user pi / raspberry). The branch's HomePix goes on it from source (`test-copy/install.sh`), not as a
  release.
- Checked: Python 1063 passed; design 198, HomePix 325, HomeDocs 20, HomeView 16 (Vitest); HomePix, HomeDocs,
  HomeView e2e and the design's screenshots pass; ruff and Biome clean.

**Next step**
- The friend installs HomePix 0.4.0 on the Pi (README steps) and goes through the setup; their first index's time
  and memory say whether the 8-bit search model is worth adding.

## 2026-12-21 — HomePix for iPhone: Share for a selection

**Done**
- The owner: no Share in the selection bar on iPhone, though Android has it. The iPhone app's bridge had only
  `share`, so the page (`canShareMany`) left it out. `PageView.swift` now has `shareSized` and `shareMany` (one share
  sheet, Settings' size), as Android's; HomePix for iPhone 0.3. The owner: "Approved"; merged (PR #67), released
  `homepix-ios-0.3` and added to its SideStore source.
- Checked: CI's iPhone build and unit tests (no Swift compiler here).

**Next step**
- The owner updates HomePix on the iPhone from SideStore and shares a selection.
- The friend installs HomePix 0.4.0 on the Pi (README steps) and goes through the setup; their first index's time
  and memory say whether the 8-bit search model is worth adding.

## 2026-12-31 — HomePlay: songs play again (no sabr:// addresses)

**Done**
- The owner: every YouTube song stopped on Android ("ERROR_CODE_IO_NETWORK_CONNECTION_FAILED:
  java.net.MalformedURLException"), on Wi-Fi and mobile data. Reproduced on the computer with the phone's language
  (Hebrew, `iw-IL`): InnerTubeX gave `sabr://<id>` (YouTube's own streaming), which it allows unless told not to.
  `Music.audio` now asks for plain audio only (`songAudio`: no SABR, no HLS). HomePlay 0.6 (Android), 0.5 (iPhone).
  The owner: "Release so I can update from the app"; merged (PR #69), released `homeplay-android-0.6`.
- Checked: the new test, the shared module's tests (Java 21), Android tests, lint and build; real YouTube with Hebrew
  and English settings, every song's audio downloads.

**Next step**
- The owner updates HomePlay from ☰ → Updates and plays a YouTube song.
- Release HomePlay 0.5 for iPhone (CI's .ipa, `homeplay-ios-0.5`, then its SideStore source).
- The owner updates HomePix on the iPhone from SideStore and shares a selection.
- The friend installs HomePix 0.4.0 on the Pi (README steps) and goes through the setup.
