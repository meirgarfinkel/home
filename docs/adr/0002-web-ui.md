# 0002. A web UI for every app, instead of Qt or QML

- Status: accepted
- Date: 2026-11-27 (agreed in an earlier session)

## Context

homepix and homedocs have PySide6 (Qt Widgets) interfaces; homeview has a React page in an Electron shell.
The goals are one design language across all three apps and access from any device over Tailscale.

## Options

1. **Qt Widgets or QML** for the desktop, plus something else for remote access: two UI technologies, the
   design system written twice.
2. **A web UI served by each app.** One UI technology; the remote access is the app itself; CSS, SVG filters
   and WebGL can do textures, layered shadows and spring motion.

## Decision

Option 2. The framework is React with Vite (ADR 0007). There is no desktop wrapper: each app is its
server plus a tray icon, opened in the normal browser (ADR 0013).

## Consequences

- Desktop-only features are done by the server on its own computer (ADR 0013); files on the system clipboard
  are dropped for now.
- The server has to make browser-friendly media: browsers mostly can't show HEIC, and Firefox can't play HEVC.
- Both PySide6 UIs (about 10,000 lines in homepix, 7,000 in homedocs) are not carried over.
