# homepix Skeleton Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** homepix's real server with only the shared base (Tailscale helper, request check, tray, one copy only), opened at `localhost` and from the owner's phone over the tailnet, showing who is signed in.

**Architecture:** A Go helper (`packages/tailnet`) runs `tsnet` as the machine `homepix`, listens only on the tailnet, and proxies to the Python server on 127.0.0.1 with the visitor's identity (from `WhoIs`) and a per-run secret. `packages/core` (Python) holds what every app reuses: folders, the gatekeeper middleware, the helper supervisor, one-copy-only, autostart, tray and the start-up that ties them together. `apps/homepix` is a FastAPI server plus a two-screen React page on `packages/design`.

**Tech Stack:** Go 1.27 + `tailscale.com` v1.106.1 (`tsnet`); Python 3.13, `uv`, FastAPI, uvicorn, platformdirs, filelock, pystray, Pillow, segno, httpx, pytest, ruff; React 19, Vite 8, Vitest, Playwright, `@home/design`.

**Spec:** `docs/superpowers/specs/2026-11-28-phase2-homepix-skeleton-design.md` (and ADR 0011, 0013, 0015, 0016, 0017)

## Global Constraints

- Nothing listens anywhere but 127.0.0.1 (the server) and the tailnet (the helper's `ListenTLS`). Never Funnel, never `0.0.0.0` (ADR 0011, 0017).
- Licences (ADR 0016): `packages/**` Apache-2.0, `apps/**` AGPL-3.0; every source file starts with its SPDX line. Files adapted from the old homeview helper keep its MIT notice in `packages/tailnet/NOTICE`.
- No hover tooltips; information is visible text (CLAUDE.md). No `title` attributes.
- No command-line options for homepix (CLAUDE.md). It starts with `uv run python -m homepix_server`, no flags.
- Never read the owner's photos or their private folder; nothing in this phase touches photos.
- Header names: `Home-User-Login`, `Home-User-Name`, `Home-Device`, `Home-Helper-Secret`. Values are percent-encoded UTF-8.
- Helper events, one JSON object per line on stdout: `{"type":"needs-login","url":…}`, `{"type":"ready","url":"https://homepix.<tailnet>.ts.net"}`, `{"type":"error","message":…}`.
- Copy: "This computer" for the owner at `localhost`; "Signed in as <name>" and "on <device>" for tailnet visitors; the phone screen's steps are visible numbered text.
- Commit after each task on branch `phase2/homepix-skeleton` (the owner asked to proceed; commits stay on the branch until they say merge).

## Review Focus

1. **A forged identity.** A tailnet visitor or a program on the computer sends its own `Home-*` headers: the helper must strip them, and the server must ignore them without the right secret.
2. **A wrong `Host`** (DNS rebinding to 127.0.0.1, or the tailnet name without the secret): refused with 403.
3. **A display name with non-ASCII characters** ("Zoë", "李雷"): survives the header and shows correctly.
4. **The helper fails:** never signs in, crashes, or Tailscale is logged out later. The server keeps running at `localhost` and the phone screen says what's wrong in plain words.
5. **homepix started twice, or its port taken by another program:** the second start opens the browser on the running copy; a foreign program on the port makes homepix use another port, not fail.

---

### Task 1: Repo tooling and `packages/tailnet`, the Go helper

**Files:**
- Modify: `mise.toml` (add `go = "1.27"`), `pnpm-workspace.yaml` (add `"apps/*/web"`), `.gitignore` (add `packages/tailnet/bin/`, `.venv/`, `__pycache__/`, `apps/*/web/dist/`)
- Create: `apps/LICENSE` (AGPL-3.0 text from `https://www.gnu.org/licenses/agpl-3.0.txt`)
- Create: `packages/tailnet/go.mod`, `main.go`, `proxy.go`, `events.go`, `watch.go`, `NOTICE`
- Test: `packages/tailnet/proxy_test.go`, `events_test.go`, `watch_test.go`

**Interfaces:**
- Produces: binary `packages/tailnet/bin/home-tailnet` (`.exe` on Windows), built with `go build -o bin/home-tailnet .` from `packages/tailnet`.
- Flags (for the server, not people): `--state-dir`, `--target host:port`, `--hostname`. Env: `HOME_HELPER_SECRET` (required).
- Events and headers as in Global Constraints.

Start from `~/dev/homeview/apps/tunnel` (MIT). Keep: `cancelOnEOF`, `watchBackend`, `emit`, the login part of `waitUntilReady`, the `tsnet.Server` set-up. Drop: Funnel (`ListenFunnel`, `QueryFeature`, `FunnelConn`, client-address context), `X-Kasa-*`, `X-Forwarded-For`. Replace the listener with `srv.ListenTLS("tcp", ":443")`. Rename the `login` event to `needs-login`.

- [ ] **Step 1: Write the failing proxy tests** in `proxy_test.go`, using `newProxy(target *url.URL, secret string, whois whoisFunc) http.Handler` where `type whoisFunc func(ctx context.Context, remoteAddr string) (identity, error)` and `type identity struct{ Login, Name, Device string }`:
  - `TestProxyAddsIdentityAndSecret`: backend sees `Home-User-Login: zoe%40example.com`, `Home-User-Name`, `Home-Device`, `Home-Helper-Secret: s3cret`.
  - `TestProxyStripsForgedHomeHeaders`: a request carrying `Home-User-Login: evil@x` and `Home-Helper-Secret: guess` reaches the backend with only the helper's values.
  - `TestProxyPercentEncodesNames`: `Name: "Zoë 李雷"` arrives as `Zo%C3%AB%20%E6%9D%8E%E9%9B%B7`.
  - `TestProxyRefusesWhenWhoIsFails`: whois error → 403, backend never called.
  - `TestProxyKeepsHost` and `TestProxyPassesWebSocketUpgrade`: adapted from the old file.
  - Copy `watch_test.go` as is; `events_test.go`: `emit` writes one line `{"type":"ready","url":"https://x"}`.
- [ ] **Step 2: Run** `cd packages/tailnet && go test ./...`. Expected: FAIL (`newProxy` undefined / wrong signature).
- [ ] **Step 3: Implement** `proxy.go` (`httputil.ReverseProxy` with `Rewrite`: `SetURL`, keep `Host`, delete every inbound header whose name starts with `Home-`, set the four headers with `url.PathEscape`), `events.go`, `watch.go`, and `main.go` (production `whois` wraps `lc.WhoIs(ctx, remoteAddr)`: `UserProfile.LoginName`, `UserProfile.DisplayName`, `Node.ComputedName`). `go.mod`: module `home/tailnet`, `go 1.27`, `require tailscale.com v1.106.1`; run `go mod tidy`. `NOTICE` carries the homeview MIT copyright and lists the adapted files. SPDX `Apache-2.0` on each file.
- [ ] **Step 4: Run** `go test ./... && go vet ./... && go build -o bin/home-tailnet .`. Expected: PASS, binary exists.
- [ ] **Step 5: Commit** `feat(tailnet): Tailscale helper, tailnet only, with identity from WhoIs`.

### Task 2: `packages/core`: places and the gatekeeper

**Files:**
- Create: `pyproject.toml` (root: uv workspace, members `packages/core`, `apps/homepix/server`; ruff and pytest settings like old homepix), `.python-version` (`3.13`)
- Create: `packages/core/pyproject.toml` (name `home-core`, Apache-2.0), `packages/core/home_core/__init__.py`, `places.py`, `gatekeeper.py`
- Test: `packages/core/tests/test_places.py`, `test_gatekeeper.py`

**Interfaces:**
- `Places(app_name: str)` with `.data_dir: Path`, `.tailscale_dir: Path` (`data_dir / "tailscale"`), `.instance_file: Path`; directories created on first access. Uses `platformdirs.user_data_dir(app_name, appauthor=False)`; tests set it with `HOME_DATA_DIR` env override (for tests only).
- `@dataclass(frozen=True) class Visitor: kind: Literal["owner", "tailnet"]; login: str | None; name: str | None; device: str | None`
- `class Gatekeeper` (ASGI): `Gatekeeper(app, *, secret: str, port: Callable[[], int], tailnet_host: Callable[[], str | None])`. Sets `scope["state"]["visitor"]`. `visitor(request) -> Visitor`.

- [ ] **Step 1: Write the failing tests** with Starlette's `TestClient` around a tiny app returning the visitor:
  - `localhost:<port>` and `127.0.0.1:<port>` from 127.0.0.1 → `owner`; `Home-*` headers on such a request are ignored.
  - Tailnet host + correct secret → `tailnet` with percent-decoded `login`, `name`, `device` ("Zoë 李雷" round-trips).
  - Tailnet host without the secret, or with a wrong one → 403. Correct secret with `Host: localhost` → 403.
  - `Host: evil.example` → 403; `Host: localhost:<other port>` → 403.
  - Non-127.0.0.1 client → 403.
  - `POST` with `Origin: https://evil.example` → 403; with the request's own origin → 200; `GET` without `Origin` → 200.
  - `Places("homepix")` puts folders under `HOME_DATA_DIR` and creates them.
- [ ] **Step 2: Run** `uv run pytest packages/core -q`. Expected: FAIL (module not found).
- [ ] **Step 3: Implement.** Compare secrets with `hmac.compare_digest`. A 403 body is plain text naming the reason ("Wrong address").
- [ ] **Step 4: Run** `uv run pytest packages/core -q && uv run ruff check packages/core`. Expected: PASS.
- [ ] **Step 5: Commit** `feat(core): app folders and the request gatekeeper`.

### Task 3: `packages/core`: the helper supervisor

**Files:**
- Create: `packages/core/home_core/helper.py`
- Test: `packages/core/tests/test_helper.py`, `packages/core/tests/fake_helper.py` (a Python script that prints events from its argv script and exits or waits on stdin)

**Interfaces:**
- `@dataclass(frozen=True) class HelperStatus: state: Literal["off", "starting", "needs-login", "ready", "error"]; url: str | None = None; message: str | None = None`
- `class Helper: __init__(self, command: list[str], env: dict[str, str]); start() -> None; stop() -> None; status: HelperStatus (property)`
- `find_helper() -> Path | None`: next to `sys.executable` when frozen, else `<repo>/packages/tailnet/bin/home-tailnet[.exe]`; `None` if missing (status then `error`, "The Tailscale part of homepix is missing.").

- [ ] **Step 1: Write the failing tests** (the fake helper via `sys.executable fake_helper.py …`):
  - Events `needs-login` then `ready` move `status` to `needs-login` (with url) then `ready` (with url).
  - An `error` event sets `state="error"` with the message.
  - The process exiting on its own is restarted (status back to `starting`), at most 5 times in a minute, then `error` "The Tailscale part of homepix keeps stopping."
  - `stop()` closes stdin and the process exits within 5 s (the fake exits on stdin EOF); `status` is `off`.
  - A non-JSON line on stdout is ignored.
  - `find_helper()` returns `None` when the binary is absent (patched repo root).
- [ ] **Step 2: Run** `uv run pytest packages/core/tests/test_helper.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement** with `subprocess.Popen(stdin=PIPE, stdout=PIPE, stderr=log file in data_dir)` and a reader thread; status guarded by a lock.
- [ ] **Step 4: Run** the tests. Expected: PASS.
- [ ] **Step 5: Commit** `feat(core): run and watch the Tailscale helper`.

### Task 4: `packages/core`: one copy only, autostart, tray, start-up

**Files:**
- Create: `packages/core/home_core/instance.py`, `autostart.py`, `tray.py`, `launch.py`
- Test: `packages/core/tests/test_instance.py`, `test_autostart.py`, `test_launch.py`

**Interfaces:**
- `claim(places: Places, app_name: str, preferred_port: int) -> Claim | Running`: `Claim(port, release)` when this is the first copy (holds a `filelock` on `instance_file.with_suffix(".lock")`, writes `{"pid","port"}`, picks `preferred_port` or a free one if taken); `Running(url)` when another copy holds the lock and answers `GET /api/health` with `{"app": app_name}`.
- `autostart.enabled(app_name) -> bool`, `autostart.set(app_name, command: list[str], on: bool)`: Linux `$XDG_CONFIG_HOME/autostart/<app>.desktop` (default `~/.config`); Windows `HKCU\Software\Microsoft\Windows\CurrentVersion\Run` value `<app>`.
- `tray.run(app_name, icon: PIL.Image, items: list[TrayItem])` with `TrayItem(label, action, checked: Callable[[], bool] | None)`; blocks until Quit.
- `launch.run_app(app_name: str, preferred_port: int, make_asgi: Callable[[LaunchContext], ASGIApp], icon: Image) -> None` where `LaunchContext(places, helper, secret, port, tailnet_host: Callable)`. Order: claim (if `Running`, open its URL and return) → secret (`secrets.token_urlsafe(32)`) → helper (`--hostname app_name --state-dir places.tailscale_dir --target 127.0.0.1:port`) → uvicorn on `127.0.0.1:port` in a thread → open browser → tray (Open, Use on your phone → `/phone`, Start with this computer, Quit) → on Quit: stop helper, stop uvicorn, release.

- [ ] **Step 1: Write the failing tests:**
  - `claim` twice in one test (second sees `Running` from a stub health server); a foreign listener on the preferred port → `Claim` with another port.
  - Linux autostart writes and removes the `.desktop` file under a temp `XDG_CONFIG_HOME`; Windows tests `skipif(sys.platform != "win32")`.
  - `run_app` with a fake helper, `tray.run` patched to return at once, `webbrowser.open` patched: the server answered `/api/health` on 127.0.0.1 only, the browser was opened at `http://localhost:<port>/`, and the helper was stopped.
- [ ] **Step 2: Run** `uv run pytest packages/core -q`. Expected: FAIL.
- [ ] **Step 3: Implement.** uvicorn: `Config(app, host="127.0.0.1", port=port)`, `Server.run` in a thread, `should_exit` on quit.
- [ ] **Step 4: Run** `uv run pytest packages/core -q && uv run ruff check packages/core`. Expected: PASS.
- [ ] **Step 5: Commit** `feat(core): one copy only, start with this computer, tray, start-up`.

### Task 5: `apps/homepix/server`

**Files:**
- Create: `apps/homepix/server/pyproject.toml` (name `homepix-server`, AGPL-3.0, depends on `home-core`), `homepix_server/__init__.py`, `app.py`, `__main__.py`, `icon.png` (generated, the terracotta accent on a round pebble; no photo)
- Test: `apps/homepix/server/tests/test_app.py`

**Interfaces:**
- `create_app(ctx: LaunchContext, web_dir: Path | None) -> FastAPI` wrapped in `Gatekeeper`.
- `GET /api/health` → `{"app": "homepix"}`.
- `GET /api/me` → `{"kind": "owner"}` or `{"kind": "tailnet", "name", "login", "device"}`.
- `GET /api/phone` (owner only, else 403) → `{"state", "signInUrl", "address", "message"}` from `HelperStatus`.
- `GET /api/qr?for=tailscale|address` (owner only) → SVG (`segno`, the address QR only when `ready`; `tailscale` → `https://tailscale.com/download`).
- Everything else: files from `web_dir` (`apps/homepix/web/dist`), `index.html` for unknown paths.
- `__main__`: `run_app("homepix", 47250, …)`.

- [ ] **Step 1: Write the failing tests** (Starlette `TestClient` with a stub `LaunchContext` and a fake helper status): `/api/me` for owner and tailnet (non-ASCII name); `/api/phone` in each helper state and 403 for a tailnet visitor; `/api/qr` returns `image/svg+xml` and 409 for `address` before `ready`; `/` serves `index.html` from a temp `web_dir`.
- [ ] **Step 2: Run** `uv run pytest apps/homepix/server -q`. Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** `uv run pytest -q && uv run ruff check .`. Expected: PASS.
- [ ] **Step 5: Commit** `feat(homepix): server skeleton: who's here, phone set-up, QR codes`.

### Task 6: `apps/homepix/web`

**Files:**
- Create: `apps/homepix/web/package.json` (`@home/homepix-web`, private, AGPL-3.0, depends on `@home/design` `workspace:*`), `index.html`, `vite.config.ts` (proxy `/api` to `127.0.0.1:47250`, `outDir dist`), `tsconfig.json`, `vitest.config.ts`, `src/main.tsx`, `src/App.tsx`, `src/Who.tsx`, `src/Phone.tsx`, `src/api.ts`, `src/app.css`
- Test: `apps/homepix/web/test/who.test.tsx`, `test/phone.test.tsx`

**Interfaces:**
- Consumes the API from Task 5 and `@home/design` (`Bar`, `Button`, `Pebble`, `ProgressLine`, base CSS, `applyTheme("system")`).
- Screens: path `/` → `Who`; `/phone` → `Phone` (owner only; a tailnet visitor sees `Who`).

- [ ] **Step 1: Write the failing tests** with a mocked `fetch`:
  - `Who`: owner → "This computer"; tailnet → "Signed in as Zoë 李雷" and "on Zoë's Pixel".
  - `Phone`: `needs-login` → a "Sign in with Tailscale" link to `signInUrl`; `ready` → step 1 "Install Tailscale on your phone" with its QR, step 2 "Open homepix on your phone" with the address as text and its QR; `starting` → "Connecting to Tailscale…" with an indeterminate `ProgressLine`; `error` → the message as text.
  - No element has a `title` attribute.
- [ ] **Step 2: Run** `pnpm --filter @home/homepix-web test`. Expected: FAIL.
- [ ] **Step 3: Implement.** A `Bar` with the app name and a Button to switch screens; no router library (two paths, `history.pushState`).
- [ ] **Step 4: Run** `pnpm --filter @home/homepix-web test && pnpm --filter @home/homepix-web typecheck && pnpm --filter @home/homepix-web build`. Expected: PASS; `dist/index.html` exists.
- [ ] **Step 5: Commit** `feat(homepix): web page: who's here and Use on your phone`.

### Task 7: Run from source end to end, CI, docs

**Files:**
- Create: `apps/homepix/web/e2e/skeleton.spec.ts`, `apps/homepix/web/playwright.config.ts` (webServer: build the web page, build the Go helper, start homepix with `HOME_DATA_DIR` in a temp folder and a fake-helper override env `HOME_HELPER_COMMAND` used only by tests)
- Create: `.github/workflows/homepix.yml` (Go: test, vet; Python: uv sync, ruff, pytest; web: test, typecheck, build, Playwright)
- Modify: `CLAUDE.md` (status, layout, run and test commands), `docs/ARCHITECTURE.md` (what exists), `docs/ROADMAP.md` (phase 2 built, waiting for the phone check), `docs/TODO.md`, `docs/SESSION-LOG.md`

- [ ] **Step 1: Write the failing e2e test:** `http://localhost:<port>/` shows "This computer"; `/phone` shows the fake helper's sign-in link; `curl`-style request to `http://<this machine's LAN IP>:<port>/` fails to connect (skipped when no LAN IP).
- [ ] **Step 2: Run** `pnpm --filter @home/homepix-web exec playwright test`. Expected: FAIL until the wiring is complete.
- [ ] **Step 3: Wire it:** `HOME_HELPER_COMMAND` (tests only) replaces `find_helper()`; docs updated with how to run from source: build the helper, build the web page, `uv run python -m homepix_server`.
- [ ] **Step 4: Run everything:** `go test ./...` in `packages/tailnet`, `uv run pytest -q`, `uv run ruff check .`, `pnpm -r test`, `pnpm -r typecheck`, both Playwright suites. Expected: all PASS.
- [ ] **Step 5: Commit** `feat(homepix): run from source end to end; CI; docs`.

### Task 8: The owner's check (by hand, not code)

The phase's "Done when" can only be checked by the owner with their phone and Tailscale account. Claude starts homepix from source on the owner's Linux machine and walks them through:

1. Tray icon appears; the browser opens at `localhost` showing "This computer".
2. Use on your phone → Sign in with Tailscale (the owner signs in) → the page shows the two QR codes.
3. Phone: install Tailscale, sign in with the same account; switch Wi-Fi off; scan the second QR; homepix shows "Signed in as <owner>" "on <phone>".
4. Tailscale off on the phone: the address doesn't open. From another computer on the home Wi-Fi: `http://<Linux machine's IP>:47250` doesn't open.
5. The owner says how it feels. Results go in the session log; phase 2 is marked done in ROADMAP only after this.
