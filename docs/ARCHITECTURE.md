# Architecture

Status: planned, nothing built. This page describes the agreed shape (ADRs 0002 to 0005); it gains API shapes
and tables as each part is built.

## Services and how they talk

```mermaid
flowchart LR
  subgraph devices[Owner's devices on the tailnet]
    phone[Phone browser]
    laptop[Laptop browser]
  end
  subgraph home[Home machine]
    ts[Go helper per app, tsnet<br/>HTTPS, MagicDNS]
    pix[homepix server<br/>FastAPI + SQLite]
    docs[homedocs server<br/>FastAPI + SQLite]
    view[homeview server<br/>backend open, ADR 0003]
    files[(Library folders,<br/>document folders)]
    cam[Camera on the LAN]
  end
  phone -->|HTTPS| ts
  laptop -->|HTTPS| ts
  ts -->|localhost + identity headers| pix
  ts --> docs
  ts --> view
  pix --> files
  docs --> files
  view --> cam
```

- Each app is one server process that serves its API and its built web UI, listening on localhost only.
- The app's Tailscale helper is the only way in from other devices (ADR 0017). No Funnel, no port forwarding.
- The apps are fully separate (ADR 0009): three addresses, three icons, no shared login, shell or links, and
  each installable without the others. Shared packages are bundled into each app at build time. How each app
  gets its own tailnet address (Tailscale Services, a node per app, or a port each) is proven in phase 2.

## Network and auth

- On the app's own computer it's opened at `localhost` with no Tailscale; every other device uses the tailnet
  only (ADR 0011). The server rejects unknown `Host` headers and cross-site requests.
- HTTPS certificates come from Tailscale for the app's `*.ts.net` name.
- Tailscale is built into each app (ADR 0017): a small Go helper runs `tsnet` under the app's name, listens
  only on the tailnet, and forwards to the server on localhost with who is asking (from `WhoIs`) and a
  per-run secret the server checks. To be proven in phase 2.

## Web UI

React and TypeScript, built with Vite into static files the app's server serves (ADR 0007): React Aria
Components for behaviour, Motion for springs, TanStack Virtual for big grids. Speed rules and budgets are in
ADR 0008; in short, homepix's timeline gets a small months-and-counts index first, lays out square tiles by
arithmetic, fetches each month's photo list and thumbnails only as they near the screen, and thumbnails are
immutable, cached files named by fingerprint. The grid's tiles are unstyled plain images.

## Shared code

- `packages/core` (Python): config, background jobs, thumbnails, the identity check.
- `packages/design`: tokens, textures, components (see DESIGN-SYSTEM.md).

## Data

Each app keeps its own SQLite database in its own data folder. The starting schemas are the old apps':
homepix's `core/db.py` (`photos`, `people`, `faces`, `ops`, `op_steps`, `apart`, ...) and homedocs'
`core/db.py`. They are documented here when ported.
