# The setup (first run, shared) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task (the
> owner runs plans natively). Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A fresh install of HomePix, HomeDocs or HomeView opens, on the computer itself, into a three-step setup
(Auto start → Tailscale → the app's own step) instead of the app, until it's finished.

**Architecture:** A per-app "setup finished" flag and its two routes in `packages/core`; the frame, the two shared
steps, the shared Tailscale sign-in and the setup API calls in `packages/design`; each app registers the flag with
its "already set up" check and renders the frame with its last step.

**Tech Stack:** FastAPI, pytest; React 19, React Aria (the design package's controls), Vitest, Playwright.

**Spec:** `docs/superpowers/specs/2026-12-21-first-run-setup-design.md`

## Global Constraints

- Order: Auto start → Tailscale sign-in → the app's own step. Step counter "Step N of 3", the app's name above.
- Auto start's switch starts on; Continue saves it as it stands (the app's `PUT /api/start-with-computer`).
- Tailscale: Later skips it; an error shows its message and Continue; no helper is an error state too.
- Only the owner (`/api/me` kind `owner`) ever sees the setup; a tailnet visitor sees the app.
- An install already set up when the flag is first read counts as finished (HomePix: a library folder; HomeDocs:
  `first_run_done`; HomeView: a camera). Decided once, when `setup.json` doesn't exist yet, and written.
- `packages/` is Apache-2.0 and holds nothing app-specific; `apps/` is AGPL. No hover tooltips; visible text.
- Generic names only in tests.

## Review Focus

- Reloading the page mid-setup (after HomePix's first folder is added) must still show the setup, not the app:
  the flag is decided once at first read, not re-derived. Test: `test_decided_once` (Task 1).
- A tailnet visitor's `POST /api/setup/finish` is refused (403). Test: `test_finish_owner_only` (Task 1).
- Auto start failing to save must not trap the person on step 1. Test: "a failed save says so and lets them go
  on" (Task 2).
- Tailscale never answering (stuck "starting") must still be skippable. Test: "Later skips while connecting"
  (Task 2).
- Back from the last step returns to Tailscale with the sign-in state as polled. Test: "Back goes a step back"
  (Task 2).

---

### Task 1: The flag and its routes (core)

**Files:**
- Create: `packages/core/home_core/setup.py`, `packages/core/tests/test_setup.py`

**Interfaces:**
- Produces: `class SetupFlag(data_dir: Path, already_set_up: Callable[[], bool])` with `finished: bool` (property)
  and `finish() -> None`; `register(api: FastAPI, flag: SetupFlag) -> None` adding `GET /api/setup` →
  `{"finished": bool}` and `POST /api/setup/finish` (owner only, `require_owner`) → `{"finished": true}`.
  The file is `data_dir / "setup.json"`, `{"finished": bool}`.

- [ ] Tests: `test_fresh_install_not_finished`, `test_already_set_up_counts_as_finished`, `test_decided_once`
  (already_set_up flips to True after the first read; `finished` stays False), `test_finish_persists` (a new
  SetupFlag on the same folder reads True), `test_routes` (GET then POST then GET), `test_finish_owner_only`
  (a tailnet visitor gets 403; the gatekeeper's test helpers as in `test_update_api.py`).
- [ ] Run, see them fail; implement; run `uv run pytest packages/core/tests/test_setup.py -q`, pass.

### Task 2: The frame and its steps (design)

**Files:**
- Create: `packages/design/src/components/Setup.tsx`, `TailscaleSignIn.tsx`, `setup.css`; `src/setup.ts` (API);
  `test/setup.test.tsx`, `test/tailscale-sign-in.test.tsx`
- Modify: `src/index.ts`, the style page (a `setup` section) and `e2e/style-page.spec.ts` (`"setup"` in SECTIONS)

**Interfaces:**
- Produces:
  - `type PhoneState = { state: string; signInUrl: string | null; address: string | null; message: string | null }`
  - `usePhone(get: () => Promise<PhoneState>, everyMs = 2000): PhoneState | null` (polls)
  - `TailscaleSignIn({ app, phone, children })`: needs-login → why text + "Sign in with Tailscale"; error →
    message + "<App> still works on this computer."; ready → `children`; else "Connecting to Tailscale…".
  - `getSetup(): Promise<{ finished: boolean }>`, `finishSetup(): Promise<{ finished: boolean }>`
  - `Setup({ app, icon, setAutoStart, getPhone, lastTitle, children, onFinished })` where
    `children: (finish: () => Promise<void>) => ReactNode` is the last step, which calls `finish` itself
    (finishSetup, then onFinished).

- [ ] Tests (Vitest, fake functions): step 1 shows "Step 1 of 3", the app's name, the switch on; Continue calls
  `setAutoStart(true)`, or `false` once switched off; a failed save says so and lets them go on; step 2 with
  needs-login shows the sign-in button and Later; Later skips while connecting; ready shows the address and
  Continue; error shows the message and Continue; Back goes a step back; the last step's `finish` posts
  `/api/setup/finish` and calls `onFinished`. TailscaleSignIn: each state's text.
- [ ] Implement; `pnpm --filter @home/design test` and `typecheck` pass; screenshots day and night for the
  `setup` section (`--update-snapshots`, then look at each image).

### Task 3: HomePix

**Files:**
- Modify: `apps/homepix/server/homepix_server/app.py` (register the flag: already set up = `index.libraries()`
  not empty), `apps/homepix/web/src/App.tsx`, `apps/homepix/web/src/Phone.tsx` (uses TailscaleSignIn, usePhone),
  `apps/homepix/web/src/api.ts` (PhoneState from the design package)
- Create: `apps/homepix/web/src/setup/YourPhotos.tsx`, its test; server test in `apps/homepix/server/tests/test_app.py`

**Interfaces:**
- Consumes: Task 1's `SetupFlag`, `register`; Task 2's `Setup`, `getSetup`, `TailscaleSignIn`, `usePhone`.
- Produces: `YourPhotos({ finish })`: "Your photos", Add folder (the folder window or the typed path, as
  Settings), the added folders listed, Finish disabled until there's one.

- [ ] Tests: server: a fresh library → `{"finished": false}`; one with a folder → true. Page: the owner with
  setup unfinished sees "Step 1 of 3"; a tailnet visitor sees the timeline; YourPhotos' Finish is disabled with
  no folder and enabled with one.
- [ ] Implement; `uv run pytest apps/homepix -q`, `pnpm --filter @home/homepix-web test`, its e2e pass (the e2e's
  synthetic library already has a folder, so it starts finished).

### Task 4: HomeDocs and HomeView

**Files:**
- Modify: each server's registration (HomeDocs: already = `settings.first_run_done`; HomeView: already =
  `bool(settings.cameras)`), each `App.tsx`, each `Phone.tsx`; HomeDocs' `FirstRun.tsx` (a section, not a
  `main`, inside the frame; "Start asking" finishes); HomeView's first `Setup` inside the frame (its onDone
  finishes).
- Tests: each server's setup route; each page shows the setup to the owner only.

- [ ] Write the tests, see them fail, implement, run each app's pytest, Vitest and e2e.

### Task 5: Docs, and the test copy on the stand-in Pi

- [ ] `docs/DESIGN-SYSTEM.md` (the Setup frame), `docs/ARCHITECTURE.md` (the flag), `docs/GLOSSARY.md` ("setup"),
  the spec's Status, TODO, SESSION-LOG.
- [ ] `uv run pytest -q && uv run ruff check . && pnpm lint`.
- [ ] HomePix's ARM test copy from this branch onto the stand-in Pi (not a release), for the owner to walk through.
