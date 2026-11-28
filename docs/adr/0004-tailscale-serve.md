# 0004. Served on the tailnet with `tailscale serve`; no Funnel

- Status: no Funnel still stands; `tailscale serve` and its identity headers are **superseded** by
  [ADR 0017](0017-embedded-tailscale.md) (Tailscale built into each app, identity from `WhoIs`)
- Date: 2026-11-27 (agreed in an earlier session)

## Context

Each app must be reachable from any of the owner's devices, at home and away, and never from the public
internet.

Today homeview does the opposite: its away-from-home mode uses Tailscale **Funnel** through an embedded Go
helper (`apps/tunnel`, tsnet `ListenFunnel`), so its address is public and guarded by phone pairing and a
password; at home it accepts the LAN by network range. homepix pairs phones over the LAN with its own TLS key,
mDNS and QR codes.

## Options

1. **`tailscale serve`** on the home machine: HTTPS with a MagicDNS name, reachable only from the tailnet.
2. Funnel (public) with app-level auth: rejected, it is exposed to the internet.
3. LAN access plus a VPN: two ways in, two auth models.

## Decision

Option 1. No Funnel anywhere. Each app listens on localhost only and `tailscale serve` (or an embedded
Tailscale, decided in phase 2) proxies to it. ADR 0011 adds that the app's own computer opens it directly at
`localhost`, and gives the setup flow.
Auth uses the identity headers `tailscale serve` adds (`Tailscale-User-Login` and others) if that holds up;
to be proven in phase 2 with homepix's skeleton opened from the phone.

## Consequences

- homeview's tunnel helper, password, pairing and network-range checks are not carried over.
- homepix's LAN phone pairing is replaced by the phone being on the tailnet (which also covers homepix's old
  "Later: upload from away" item).
- To check in phase 2: the headers can't be spoofed by anything else on the machine (listen on localhost
  only), what tagged devices send (no user login), and how several apps share one machine name (ports or
  paths).
