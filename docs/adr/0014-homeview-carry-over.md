# 0014. What homeview carries over from its Electron-era repo

- Status: accepted
- Date: 2026-11-27

## Context

The old homeview (`7601e4f`, 0.1.2) is an Electron tray app around a TypeScript (Fastify) server and a React
page, with a Go helper for Tailscale Funnel. ADR 0011 rules out Funnel and the open home network; ADR 0013
rules out Electron. What's left is a lot of hard-won camera work in TypeScript.

## Decision

**Carried over** (as the reference to port from, or as code, depending on the backend below):

- the Kasa private-protocol client (`apps/server/src/kasa/`) and its notes (`docs/PROTOCOL.md`)
- the RTSP/ONVIF client for other brands (`apps/server/src/rtsp/`, `onvif/`)
- the fMP4 muxer and live hub (`apps/server/src/media/`): one camera connection for every viewer, new viewers
  start at the latest keyframe, slow viewers skip to the next one
- the browser player (Media Source Extensions), the Web Audio sound meter and the loud-sound alert
- pan and tilt
- the camera setup wizard's logic (`apps/server/src/setup/`, `kasa/setup.ts`)
- the fake cameras the tests run against (`apps/server/src/dev/`)

**Dropped:** the Electron shell and its updater, the Go Funnel helper (`apps/tunnel`), the viewer password,
sessions, phone pairing and network-range checks, and the night palette as a look (the "dim at night" rule
stays, in DESIGN-SYSTEM.md).

**The backend language** (ADR 0003): Python is preferred, but not a requirement. It's Python only if it can be
done cleanly; if it would take workarounds or hacky code, the camera part stays TypeScript. Decided in phase 5,
after testing go2rtc against the KC410S:

- go2rtc handles the camera well → homeview is a thin Python app like the others, go2rtc does the streaming.
- It doesn't → port the Kasa code to Python if that's clean; otherwise keep it as a TypeScript service inside
  the app.

## Consequences

- Nothing of homeview is copied into this repo before phase 5.
- If a TypeScript service stays, homeview's download bundles a Node runtime beside the Python server and tray
  (ADR 0013), which is a cost to weigh in phase 5.
