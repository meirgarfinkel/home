# 0005. Monorepo layout and rules

- Status: accepted
- Date: 2026-11-27 (agreed in an earlier session)

## Context

Three apps share a design language and some plumbing, but each should be changeable without touching the
others.

## Decision

Layout:

```
packages/design   tokens, textures, components
packages/core     shared Python: config, jobs, thumbnails, the Tailscale identity check
apps/homepix      server/ and web/
apps/homedocs     server/ and web/
apps/homeview     server/ and web/
```

Rules:

- Shared code stays small: tokens, base components and plumbing only.
- A feature lives in its app until a second app needs it.
- CI path filters: a change in one app runs only that app's tests; a change in a shared package runs
  everything.
- Screenshot tests for the shared components.

## Consequences

- Something that looks reusable still starts in the app; moving it to a package is a separate change.
- The package manager and workspace tooling for the JavaScript side are chosen with the frontend framework.
