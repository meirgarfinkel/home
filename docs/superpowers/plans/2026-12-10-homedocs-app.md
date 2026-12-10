# homedocs slice 2: the app's pages, as homepix Implementation Plan

> **For agentic workers:** Execute natively in this session (owner's standing choice). Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** homedocs runs as an app like homepix (tray, browser at localhost, the same page on the phone over Tailscale with a QR code) with the Ask, Add, Library, Settings and first-run pages.

**Architecture:** `__main__.py` starts the app with `home_core.launch.run_app`; `app.py` adds the API (ask, status, folders, left-out, documents upload) to the existing engine; the web UI is a Vite + React app in `apps/homedocs/web/` on `@home/design`, served from `web/dist`. Settings and the Added folder live in the app's data folder; the library is read-only except there.

**Tech Stack:** Python 3.13, FastAPI, uvicorn, pystray via `home_core`; React 19, Vite 8, Vitest, Playwright, `@home/design`.

**Spec:** `docs/superpowers/specs/2026-12-10-homedocs-app-design.md` (with `docs/apps/homedocs/REQUIREMENTS.md` and `docs/superpowers/specs/2026-12-08-homedocs-design.md`).

## Global Constraints

- Port: 47260 (homepix 47250; checked free in the ports list before use).
- Upload: chunks of 4 MB; a file over 500 MB is listed as too large (the indexer's MAX_FILE_MB of 100 still applies to indexing and is shown as "skipped, too big").
- Added folder name: `Added documents`, inside the data folder (`<data>/Added documents`), created at first run.
- No hover tooltips; touch targets at least 44 px; one main button per screen.
- Read-only: homedocs writes only in its data folder.
- Tests use synthetic documents only (`tests/samples.py`); never the owner's files.
- Licence headers `SPDX-License-Identifier: AGPL-3.0-or-later` on every new Python and TS file.

## Review Focus

1. A folder name or file path with non-ASCII characters or spaces → added, listed and searchable (test in Task 2, Task 4).
2. An upload whose file name already exists in the Added folder → a new name is chosen, nothing overwritten (Task 3).
3. An upload of the same bytes twice → reported "Already here", indexed once (Task 3).
4. A phone (tailnet visitor) calling an owner-only route (folders, settings, start with computer) → 403 (Task 2).
5. A folder removed while a question runs → the answer still returns, no crash (Task 2).

## Task 1: Start-up and access

**Files:**
- Create: `apps/homedocs/server/homedocs_server/__main__.py`, `apps/homedocs/server/homedocs_server/app.py`, `apps/homedocs/server/homedocs_server/homedocs-icon.png` (copied from homepix's icon, the same logo)
- Modify: `apps/homedocs/server/tests/conftest.py` (HOME_DATA_DIR per test)
- Test: `apps/homedocs/server/tests/test_app.py`

**Interfaces:**
- Consumes: `home_core.launch.run_app(app_name, preferred_port, make_asgi, icon, module=None, at_login=False, display_name=None)`; `home_core.launch.LaunchContext` (places, helper, secret, port, tailnet_host); `home_core.gatekeeper.visitor(request) -> Visitor(kind: "owner"|"tailnet")`.
- Produces: `create_app(ctx: LaunchContext, web_dir: Path | None, engine_factory) -> ASGIApp` (mounts the gatekeeper around FastAPI); `GET /api/status` returns `{"ready": bool, "tailnet_url": str|None}`; `main()` calls `run_app("homedocs", 47260, make_server, icon, display_name="HomeDocs")`.

- [ ] **Step 1: Write the failing test**

```python
def test_owner_gets_status(client_owner):
    r = client_owner.get("/api/status")
    assert r.status_code == 200 and "ready" in r.json()


def test_tailnet_visitor_gets_status(client_tailnet):
    assert client_tailnet.get("/api/status").status_code == 200
```

- [ ] **Step 2: Run it to see it fail**
Run: `uv run pytest apps/homedocs/server/tests/test_app.py -v`
Expected: FAIL (module not found).

- [ ] **Step 3: Implement** `app.py` (create_app mounting `Gatekeeper` around the FastAPI app, the same as homepix's `create_app`), `__main__.py` (`main()` as above, with `make_server(ctx)` building the engine over the data folder and the folders from settings).

- [ ] **Step 4: Run tests**: `uv run pytest apps/homedocs/server/tests/test_app.py -v` → PASS.

- [ ] **Step 5: Commit** `git add apps/homedocs/server && git commit -m "homedocs: start-up and access, as homepix"`.

## Task 2: Settings, folders and status API

**Files:**
- Create: `apps/homedocs/server/homedocs_server/settings.py` (load/save `settings.json` in the data folder: `folders: list[str]`, `left_out: list[str]`, `start_with_computer: bool`, `first_run_done: bool`), `apps/homedocs/server/homedocs_server/routes.py` (owner-only settings routes; status route)
- Test: `apps/homedocs/server/tests/test_settings.py`, `tests/test_routes.py`

**Interfaces:**
- Consumes: `Engine(data_dir, folders, left_out)` (existing); `Engine.index(should_stop, report)`.
- Produces: `Settings.load(path) -> Settings`, `Settings.save()`; routes: `GET /api/settings`, `POST /api/folders {path}` (owner, 403 for tailnet), `DELETE /api/folders {path}`, `POST /api/left-out {path}` / `DELETE /api/left-out {path}`, `GET /api/library` → `{folders: [{path, files, status, offline}], unreadable: [{name, why}], passages: int}`.

- [ ] **Step 1: Failing tests**: settings round-trip; adding a folder with a non-ASCII name persists and returns it; a tailnet visitor's POST /api/folders → 403; a removed folder's question still answers (engine ask on empty folders returns `empty`).
- [ ] **Step 2: Run, see FAIL.**
- [ ] **Step 3: Implement** settings.py and routes.py; reuse `Engine` via `ctx`; folder add also triggers `engine.index` in a background thread.
- [ ] **Step 4: Run tests → PASS.**
- [ ] **Step 5: Commit** "homedocs: settings, folders and the library's status".

## Task 3: Documents upload (phone and computer)

**Files:**
- Create: `apps/homedocs/server/homedocs_server/upload.py` (`save_upload(data_dir, name, chunks) -> UploadResult`), route `POST /api/documents/start`, `PUT /api/documents/{upload_id}/chunk`, `POST /api/documents/{upload_id}/done` in `routes.py`.
- Test: `tests/test_upload.py`.

**Interfaces:**
- Consumes: `Settings`, the Added folder path (`data_dir / "Added documents"`).
- Produces: `save_upload(...) -> {"name": str, "status": "saved"|"already_here"|"too_large"|"unsupported", "why": str|None}`.

- [ ] **Step 1: Failing tests**: same bytes twice → second is `already_here`; a name clash → renamed `name (2).pdf`, original kept; a file over 500 MB → `too_large` (test with a 501 MB sparse file, or a limit parameter); a `.exe` → `unsupported`.
- [ ] **Step 2: Run, see FAIL.**
- [ ] **Step 3: Implement** with chunk writes to a temp file then rename; hash check against the library's `file_hash`.
- [ ] **Step 4: Run tests → PASS.**
- [ ] **Step 5: Commit** "homedocs: adding documents from the phone".

## Task 4: The web app (pages on @home/design)

**Files:**
- Create: `apps/homedocs/web/` (`package.json` named `@home/homedocs-web`, `vite.config.ts`, `tsconfig.json`, `index.html`, `src/main.tsx`, `src/App.tsx`, `src/api.ts`, `src/Ask.tsx`, `src/Add.tsx`, `src/Library.tsx`, `src/Settings.tsx`, `src/FirstRun.tsx`, `src/app.css`); tests `src/*.test.tsx`.
- Modify: root `pnpm-workspace.yaml` (add the package, if not already matched by a glob).

**Interfaces:**
- Consumes: the routes in Tasks 1–3; `@home/design` components (Button, Pebble, Logo from `packages/design`).
- Produces: `api.ask(q)`, `api.library()`, `api.settings()`, `api.addFolder(path)`, `api.upload(files, onProgress)`.

- [ ] **Step 1: Failing Vitest tests**: Ask shows the answer, the 'may answer it' level and "your documents don't say" with the closest passages; Add uploads a file and shows "Ready to search"; First run goes through the three steps.
- [ ] **Step 2: Run, see FAIL** (`pnpm --filter @home/homedocs-web test`).
- [ ] **Step 3: Implement** the pages.
- [ ] **Step 4: Run tests and typecheck → PASS.**
- [ ] **Step 5: Commit** "homedocs: the app's pages".

## Task 5: Verification and docs

**Files:**
- Modify: `docs/apps/homedocs/REQUIREMENTS.md` (the rows for slice 2 done), `docs/ROADMAP.md` (slice 2), `docs/TODO.md`, `docs/SESSION-LOG.md`, `docs/ARCHITECTURE.md` (homedocs app layer), new ADR `docs/adr/0028-homedocs-app.md`.

- [ ] **Step 1: Run** `uv run pytest -q && uv run ruff check .` and `pnpm --filter @home/homedocs-web test && pnpm --filter @home/homedocs-web typecheck`.
- [ ] **Step 2: Run the app** from source against synthetic documents and check `/api/status` and the page loads on `localhost:47260`.
- [ ] **Step 3: Update docs** and commit "homedocs: slice 2 docs".
