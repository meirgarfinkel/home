# TODO

Updated 2026-11-27.

## Now

- Owner to confirm or change the speed budgets in ADR 0008.
- Owner to say whether to commit the docs on branch `docs/foundation`.
- Owner to look at the style page (`pnpm --filter @home/design dev`) and say whether to merge
  `phase1/design-system`.
- Phase 2: brainstorm and plan the shared core and the Tailscale hello-world app.

Settled: Svelte or React → React with Vite ([ADR 0007](adr/0007-react.md)); speed designed in, photo grid
unstyled ([ADR 0008](adr/0008-speed-from-the-start.md), budget numbers proposed); portal or separate apps →
three fully separate apps ([ADR 0009](adr/0009-three-separate-apps.md)); who installs them → anyone, on
their own machines ([ADR 0010](adr/0010-for-anyone.md)); reaching an app → localhost on its computer, the
tailnet everywhere else, never Funnel ([ADR 0011](adr/0011-access-localhost-and-tailnet.md)); homepix on
phones → the browser shows the library, a small Android app only sends ([ADR 0012](adr/0012-homepix-phone.md)); desktop part → one program per
app, server plus tray, opened in the normal browser, file actions done by the server
([ADR 0013](adr/0013-server-with-tray.md)); homeview's old code → keep the camera work, drop Electron,
Funnel and the password; Python if clean ([ADR 0014](adr/0014-homeview-carry-over.md)); households → one install, one shared
library, Tailscale decides who gets in ([ADR 0015](adr/0015-one-shared-library-per-install.md)); licences → AGPL-3.0 for `apps/`, Apache-2.0
for `packages/` ([ADR 0016](adr/0016-licences.md)).

## Next

- Port the rest of homepix's requirements, now decided but not written: the Android sender (after phase 2
  settles the transport) and installing, starting and updating (phase 3). Listed under "Decided, not ported
  yet" in `docs/apps/homepix/REQUIREMENTS.md`.
- Tune `spring.crisp` when the Motion library is first needed (phase 1 used CSS transitions only).
- Choose the router, data-fetching and state libraries against ADR 0008 (phase 3, with the first app).

## Later

- Add the AGPL-3.0 and Apache-2.0 licence files and SPDX headers when `apps/` and `packages/` are created
  (ADR 0016).

- Phase 2: measure the grid over the home network with and without Tailscale (system and embedded), and
  decide embedded Tailscale or `tailscale serve` (ADR 0011).
- A generator for a synthetic 250,000-photo library and the performance tests (phase 2 or early phase 3,
  before homepix's screens; ADR 0008).
- Port homedocs' requirements into `docs/apps/homedocs/REQUIREMENTS.md` (phase 4).
- homedocs: look at **Semantica** (the owner's note), an MIT-licensed Python framework for knowledge graphs
  and GraphRAG (vector search plus graph traversal); several GitHub repos carry the name, Hawksight-AI/semantica
  looks like the main one. Judge it against homedocs' rules (8 GB, CPU only, few dependencies) and its eval
  (phase 4).
- The Android sender (ADR 0012), after phase 2 settles the transport.
- Write homeview's requirements from its README and specs (phase 5).

## Blocked

- homeview's backend language (ADR 0003, 0014): Python if clean, else TypeScript for the camera part; blocked
  until go2rtc is tested against the real KC410S, in phase 5.
