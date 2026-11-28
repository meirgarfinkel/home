# 0017. Tailscale is built into each app, through a small Go helper

- Status: accepted
- Date: 2026-11-28

## Context

ADR 0011 left open whether each app embeds Tailscale or uses a Tailscale already installed on the computer
(with `tailscale serve`). The apps are for anyone (ADR 0010), and the agreed setup flow (ADR 0011) has the app
itself join the person's tailnet under its own name after "Sign in with Tailscale". Tailscale's embeddable
library, `tsnet`, exists only for Go; the servers are Python (ADR 0014, ARCHITECTURE.md). The old homeview
already ran a Go `tsnet` helper (`apps/tunnel`, about 600 lines with tests) beside its server, though it
published through Funnel.

## Decision

**A. Tailscale built in** (the owner's choice). Each app ships a small Go helper next to its Python server.

- The helper runs `tsnet` with the app's name (`homepix`, `homedocs`, `homeview`) and its own state folder,
  so the computer needs no Tailscale app. Each app is its own machine on the tailnet, with its own HTTPS
  address (`https://homepix.<tailnet>.ts.net`).
- It listens **only on the tailnet** (`ListenTLS`). Never Funnel (ADR 0011).
- It forwards each request to the app's server on localhost and adds who is asking, found with Tailscale's
  `WhoIs` for the connecting device. It removes any identity headers the request arrived with, and adds a
  per-run secret the server checks, so another program on the computer can't pretend to be the helper.
- The server starts the helper and talks to it over JSON lines (ready with its address, a sign-in link to
  show, errors). The helper stops when the server does.
- It starts from the old homeview helper: its process handling, events and tests are kept; Funnel, the
  camera-specific parts and the old names go.

Rejected: **B. the installed Tailscale app with `tailscale serve`.** All-Python and simpler, but every person
would install Tailscale on the computer too, and the app would drive Tailscale's command-line tool, which can
need admin rights: more steps and more ways to fail for a non-technical person.

## Consequences

- Each app's download carries one Go binary per system, built in CI with the app.
- The helper lives in `packages/tailnet` (Apache-2.0, ADR 0016), shared by all three apps. The old homeview
  helper is MIT-licensed, so it can be used there; its MIT notice is kept with the files that came from it.
  (CLAUDE.md's "never copy app code into `packages/`" is about this repo's AGPL `apps/`.)
- Identity comes from `WhoIs`, not from `tailscale serve`'s headers; ARCHITECTURE.md's proposed header
  scheme is replaced by the helper's.
- Phase 2 still measures home use through the tailnet against `localhost`, as ADR 0011 requires, and the
  owner judges the feel (ADR 0008).
