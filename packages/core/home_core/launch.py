# SPDX-License-Identifier: Apache-2.0
"""Starting an app (ADR 0013): one copy, the server on 127.0.0.1, the Tailscale helper, the browser, the tray.

`HOME_HELPER_COMMAND` (a JSON list) replaces the helper binary; tests use it to run a fake helper.

Started at login (Auto start), an app waits quietly in the tray instead of opening the browser.
The autostart entry marks that with `--at-login`; it's written only there, never something people type.

On a computer with no screen (desktop.headless) there's no tray and no browser: the app says where it is and how to
reach it from another computer (an SSH tunnel, which makes that computer's browser this one's), and runs until
it's stopped (a signal, or an update that restarts it).
"""

import json
import os
import secrets
import signal
import sys
import threading
import time
import webbrowser
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

import uvicorn
from PIL.Image import Image
from starlette.types import ASGIApp

from . import autostart, tray, update
from .desktop import headless
from .helper import Helper, find_helper
from .instance import Running, claim
from .places import Places
from .update_api import Updates


@dataclass(frozen=True)
class LaunchContext:
    places: Places
    helper: Helper
    secret: str
    port: int
    tailnet_host: Callable[[], str | None]
    updates: Updates | None = None  # (the update offer for the app's page: update_api.register)


def run_app(
    app_name: str,
    preferred_port: int,
    make_asgi: Callable[[LaunchContext], ASGIApp],
    icon: Image,
    module: str | None = None,
    at_login: bool = False,
    display_name: str | None = None,
) -> None:
    """Start an app. `app_name` names its folders and its tailnet machine (lowercase); `display_name` is what
    people see (the tray, messages)."""
    shown = display_name or app_name
    places = Places(app_name)
    claimed = claim(places, app_name, preferred_port)
    no_screen = headless()
    if isinstance(claimed, Running):
        if no_screen:
            print(f"{shown} is already running at {claimed.url}", flush=True)
        else:
            webbrowser.open(claimed.url)
        return

    port = claimed.port
    secret = secrets.token_urlsafe(32)
    helper = _make_helper(app_name, shown, places, port, secret)

    def tailnet_host() -> str | None:
        status = helper.status
        return urlparse(status.url).hostname if status.state == "ready" and status.url else None

    updater = _make_updater(app_name, shown, places)
    updates = Updates(updater, update.current_version())
    ctx = LaunchContext(
        places=places, helper=helper, secret=secret, port=port, tailnet_host=tailnet_host, updates=updates
    )
    server = uvicorn.Server(uvicorn.Config(make_asgi(ctx), host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    try:
        thread.start()
        _wait_until_started(server)
        helper.start()
        home = f"http://localhost:{port}/"
        if no_screen:
            _run_headless(shown, port, updates, updater)
            return
        if not at_login:
            webbrowser.open(home)
        command = start_command(module or f"{app_name}_server")
        items = [
            tray.TrayItem(f"Open {shown}", lambda: webbrowser.open(home), default=True),
            tray.TrayItem("Use on your phone", lambda: webbrowser.open(home + "phone")),
            tray.TrayItem(
                "Auto start",
                lambda: autostart.set(app_name, command, not autostart.enabled(app_name)),
                checked=lambda: autostart.enabled(app_name),
            ),
        ]
        if updater:
            items.append(
                tray.TrayItem(
                    lambda: updater.label,
                    updater.apply,
                    quits=lambda: updater.quits,
                    visible=lambda: updater.offer is not None,
                )  # fmt: skip
            )
        items.append(tray.TrayItem("Quit", lambda: None, quits=True))

        def ready(redraw: Callable[[], None], stop: Callable[[], None]) -> None:
            updates.stop_app = stop  # (the page's Update closes the app as the tray's item does)
            if updater:
                updater.on_change = redraw
                updater.start()

        tray.run(shown, icon, items, on_ready=ready)
    finally:
        helper.stop()
        if helper.log is not None:
            helper.log.close()
        server.should_exit = True
        thread.join(timeout=10)
        claimed.release()


def _run_headless(shown: str, port: int, updates: Updates, updater: update.Updater | None) -> None:
    """No tray: say where the app is, then wait for a signal (systemd's stop, Ctrl+C) or the update's close."""
    print(
        f"{shown} is running at http://localhost:{port}/\n"
        f"From another computer: ssh -L {port}:localhost:{port} <this computer>, then open that address there.",
        flush=True,
    )
    done = threading.Event()
    updates.stop_app = done.set
    if threading.current_thread() is threading.main_thread():
        for sig in (signal.SIGTERM, signal.SIGINT):
            signal.signal(sig, lambda *_: done.set())
    if updater:
        updater.start()
    while not done.wait(1):
        pass


def _make_helper(app_name: str, shown: str, places: Places, port: int, secret: str) -> Helper:
    override = os.environ.get("HOME_HELPER_COMMAND")
    found = find_helper()
    base = json.loads(override) if override else ([str(found)] if found else None)
    command = None
    if base is not None:
        command = [
            *base,
            "--hostname", app_name,
            "--state-dir", str(places.tailscale_dir),
            "--target", f"127.0.0.1:{port}",
        ]  # fmt: skip
    log = open(places.data_dir / "tailscale.log", "ab")  # noqa: SIM115 - lives as long as the helper
    return Helper(command, {"HOME_HELPER_SECRET": secret}, app_name=shown, log=log)


def _make_updater(app_name: str, shown: str, places: Places) -> update.Updater | None:
    """The update check, for an installed copy only (a version and a known way it was installed)."""
    version, kind = update.current_version(), update.install_kind()
    if not version or kind is None or os.environ.get("HOME_NO_UPDATE_CHECK"):
        return None
    return update.Updater(app_name, shown, version, kind, places.data_dir / "updates")


def _wait_until_started(server: uvicorn.Server, timeout: float = 10.0) -> None:
    end = time.monotonic() + timeout
    while not server.started:
        if time.monotonic() > end:
            raise RuntimeError("The server didn't start.")
        time.sleep(0.02)


AT_LOGIN = "--at-login"
REPO = Path(__file__).resolve().parents[3]


def _source_python() -> str:
    """The repo's own Python when run from source: the running one can be a passing copy (`uv run --with`), gone by
    the next login."""
    own = REPO / ".venv" / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
    return str(own) if own.is_file() else sys.executable


def start_command(module: str) -> list[str]:
    """How the computer starts this app at sign-in: the app itself when built, or Python when run from source,
    marked as a start at login so it stays in the tray."""
    if os.environ.get("APPIMAGE"):  # (the AppImage's own path: the one it runs from changes at each start)
        return [os.environ["APPIMAGE"], AT_LOGIN]
    if getattr(sys, "frozen", False):
        return [sys.executable, AT_LOGIN]
    return [_source_python(), "-m", module, AT_LOGIN]
