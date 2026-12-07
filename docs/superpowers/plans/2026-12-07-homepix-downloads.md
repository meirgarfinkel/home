# homepix: the downloads Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `HomePix-x86_64.AppImage` and `HomePixSetup.exe` (version 0.1.0), each holding everything homepix needs,
built and checked locally (Linux, in containers) and on GitHub (Windows).

**Architecture:** PyInstaller one-folder builds of `homepix_server` with the web page, the Go helper and ExifTool
beside the executable; the AppImage wraps that folder (built in AlmaLinux 9), Inno Setup wraps it on Windows. A
`--self-test` proves each build. The server gains owner-only Quit and Start with this computer (the ☰ menu), and
learns where its bundled files are when frozen.

**Tech Stack:** Python 3.13, PyInstaller, appimagetool, Podman, Inno Setup 6, GitHub Actions, Go 1.27 (helper),
React (the ☰ menu), ExifTool (pinned).

**Spec:** `docs/superpowers/specs/2026-12-07-homepix-downloads-design.md`. Prior art, read only, never modified:
`~/dev/homepix/packaging/` (`homepix.spec`, `homepix.iss`, `build_in_container.sh`, `containers/build.Containerfile`,
`build_linux.sh`, `smoke_test.sh`, `bundle_exiftool.sh`, `bundle_exiftool.ps1`, `build_windows.bat`) and
`~/dev/homepix/.github/workflows/build.yml`.

## Global Constraints

- Version **0.1.0** (the first download), in one place: `homepix_server.__version__` (and `pyproject.toml`'s `version`, kept equal
  by a test). Release tag and name: **`homepix-0.1.0`** (like `homepix-android-0.3`); the workflow refuses a tag
  that doesn't match `__version__`.
- Linux: x86_64, built in **AlmaLinux 9 (glibc 2.34)**; the build fails if any bundled library needs newer.
  Self-tested on Debian 12, Ubuntu 22.04 and 24.04, Fedora, Arch.
- Windows 10 and 11: per-user install, no admin; a new AppId (a fresh GUID, fixed from then on), folder `{localappdata}\Programs\HomePix`, `HomePix.exe`; desktop shortcut optional.
- Nothing listens beyond 127.0.0.1 and the helper's tailnet (ADR 0011). Self-tests never use the person's data
  folder (`HOME_DATA_DIR` set to a throwaway one).
- `apps/` is AGPL-3.0, `packages/` Apache-2.0 (ADR 0016): packaging lives in `apps/homepix/packaging/`; every new
  source file carries its SPDX line.
- No hover tooltips; visible text. "No command-line tools for the apps": `--self-test` and `--at-login` are for
  builds and the login entry only, never shown to people.
- Generic names only in tests and docs. Never read the owner's real photos or private folder.
- Shown words: "Start with this computer", "Quit HomePix" (the ☰ menu); the tray's items unchanged.

## Review Focus

1. **Start with this computer from the AppImage** must write `$APPIMAGE`, not the temporary mount path; a login
   entry pointing into `/tmp/.mount_*` fails at the next login. (Task 2 test.)
2. **Quit from a phone**: owner-only, so a tailnet request is refused (403), never stops the app. (Task 3 test.)
3. **No tray on the desktop** (plain GNOME, no display for pystray): the app must keep running and be quittable
   from the ☰ menu, not crash or exit at once. (Task 2 test.)
4. **Paths with spaces and non-ASCII** (Windows user names, `C:\Users\Ann Lee\…`): the login entry, the helper and
   ExifTool must start from such an install path. (Task 2 and Task 7 tests.)

---

### Task 0: Remove the old homepix's bring-in code

The owner (2026-12-07): no legacy or transition code for the old apps in this repo; only the owner ever installed
the old HomePix, and their data was brought in long ago. What it brought in stays in the owner's index as data;
only the code that reads the old app's files goes. "Ported from the old homepix" provenance comments stay.

**Files:**
- Delete: `apps/homepix/server/homepix_server/oldapp.py`, `apps/homepix/server/homepix_server/search/oldlibrary.py`,
  `apps/homepix/server/tests/test_oldapp.py`, `apps/homepix/server/tests/test_search_oldlibrary.py`
- Modify: `__main__.py` (no `old_settings`, no `oldapp` calls), `indexer.py` (`Indexer.__init__` loses
  `old_settings`; no carry-over in its pass), `app.py` (no `oldlibrary.bring_in*` calls; the models comment),
  `people/reader.py` (`_ready_libraries`: every library folder whose drive is plugged in, no `oldapp-faces` gate),
  `incoming.py` (`OLD_UNDONE` and its use go), `db.py` (the two `oldapp-*` kv deletes go), and the tests that pass
  `old_settings` or set `oldapp-*` keys (`test_people_reader.py`, `test_db.py`, any other `grep -rn oldapp` finds)
- Docs: `docs/adr/0023-search.md` (the old app's knowledge was brought in once; the code that did it is gone —
  said as what is true now), `docs/ARCHITECTURE.md`, `docs/GLOSSARY.md` and the TODO lines about bringing in

**Interfaces:**
- Produces: `Indexer(index, thumbs_dir, views_dir=None)`; `incoming._history` unchanged in shape (a leftover
  `import_seen.op_id = -1` row in the owner's index now counts as "dealt", like any seen file with no undone op).

- [ ] **Step 1: Write the failing test**: `test_people_reader.py::test_reads_library_without_any_marker` (a new
  library folder, no kv keys at all: `_ready_libraries()` includes it); `test_incoming.py::test_leftover_minus_one_row_is_dealt`
  (an `import_seen` row with `op_id = -1`: `_history` returns `"dealt"`).
- [ ] **Step 2: Run** `uv run pytest -q apps/homepix/server/tests/test_people_reader.py apps/homepix/server/tests/test_incoming.py`: the first FAILS.
- [ ] **Step 3: Remove** the code and tests listed; `grep -rn -i -E "oldapp|oldlibrary|OLD_UNDONE|old_settings" apps packages`
  finds nothing.
- [ ] **Step 4: Run** `uv run pytest -q && uv run ruff check .` and the web e2e (`pnpm --filter @home/homepix-web exec playwright test`): PASS.
- [ ] **Step 5: Commit** `homepix: remove the old homepix's bring-in code (the owner's call)`.

### Task 1: Version and the bundled files' places

**Files:**
- Modify: `apps/homepix/server/homepix_server/__init__.py`, `apps/homepix/server/pyproject.toml`
- Create: `apps/homepix/server/homepix_server/bundle.py`
- Modify: `apps/homepix/server/homepix_server/__main__.py` (WEB_DIR, ICON through `bundle`),
  `apps/homepix/server/homepix_server/media/exiftool.py` (`_command`: bundled copy first)
- Test: `apps/homepix/server/tests/test_bundle.py`

**Interfaces:**
- Produces: `homepix_server.__version__ = "0.1.0"`; `bundle.root() -> Path` (frozen: `Path(sys.executable).parent`;
  from source: the repo paths); `bundle.web_dir() -> Path` (frozen: `root()/"web"`; source: `apps/homepix/web/dist`);
  `bundle.exiftool() -> list[str] | None` (frozen Linux: `[root()/"exiftool"/"exiftool"]` run by its bundled Perl as
  the ported `bundle_exiftool.sh` lays it out; frozen Windows: `[root()/"exiftool"/"exiftool.exe"]`; else None).
  Order in `exiftool._command`: `HOMEPIX_EXIFTOOL`, then `bundle.exiftool()` if its file exists, then the PATH.

- [ ] **Step 1: Write the failing tests**: `test_version_matches_pyproject` (reads `pyproject.toml`'s version,
  equals `__version__ == "0.1.0"`); `test_web_dir_from_source` (ends with `apps/homepix/web/dist`);
  `test_frozen_places` (monkeypatch `sys.frozen = True`, `sys.executable = tmp/"HomePix"`: `web_dir() == tmp/"web"`,
  and with `tmp/"exiftool"/"exiftool"` created, `exiftool._command()` returns it ahead of the PATH);
  `test_env_exiftool_wins` (`HOMEPIX_EXIFTOOL` set beats a bundled copy).
- [ ] **Step 2: Run** `uv run pytest -q apps/homepix/server/tests/test_bundle.py`: FAIL (no `bundle`).
- [ ] **Step 3: Implement** the interfaces above; `__main__.py` uses `bundle.web_dir()`.
- [ ] **Step 4: Run** the same: PASS; then `uv run pytest -q`: PASS.
- [ ] **Step 5: Commit** `homepix: a version, and where a built download keeps its files`.

### Task 2: Core start-up for a built download

**Files:**
- Modify: `packages/core/home_core/launch.py`, `packages/core/home_core/tray.py`, `packages/core/home_core/helper.py`
- Test: `packages/core/tests/test_launch.py`, `packages/core/tests/test_helper.py`

**Interfaces:**
- Produces: `start_command(module: str) -> list[str]`: frozen with `APPIMAGE` set → `[os.environ["APPIMAGE"],
  "--at-login"]`; frozen otherwise `[sys.executable, "--at-login"]`; source unchanged.
- `LaunchContext` gains `quit: Callable[[], None]` and `autostart: Autostart` (fields with defaults, so the tests'
  existing `LaunchContext(...)` calls still work: a no-op quit and an `Autostart` that reports off).
  `Autostart` (frozen dataclass in `launch.py`): `enabled() -> bool`, `set(on: bool) -> None`, wrapping
  `autostart.enabled/set(app_name, start_command(...), on)`. The tray's item uses the same object.
- `tray.run(app_name, icon, items, stop: threading.Event) -> None`: returns when a quitting item is chosen or
  `stop` is set (a watcher thread calls `icon.stop()`); if pystray can't start (no display, an exception from
  `Icon.run`), it logs one line and waits on `stop` instead. `run_app` makes the `Event`; `ctx.quit` sets it.
- `Helper._spawn` passes `creationflags=subprocess.CREATE_NO_WINDOW` on Windows.

- [ ] **Step 1: Write the failing tests**: `test_start_command_appimage` (frozen, `APPIMAGE=/home/ann/Apps/HomePix-x86_64.AppImage`
  → that path first, `--at-login` second; never `sys.executable`); `test_start_command_frozen_with_spaces`
  (`sys.executable = "C:\\Users\\Ann Lee\\AppData\\Local\\Programs\\HomePix\\HomePix.exe"` survives `autostart`'s
  quoting: on Linux the `.desktop` Exec line round-trips; on Windows `list2cmdline` quotes it);
  `test_tray_without_display_waits_for_stop` (pystray's `Icon.run` patched to raise; `tray.run` returns only after
  `stop.set()`); `test_quit_sets_stop` (a `LaunchContext.quit` from `run_app`'s wiring stops `tray.run`, using the
  fake helper as `test_launch.py` already does); `test_helper_no_window_on_windows` (monkeypatch `sys.platform`
  and `subprocess.Popen` to capture kwargs: `creationflags == CREATE_NO_WINDOW`, skipped where the constant
  doesn't exist).
- [ ] **Step 2: Run** `uv run pytest -q packages/core`: the new tests FAIL.
- [ ] **Step 3: Implement** the interfaces above.
- [ ] **Step 4: Run** `uv run pytest -q`: PASS.
- [ ] **Step 5: Commit** `core: start at login from the AppImage, Quit from the page, no tray needed`.

### Task 3: The server's app routes

**Files:**
- Modify: `apps/homepix/server/homepix_server/app.py`
- Test: `apps/homepix/server/tests/test_app.py`

**Interfaces:**
- Consumes: `ctx.quit`, `ctx.autostart` (Task 2), `__version__` (Task 1), `owner_only`.
- Produces, all owner-only (403 "Only on the computer HomePix runs on." otherwise):
  `GET /api/app` → `{"version": "0.1.0", "startWithComputer": bool}`;
  `PUT /api/app/start-with-computer` body `{"on": bool}` → the same shape as `GET /api/app`;
  `POST /api/app/quit` → `{"ok": true}`, calling `ctx.quit()` after the response is sent (a background task).

- [ ] **Step 1: Write the failing tests**: `test_app_info_owner` (version and the fake autostart's state);
  `test_start_with_computer_toggles` (PUT on then off; the fake `Autostart` records `[True, False]`);
  `test_quit_owner_calls_quit`; `test_app_routes_refuse_tailnet` (each of the three from a tailnet visitor → 403,
  quit not called, autostart not set).
- [ ] **Step 2: Run** `uv run pytest -q apps/homepix/server/tests/test_app.py`: FAIL (404).
- [ ] **Step 3: Implement** the routes.
- [ ] **Step 4: Run** `uv run pytest -q`: PASS.
- [ ] **Step 5: Commit** `homepix: the computer's own app routes (version, start with this computer, quit)`.

### Task 4: Quit and Start with this computer in the ☰ menu

**Files:**
- Modify: `apps/homepix/web/src/timeline/AppMenu.tsx`, `apps/homepix/web/src/App.tsx` (or where the menu's
  handlers live), `apps/homepix/web/src/api.ts`
- Create: `apps/homepix/web/src/Stopped.tsx` (the page after Quit)
- Test: `apps/homepix/web/src/timeline/AppMenu.test.tsx`, `apps/homepix/web/e2e/skeleton.spec.ts`

**Interfaces:**
- Consumes: Task 3's routes.
- Produces: owner only, a third section `{ id: "computer" }` in the menu, after history:
  `{ id: "start", label: "Start with this computer", description: on ? "On" : "Off" }` (choosing it flips it and
  the description follows the server's answer) and `{ id: "quit", label: "Quit HomePix" }`. Quit opens the
  design system's `Dialog`: title "Quit HomePix?", text "Phones can't reach HomePix until it's started again on
  this computer.", buttons "Cancel" and "Quit". After Quit the page shows `Stopped`: "HomePix has stopped." and
  "Start it again from the applications menu." (no buttons; the server is gone).

- [ ] **Step 1: Write the failing tests**: Vitest: the section is absent for a tailnet visitor; present for the
  owner with "Off"/"On" from props; choosing Start calls the handler. Playwright (skeleton): owner opens ☰ →
  "Start with this computer" shows "Off", choosing it shows "On" (the e2e server's autostart is the fake
  `Autostart` — `serve_for_e2e.py` passes one that only records); "Quit HomePix" → dialog → Cancel leaves the
  page; Quit → "HomePix has stopped." (the e2e server's `quit` is a no-op that records).
- [ ] **Step 2: Run** `pnpm --filter @home/homepix-web test` and the e2e spec: FAIL.
- [ ] **Step 3: Implement**, following the menu's existing look (a line between sections) and DESIGN-SYSTEM.
- [ ] **Step 4: Run** both, plus `pnpm --filter @home/homepix-web typecheck` and `pnpm lint`: PASS.
- [ ] **Step 5: Commit** `homepix: Quit and Start with this computer in the menu, for desktops with no tray`.

### Task 5: The AppImage's menu entry

**Files:**
- Create: `apps/homepix/server/homepix_server/menu_entry.py`
- Modify: `apps/homepix/server/homepix_server/__main__.py` (calls it before `run_app` when `APPIMAGE` is set)
- Test: `apps/homepix/server/tests/test_menu_entry.py`

**Interfaces:**
- Produces: `write(appimage: str, icon_src: Path, data_dir: Path) -> None`: writes
  `$XDG_DATA_HOME/applications/homepix.desktop` (default `~/.local/share`) with `Name=HomePix`,
  `Exec="<appimage>"`, `TryExec=<appimage>`, `Icon=<data_dir>/homepix-icon.png` (copied there),
  `Categories=Graphics;Photography;Viewer;`; rewritten only if its text differs (moving the AppImage rewrites it).
  Failures are logged, never stop the start.

- [ ] **Step 1: Write the failing tests**: `test_written_once` (written; a second call leaves its mtime);
  `test_moved_appimage_rewrites` (a new path → new `Exec`/`TryExec`); `test_path_with_spaces_quoted`
  (`/home/ann/My Apps/HomePix-x86_64.AppImage` in `Exec` is double-quoted); `test_unwritable_is_quiet`
  (read-only folder: no exception).
- [ ] **Step 2: Run** `uv run pytest -q apps/homepix/server/tests/test_menu_entry.py`: FAIL.
- [ ] **Step 3: Implement**.
- [ ] **Step 4: Run** `uv run pytest -q`: PASS.
- [ ] **Step 5: Commit** `homepix: the AppImage puts HomePix in the applications menu`.

### Task 6: The self-test

**Files:**
- Create: `apps/homepix/server/homepix_server/selftest.py` (it makes its own test image with Pillow, with an
  EXIF date, in the throwaway folder)
- Modify: `apps/homepix/server/homepix_server/__main__.py` (`--self-test` → `sys.exit(selftest.run())`)
- Test: `apps/homepix/server/tests/test_selftest.py`

**Interfaces:**
- Produces: `selftest.run() -> int`: sets `HOME_DATA_DIR` to a new temp folder unless already set (CI passes one
  holding `homepix/models/` to check the models); imports onnxruntime, cv2, pillow_heif; starts the real ASGI app
  with uvicorn on a free 127.0.0.1 port in a thread (no helper start, no tray, no browser); fetches `/` (200 and
  HTML with the built page's root element) and `/api/health` (`{"app": "homepix"}`); ExifTool through
  `exiftool()` reads the made image's `DateTimeOriginal`; if the models folder has files, loads the search model
  and the face models; runs the helper (`find_helper()`, or `HOME_HELPER_COMMAND`) with `--version` (exit 0);
  prints one line per check and `SELF-TEST OK`, returns 0; on any failure prints `SELF-TEST FAILED: <check>:
  <error>` and returns 1. Under 60 s without models.

- [ ] **Step 1: Write the failing tests**: `test_selftest_passes_from_source` (with the repo's `web/dist` built
  — skip if absent — ExifTool on the PATH, and `HOME_HELPER_COMMAND` pointing at `packages/core/tests/fake_helper.py`
  made to answer `--version`: returns 0, output ends `SELF-TEST OK`); `test_selftest_reports_missing_exiftool`
  (`HOMEPIX_EXIFTOOL=/nonexistent`: returns 1, `SELF-TEST FAILED: exiftool`); `test_selftest_never_uses_real_data`
  (records `Places.root_for("homepix")` during the run: under the temp folder).
- [ ] **Step 2: Run**: FAIL.
- [ ] **Step 3: Implement** (and `fake_helper.py` answers `--version` if it doesn't already).
- [ ] **Step 4: Run** `uv run pytest -q`: PASS.
- [ ] **Step 5: Commit** `homepix: --self-test, for the downloads' checks`.

### Task 7: The server on Windows (CI)

**Files:**
- Modify: `.github/workflows/homepix.yml` (a `python-windows` job on `windows-latest`: uv, ExifTool via
  `choco install exiftool` or the pinned zip, `uv sync --frozen`, `uv run pytest -q`)
- Modify: whatever it turns up (known: "Show in folder" with spaces in the path, `views.py`)
- Test: existing tests, plus `test_views.py::test_show_in_folder_path_with_spaces` (Windows: the `explorer`
  command is `["explorer", "/select,", path]` as separate args, so a path with spaces stays one)

- [ ] **Step 1: Add the job** and the spaces test; push the branch; read the run.
- [ ] **Step 2: Fix each failure** at its cause (paths, `os.sep`, file locking, Recycle Bin, `drives.identify`,
  `winreg` autostart); a test that can't apply on Windows is skipped with its reason, not deleted.
- [ ] **Step 3: Run** until the job is green, and `uv run pytest -q` stays green on Linux.
- [ ] **Step 4: Commit** each fix with what it fixes; the last `homepix: the server's tests on Windows`.

### Task 8: The Linux AppImage, built and checked locally

**Files:**
- Create in `apps/homepix/packaging/` (AGPL SPDX lines): `entry.py` (calls `homepix_server.__main__.main()`),
  `homepix.spec`, `Containerfile` (AlmaLinux 9: Python 3.13, Node 24, Go 1.27, pnpm 10.12.1, uv, appimagetool
  pinned with SHA-256), `build_in_container.sh`, `build_linux.sh` (what runs inside), `bundle_exiftool.sh` (ported
  as is: pinned version and SHA-256, trimmed Perl), `smoke_test.sh`, `AppRun`, `homepix.desktop` (inside the
  AppImage), `exiftool.version` (VERSION and both SHA-256s, read by both bundlers)
- Modify: `.gitignore` (`apps/homepix/packaging/build/`, `dist/`)

**Interfaces:**
- `bash apps/homepix/packaging/build_in_container.sh` → `apps/homepix/packaging/dist/HomePix-x86_64.AppImage`,
  printing `Done: <path>`. Inside: `pnpm --filter @home/homepix-web build`, `go build` of `packages/tailnet` to
  `home-tailnet`, `uv` export of the locked deps into a venv with PyInstaller (pinned), PyInstaller with
  `homepix.spec` (one folder `HomePix/`: the executable, `_internal/`, `web/`, `home-tailnet`, `exiftool/`, the
  icon), the glibc check (every bundled `.so`'s `GLIBC_` symbol versions ≤ 2.34, failing with the file's name),
  then appimagetool.
- `bash apps/homepix/packaging/smoke_test.sh <image> <AppImage> [models dir]` runs
  `--appimage-extract-and-run --self-test` with `HOME_DATA_DIR` in the container (models copied in if given);
  images: `debian:12`, `ubuntu:22.04`, `ubuntu:24.04`, `fedora:latest`, `archlinux:latest`.

- [ ] **Step 1: Check Podman**: `podman --version`. If missing, stop and ask the owner to run
  `sudo apt install podman` (needs their password).
- [ ] **Step 2: Build**: `bash apps/homepix/packaging/build_in_container.sh` → `Done: …AppImage`; the glibc check
  passes. Note the size.
- [ ] **Step 3: Self-test locally**: `./…/HomePix-x86_64.AppImage --self-test` → `SELF-TEST OK`.
- [ ] **Step 4: Smoke-test** each of the five images, once with the owner's models folder
  (`~/.local/share/homepix/models`, models only, never photos) → `SELF-TEST OK` on all.
- [ ] **Step 5: Commit** `homepix: the Linux AppImage, built in AlmaLinux 9 and checked on five distros`.

### Task 9: The Windows installer and the workflow

**Files:**
- Create: `apps/homepix/packaging/homepix.iss`, `apps/homepix/packaging/bundle_exiftool.ps1`,
  `apps/homepix/packaging/build_windows.ps1`, `.github/workflows/homepix-downloads.yml`

**Interfaces:**
- `homepix.iss`: AppId, name, folder per Global Constraints; `AppVersion` passed in from `__version__`
  (`/DAppVersion=`); `PrivilegesRequired=lowest`; `CloseApplications=yes`; Start menu icon, optional desktop
  icon; `[InstallDelete]` `{app}\_internal` (an older build's libraries);
  `[UninstallRun]`/`[Code]` removes the Run-key value `HomePix` (Start with this computer); "Open HomePix now"
  after install; the data folder kept on uninstall.
- `build_windows.ps1`: web build, `go build` (`GOOS=windows`) to `home-tailnet.exe`, uv venv + PyInstaller (the same
  `homepix.spec`, `console=False` on Windows), ExifTool bundled, `--self-test` of the built folder, then `iscc` →
  `apps/homepix/packaging/dist/HomePixSetup.exe`.
- `homepix-downloads.yml`: triggers `pull_request` on paths `apps/homepix/packaging/**`, `packages/core/**`,
  `packages/tailnet/**`, the workflow itself; `workflow_dispatch`; `push` of tags `homepix-[0-9]*`.
  Jobs: `windows` (windows-latest: build, silent install `/VERYSILENT /SUPPRESSMSGBOXES /CURRENTUSER`, run the
  installed `HomePix.exe --self-test` with models fetched into the throwaway folder from their pinned URLs and
  checked, upload `HomePixSetup.exe` as an artifact); on tags only, `linux` (ubuntu-24.04 with Podman:
  `build_in_container.sh`, the five smoke tests) and `release` (needs both; the tag equals
  `homepix-<__version__>`; `gh release create homepix-0.1.0` with both files and a `SHA256SUMS` file; notes say
  the Windows "More info → Run anyway" and the AppImage's one-time "Allow executing file as program").

- [ ] **Step 1: Write** the four files.
- [ ] **Step 2: Push** the branch and run the workflow by hand (`gh workflow run homepix-downloads.yml --ref
  homepix-downloads`); the `windows` job passes: self-test `SELF-TEST OK` after install.
- [ ] **Step 3: Commit** `homepix: the Windows installer, built and checked on GitHub`.

### Task 10: Docs

**Files:**
- Create: `apps/homepix/packaging/BUILDING.md` (build, check, release, the ExifTool pin), `docs/adr/0026-homepix-downloads.md` (PyInstaller; Linux built in containers locally, Windows on GitHub;
  Wine rejected and why; no transition code for the old apps (the owner's call); ☰ Quit and
  Start with this computer for desktops without a tray)
- Modify: `docs/ARCHITECTURE.md` (the frozen layout, `bundle.py`, the app routes, the AppImage's menu entry),
  `docs/adr/0013-server-with-tray.md` and `docs/adr/0025-exiftool.md` (their "left for the downloads" lines made
  current), `README.md` (where to download, the two one-time warnings), `CLAUDE.md` (status; the build and check
  commands), `docs/apps/homepix/REQUIREMENTS.md` ("Decided, not ported yet": what's left is the Mac, the .deb,
  updates), `docs/ROADMAP.md`, `docs/TODO.md` (the Windows TODO lines done), `docs/GLOSSARY.md` if a new name
  appears

- [ ] **Step 1: Write** them, saying what is true now.
- [ ] **Step 2: Run** `pnpm lint`: PASS.
- [ ] **Step 3: Commit** `docs: the downloads`.

### Task 11: The owner's check and the release

- [ ] **Step 1:** Give the owner the AppImage (local build) and the Windows installer (the run's artifact), with
  the spec's "Tried by hand" list. Wait for their word; fix what they find (back to the owning task).
- [ ] **Step 2:** After approval: `merge-approved` (PR, checks, squash-merge).
- [ ] **Step 3:** Tag `homepix-0.1.0` on main and push it (the owner's go-ahead first); the workflow publishes the
  release. Check both files and `SHA256SUMS` on the releases page.
