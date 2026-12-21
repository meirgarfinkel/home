# The setup: a first-run walk-through shared by the computer apps

Status: built (2026-12-21) on branch `first-run-setup`, plan `docs/superpowers/plans/2026-12-21-first-run-setup.md`; waiting for the owner's check on the stand-in Pi.

## Intent

A fresh install should open into a short setup that walks the person through everything before they see the app,
instead of an empty page that points at Settings. Prompted by a friend of the owner installing HomePix on a
Raspberry Pi (ADR 0040), who would otherwise have to find Auto start, Tailscale and Add folder on his own. The
owner: one setup **shared** by HomePix, HomeDocs and HomeView ("Shared, and yes"), approach A ("Ok a").

## Goals

- On first open, the computer's own browser shows the setup in place of the app, until it's finished.
- The same steps, look and behaviour in every app; each app adds its own last step.
- Order (the owner's): **Auto start → Tailscale sign-in → the app's own step**. The app's step starts background
  work (HomePix's reading, HomeDocs' model download and reading), so it comes last and the steps before it stay
  quick.
- Each app's choices are its own: two apps installed means two setups, each with its own Auto start and its own
  Tailscale sign-in (each app is its own machine on the tailnet, ADR 0017).

## Non-goals

- Pairing a phone app in the setup. HomePix can only pair once it has a library folder (`phones.py`), and pairing
  needs the phone app installed; it stays on Use on your phone, which the last screen points to.
- Import automations, people, or any other later setting.
- Changing what Settings and Use on your phone offer: everything chosen in the setup is changed there afterwards.

## Anti-goals

- An existing install showing the setup after an update.
- A tailnet visitor (a phone's browser) seeing the setup or being stopped by it: they can't change these settings.
- A step that can't be left when something is broken (no Tailscale helper, Tailscale failing).

## The steps

A step counter ("Step 1 of 3") and the app's name sit above each step. Back on every step but the first.

1. **Auto start.** "Start <App> when you log in to this computer", the shared switch, already on. One line under
   it says what it means. Continue saves the switch as it stands (`autostart.set`; on a computer with no screen,
   the systemd service, ADR 0040).
2. **Tailscale.** The text and Sign in with Tailscale button of today's Use on your phone pages. Once signed in
   (the page polls the app's `/api/phone` as now), it says it's connected and shows the app's address. **Later**
   skips it; an error shows its message and Continue. Without a helper (a copy run from source without one), the
   step says Tailscale isn't available here and Continue.
3. **The app's own step**, then Finish:
   - HomePix: **Your photos**: Add folder (the computer's folder window, or the typed path where none can show),
     the folders added listed; Finish needs at least one.
   - HomeDocs: its first run as it is today (folders, then the model download with its progress), inside the
     frame.
   - HomeView: its camera setup as it is today (`Setup.tsx`), inside the frame.

Finishing opens the app. The setup isn't shown again.

## Design

- **Design package** (`packages/design`, Apache-2.0, so nothing app-specific): `Setup`, the frame (counter, title,
  Back, Continue / Later / Finish, one step at a time), and the two shared steps, `AutoStartStep` and
  `TailscaleStep`. The Tailscale sign-in part of the three Phone pages moves into one shared component that both
  `TailscaleStep` and the Phone pages use. The frame takes the app's name and its last step(s) as children, and
  each app's calls (its Auto start and phone routes) as functions, so the routes stay as they are.
- **Shared core** (`packages/core`): the "setup finished" flag, one per app, in the app's data folder
  (`setup.json`), and `GET /api/setup` (`{"finished": bool}`) and `POST /api/setup/finish` (the computer only,
  `require_owner`). Each app registers it with a check for an install that's already set up, so an update never
  shows the setup: HomePix has a library folder; HomeDocs' `first_run_done`; HomeView has a camera.
- **Each app's page**: when `/api/me` is the owner and `/api/setup` isn't finished, the page renders the setup in
  place of the app. HomeDocs' `FirstRun` and HomeView's `Setup` become their last steps (HomeDocs keeps its own
  `first_run_done` for its models; finishing marks both). HomePix's last step is new, reusing Settings' Add folder
  and the typed-path dialog.
- Tests first: the flag and its routes (core); the frame, its steps and Back/Later (design, Vitest, Playwright
  screenshots day and night); each app's page showing the setup only to the owner and only until finished.

## Approaches

- **A (chosen).** A shared frame and the two shared steps in the design package, the finished flag in the core,
  each app supplying its last step. One look and behaviour; a change reaches every app.
- B. Each app adds Auto start and Tailscale to its own first run: three copies that drift apart.
- C. A setup page served by the core outside the apps' pages: unlike the rest of each app; dropped.

## Left to the builder

The exact words of each step (in the apps' voice: visible text, no hover tips), the frame's layout within the
design system, whether the last screen names Use on your phone, and where the docs record it (DESIGN-SYSTEM,
ARCHITECTURE, GLOSSARY's "setup").
