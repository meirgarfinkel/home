# 0009. Three separate apps, no portal, no shared login

- Status: accepted
- Date: 2026-11-27

## Context

The apps could share one portal (a shell with navigation and one login) or stay separate and only share a look.
Tailscale identity headers (ADR 0004, proposed) would remove the need for a login page. A shell loading all
three couples them: a bug or rebuild in one affects the others.

## Options

1. One portal: shared shell, login and navigation.
2. Separate apps that share a look, with a shared app switcher between them.
3. **Separate apps that share only a look,** each fully on its own.

## Decision

Option 3. From the user's point of view the apps are absolutely separate; they feel like one family only
through the design language.

- **Three addresses,** one per app, on the tailnet: each app is its own tailnet machine named after it, through
  its own Tailscale helper ([ADR 0017](0017-embedded-tailscale.md)).
- **Three icons:** each app is installable on its own (its own web app manifest, icon and name).
- **No shared login,** no shared shell, no app switcher, and no links between the apps.
- **Each app can be downloaded and installed without the others.** Nothing at run time depends on another app
  being there. Shared code in `packages/` is bundled into each app when it's built; the apps never call each
  other.

## Consequences

- Each app has its own build, its own data folder, its own server process and its own Tailscale address.
- A change to a shared package means rebuilding each app that uses it; CI already runs everything for those
  changes (ADR 0005).
- The design system carries the whole "one family" feeling, so it has to be consistent.
