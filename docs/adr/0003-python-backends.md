# 0003. Python backends (FastAPI, SQLite), reusing the existing cores

- Status: accepted for homepix and homedocs; **proposed for homeview** (see below)
- Date: 2026-11-27 (agreed in an earlier session)

## Context

Face detection, embeddings, local LLMs and video handling are strongest in Python. homepix's `core/` (about
8,300 lines including `core/ai/`) and homedocs' `core/` (about 3,700 lines) are plain Python with no Qt
imports, already tested without a window.

homeview is different: its server is TypeScript (Fastify). It has a hand-written client for Kasa's private
camera protocol (the KC410S has no standard RTSP stream), an RTSP/ONVIF client, its own fMP4 muxer that streams
over a WebSocket into Media Source Extensions, pan and tilt, and a camera setup wizard.

## Options

1. Python everywhere, rewriting homeview's server.
2. Python for homepix and homedocs; homeview keeps a TypeScript server.
3. Python for homeview too, but with go2rtc (which lists a Kasa source, not yet tried with the KC410S) or
   MediaMTX doing the camera and streaming work, so the Python side stays thin.

## Decision

homepix and homedocs: Python, FastAPI, SQLite, with their cores reused behind an API rather than rewritten.

homeview: Python preferred, not required; never at the cost of workarounds or hacky code. Decided in phase 5
after testing go2rtc against the real camera (ADR 0014).

## Consequences

- homepix's core runs work on threads (`threading`) and keeps state in module-level objects; it has to be
  wrapped for a long-running server (jobs, one writer to the database, progress over the API).
- homepix's `updates.py` and `background.py` (updates, start at login) serve the tray program (ADR 0013); the
  LAN phone server in `phone_server.py` and `phones.py` is dropped (ADR 0012).
