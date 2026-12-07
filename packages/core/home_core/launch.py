# SPDX-License-Identifier: Apache-2.0
"""Starting an app (ADR 0013): one copy, the server on 127.0.0.1, the Tailscale helper, the browser, the tray.

`HOME_HELPER_COMMAND` (a JSON list) replaces the helper binary; tests use it to run a fake helper.

Started at login (Start with this computer), an app waits quietly in the tray instead of opening the browser.
The autostart entry marks that with `--at-login`; it's written only there, never something people type.
"""

import json
import os
import secrets
import sys
import threading
import time
import webbrowser
from collections.abc import Callable
from dataclasses import dataclass, field
from urllib.parse import urlparse

import uvicorn
from PIL.Image import Image
from starlette.types import ASGIApp

from . import autostart, tray
from .helper import Helper, find_helper
from .instance import Running, claim
from .places import Places


@dataclass(frozen=True)
class Autostart:
    """Start with this computer, for the tray and the page alike. No app name: always off (tests)."""

    app_name: str | None
    command: list[str]

    def enabled(self) -> bool:
        return self.app_name is not None and autostart.enabled(self.app_name)

    def set(self, on: bool) -> None:  # noqa: A003 - reads as autostart.set(on)
        if self.app_name is not None:
            autostart.set(self.app_name, self.command, on)


@dataclass(frozen=True)
class LaunchContext:
    places: Places
    helper: Helper
    secret: str
    port: int
    tailnet_host: Callable[[], str | None]
    quit: Callable[[], None] = lambda: None  # Quit from the page: the app ends as from the tray
    autostart: Autostart = field(default_factory=lambda: Autostart(None, []))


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
    if isinstance(claimed, Running):
        webbrowser.open(claimed.url)
        return

    port = claimed.port
    secret = secrets.token_urlsafe(32)
    helper = _make_helper(app_name, shown, places, port, secret)

    def tailnet_host() -> str | None:
        status = helper.status
        return urlparse(status.url).hostname if status.state == "ready" and status.url else None

    stop = threading.Event()
    starts = Autostart(app_name, start_command(module or f"{app_name}_server"))
    ctx = LaunchContext(
        places=places,
        helper=helper,
        secret=secret,
        port=port,
        tailnet_host=tailnet_host,
        quit=stop.set,
        autostart=starts,
    )
    server = uvicorn.Server(uvicorn.Config(make_asgi(ctx), host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    try:
        thread.start()
        _wait_until_started(server)
        helper.start()
        home = f"http://localhost:{port}/"
        if not at_login:
            webbrowser.open(home)
        tray.run(
            shown,
            icon,
            [
                tray.TrayItem(f"Open {shown}", lambda: webbrowser.open(home), default=True),
                tray.TrayItem("Use on your phone", lambda: webbrowser.open(home + "phone")),
                tray.TrayItem(
                    "Start with this computer",
                    lambda: starts.set(not starts.enabled()),
                    checked=starts.enabled,
                ),
                tray.TrayItem("Quit", lambda: None, quits=True),
            ],
            stop,
        )
    finally:
        helper.stop()
        if helper.log is not None:
            helper.log.close()
        server.should_exit = True
        thread.join(timeout=10)
        claimed.release()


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


def _wait_until_started(server: uvicorn.Server, timeout: float = 10.0) -> None:
    end = time.monotonic() + timeout
    while not server.started:
        if time.monotonic() > end:
            raise RuntimeError("The server didn't start.")
        time.sleep(0.02)


AT_LOGIN = "--at-login"


def start_command(module: str) -> list[str]:
    """How the computer starts this app at sign-in: the app itself when built (the AppImage's own file, not the
    temporary mount it runs from), or Python when run from source, marked as a start at login so it stays in the
    tray."""
    if getattr(sys, "frozen", False) and os.environ.get("APPIMAGE"):
        return [os.environ["APPIMAGE"], AT_LOGIN]
    if getattr(sys, "frozen", False):
        return [sys.executable, AT_LOGIN]
    return [sys.executable, "-m", module, AT_LOGIN]
