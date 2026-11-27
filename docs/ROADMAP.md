# Roadmap

Phases in build order. **Current phase: 2.**

## Phase 0: decide before code (done 2026-11-27)

Read the three old repos, set up this repo and its docs, and settled the open questions as ADRs 0001–0016.

## Phase 1: the design system and a style page (done 2026-11-27)

Tokens (JSON source, generated CSS variables), textures, the light direction, the motion spec, the base
components in every state, a style page showing them, and screenshot tests.

Done when the style page shows every base component in rest, hover, pressed, disabled and focus, in light and
dark, and the screenshot tests pass.

## Phase 2: shared core and Tailscale, proven with a hello-world app ← current

`packages/core` (config, jobs, the Tailscale identity check) and a hello-world app served with
`tailscale serve`.

Done when the hello-world app opens on the owner's phone over the tailnet, away from home, shows who is
signed in from the identity headers, and is unreachable from outside the tailnet.

## Phase 3: homepix on the new stack

homepix's core behind a FastAPI API, its web UI on the design system, against
`docs/apps/homepix/REQUIREMENTS.md`.

## Phase 4: homedocs

homedocs' core behind an API, its web UI, and its eval still at least as good as 0.13's.

## Phase 5: homeview

Decide homeview's backend (ADR 0003), look at go2rtc and MediaMTX for the camera stream and at Frigate before
building recording or motion detection.
