# 0015. One install, one shared library; Tailscale decides who gets in

- Status: accepted
- Date: 2026-11-27

## Context

The apps are for anyone (ADR 0010), so one install may serve a household: several people, each with their own
phone and account. The old homepix had one library and "multiple users: not planned"; its core assumes one.

## Options

1. **One install, one shared library.** Everyone who can reach the app sees and changes the same things.
2. One install, a private space per person: every photo, face, name, search and document filtered by who's
   asking, "Who is this?" per person, organizing and duplicates respecting each other's folders. Touches
   nearly every query in both cores.

## Decision

Option 1, for every app.

- Everyone who can reach an install sees the same library (photos, people, names; documents; cameras) and can
  make the same changes.
- **Who gets in is decided in Tailscale, not in the app:** the person who set it up invites household members
  into their tailnet, or shares only that app's machine with someone outside it (a grandparent). The app has
  no accounts, roles or permissions of its own.
- The journal records **who made each change**, from the Tailscale identity (`localhost` counts as the
  computer's owner), and Undo history shows it.
- Someone who wants a private library runs their own install on their own computer.

## Consequences

- homepix's and homedocs' cores need no per-person rework.
- **homedocs:** everyone on the install can ask about everything in its folders. Its setup says so plainly
  ("Everyone you share HomeDocs with can ask about these files") and advises choosing only folders the whole
  household may read.
- The setup flow (ADR 0011) gains a step to invite household members or share the app, through Tailscale.
