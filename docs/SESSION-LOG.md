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
