# home

Three separate apps that anyone can install on their own computer. Each is a local server opened at
`localhost` on that computer and from the person's other devices over Tailscale, never exposed to the public
internet. They share one tactile design language and nothing else the user can see.

- **homepix**: photos and videos (faces, search, duplicates, organizing)
- **homedocs**: questions answered from one's own documents (local RAG)
- **homeview**: home camera viewer

Status: phases 0 (decisions), 1 (the design system) and 2 (homepix's skeleton) are done. Phase 3, homepix's
screens: the first slice, the timeline (add a library, indexing, the grid, the scrubber), is built and waits
for the owner's check. See `docs/ROADMAP.md`.

## Read at the start of every session, in this order

1. `docs/SESSION-LOG.md`: the last entry, which says the exact next step
2. `docs/TODO.md`
3. `docs/ROADMAP.md`
4. `docs/VISION.md`
5. Whatever the next step touches: `docs/ARCHITECTURE.md`, `docs/DESIGN-SYSTEM.md`,
   `docs/apps/<app>/REQUIREMENTS.md`, `docs/adr/`, `docs/GLOSSARY.md`

## Layout (see ADR 0001 and 0005)

```
packages/design/   tokens (one JSON source), textures, base components, the style page
packages/core/     shared Python: folders, the request gatekeeper, the Tailscale helper's supervisor, one copy
                   only, start with this computer, tray, start-up
packages/tailnet/  the Tailscale helper (Go, tsnet, tailnet only; ADR 0017)
apps/<app>/server/ the app's backend (FastAPI)
apps/<app>/web/    the app's web UI
docs/              the project's memory (see the reading order above)
```

So far: `packages/design`, `packages/core`, `packages/tailnet`, and `apps/homepix`.

## Running and testing

Node 24 and Go 1.27 come from mise (`mise.toml`); pnpm 10.12.1 from the `packageManager` field; Python 3.13
and its packages from uv (`pyproject.toml`, a workspace of `packages/core` and `apps/homepix/server`).

```bash
pnpm install && uv sync

pnpm --filter @home/design dev                      # the style page, http://localhost:4317
pnpm --filter @home/design test                     # tokens, textures, contrast, components (Vitest)
pnpm --filter @home/design typecheck
pnpm --filter @home/design exec playwright test     # screenshots and browser behaviour
pnpm --filter @home/design exec playwright test --update-snapshots   # after an intended look change; look at every image
```

`dist/` (generated tokens) and `textures/` (generated PNGs) are rebuilt by `test`, `dev` and `build:page`.

homepix, run from source (the helper and the web page are built first; it opens the browser and a tray icon):

```bash
(cd packages/tailnet && go build -o bin/home-tailnet .)
pnpm --filter @home/homepix-web build
uv run python -m homepix_server                      # http://localhost:47250
```

Formatting is automatic (ADR 0018): the pre-commit hook formats what you commit (ruff, Biome, gofmt).

```bash
pnpm format                                          # format and fix the whole repo
pnpm lint                                            # check it, as CI does
```

Tests:

```bash
(cd packages/tailnet && go test ./... && go vet ./...)
uv run pytest -q && uv run ruff check .              # core and homepix's server
pnpm --filter @home/homepix-web test                 # the page (Vitest)
pnpm --filter @home/homepix-web exec playwright test # the page in a browser, real server, fake helper:
                                                     # "e2e" on a small synthetic library, "speed" on
                                                     # 250,000 photos (the fixture is built once, ~35 s,
                                                     # into ~/.cache/homepix-dev). With `vite build --watch`
                                                     # running, add E2E_SKIP_BUILD=1
```

## Hard rules

- **Never view, open or read the owner's real photos or videos.** Visual checks use synthetic test images only.
- **Never enter `~/Pictures/.p`.** No listing, reading, sizing or touching it. Exclude it from every `find` and `du`.
- **No hover tooltips** in the UI. Information is visible text. Only an icon-only control may keep one, with
  the owner's approval.
- **No command-line tools for the apps** unless the owner asks for one.
- **Work on branches, never on main.** Commit as the work goes. When the owner approves the work and a pull
  request makes sense: push, open the PR, and once every check passes, **squash and merge** it (the owner's
  standing instruction, 2026-11-28). Otherwise push only when asked.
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
