# 0011. Reaching an app: localhost on its computer, the tailnet everywhere else

- Status: accepted
- Date: 2026-11-27

## Context

The apps are for anyone (ADR 0010), so reaching them has to work for people who aren't technical. The options
were: the tailnet only; open on the home network with passwords and Tailscale for away; or Tailscale Funnel.
The owner expects the computer to be the main way in for homepix and homedocs, with phones second.

Funnel keeps traffic encrypted, but gives every install a public address that scanners find (certificates are
published in public logs), puts all protection in the app's own login code, carries no Tailscale identity,
and makes thousands of installs of the same code one automatable target. Open on the home network means our
own passwords plus certificate warnings on every phone, and two security models.

On speed: between two devices on the same home network Tailscale connects them directly, not through its
relays, and its encryption is faster than home Wi-Fi, so it shouldn't be slower in practice. To be measured.

## Decision

- **On the computer running the app:** open it at `localhost`. Nothing to set up and no Tailscale needed.
  Requests from localhost count as the computer's owner. The server rejects unknown `Host` headers and
  cross-site requests, so web pages can't reach it through the browser (DNS rebinding, cross-site POSTs).
- **Every other device, at home or away:** the tailnet only, over HTTPS with the app's `*.ts.net` name.
- **Never** Funnel, and never open on the home network without Tailscale.

The setup flow:

1. Install the app on the computer; it opens in the browser at `localhost` and works.
2. To use it elsewhere: **Use on your phone** → **Sign in with Tailscale**. Tailscale's page opens; signing in
   with a Google, Apple, Microsoft or GitHub account makes the tailnet if there isn't one. The app joins it
   under its own name (`homepix`).
3. The page shows a QR code to install the Tailscale app on the phone; the phone signs in with the **same
   account**, and is then on the same tailnet. No pairing: one account's devices can reach each other.
4. A second QR code opens the app's address in the phone's browser; **Add to Home Screen** gives it its own
   icon. The same address works at home and away.

## Consequences

- Phase 2 measures the same grid over the home network without Tailscale and with it (system Tailscale and
  embedded), held to the ADR 0008 budgets.
- Phase 2 decides whether the app embeds Tailscale (as the old homeview's Go helper did, so the computer
  needs no Tailscale app) or uses an installed Tailscale with `tailscale serve`.
- A phone must have Tailscale switched on to reach the app, and runs one VPN at a time.
- People outside the account (another household member with their own account, a grandparent) need a
  Tailscale invite or a shared machine; part of the households question (TODO).
- A browser page can't send a phone's new photos in the background; automatic upload needs a native app
  (TODO, the phone app question).
