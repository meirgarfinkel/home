# home

Three separate apps that anyone can install on their own computer. Each is a local server opened at
`localhost` on that computer and from the person's other devices over Tailscale, never exposed to the public
internet. They share one tactile design language and nothing else the user can see.

- **homepix**: photos and videos (faces, search, duplicates, organizing)
- **homedocs**: questions answered from one's own documents (local RAG)
- **homeview**: home camera viewer

Status: phase 0 (decisions, ADRs 0001–0016) is done and phase 1 (the design system) is current; no app code
yet. See `docs/ROADMAP.md`.

## Read at the start of every session, in this order

1. `docs/SESSION-LOG.md`: the last entry, which says the exact next step
2. `docs/TODO.md`
3. `docs/ROADMAP.md`
4. `docs/VISION.md`
5. Whatever the next step touches: `docs/ARCHITECTURE.md`, `docs/DESIGN-SYSTEM.md`,
   `docs/apps/<app>/REQUIREMENTS.md`, `docs/adr/`, `docs/GLOSSARY.md`

## Layout (planned; see ADR 0001 and 0005)

```
packages/design/   tokens (one JSON source), textures, base components, the style page
packages/core/     shared Python: config, jobs, thumbnails, the Tailscale identity check
apps/<app>/server/ the app's backend (FastAPI, SQLite)
apps/<app>/web/    the app's web UI
docs/              the project's memory (see the reading order above)
```

Nothing under `packages/` or `apps/` exists yet.

## Running and testing

Nothing to run yet. Each part's commands go here when it exists.

## Hard rules

- **Never view, open or read the owner's real photos or videos.** Visual checks use synthetic test images only.
- **Never enter `~/Pictures/.p`.** No listing, reading, sizing or touching it. Exclude it from every `find` and `du`.
- **No hover tooltips** in the UI. Information is visible text. Only an icon-only control may keep one, with
  the owner's approval.
- **No command-line tools for the apps** unless the owner asks for one.
- **Commit or push only when the owner asks.** Work on branches, not main.
- **Never delete or rewrite the old repos** (`~/dev/homepix`, `~/dev/homedocs`, `~/dev/homeview`). Code is
  copied in from them; they stay as they are. Never copy homeview's `.env` (it holds camera passwords).
- **Never exposed to the public internet.** No Tailscale Funnel, no port forwarding, no open home network
  (ADR 0011).
- **Licences:** `apps/` is AGPL-3.0, `packages/` is Apache-2.0. Never copy app code into `packages/` (ADR 0016).

## Docs rules

- Docs say what is true now. When something changes, update the doc in the same change; no stale text with a
  note under it.
- Each real decision gets a record in `docs/adr/NNNN-title.md`.
- Before ending a session, update `docs/TODO.md` and append to `docs/SESSION-LOG.md`, unasked.
- Doc changes are committed with the code they describe.
- Names follow `docs/GLOSSARY.md`.
