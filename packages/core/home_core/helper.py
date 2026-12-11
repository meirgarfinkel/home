# SPDX-License-Identifier: Apache-2.0
"""Runs the app's Tailscale helper (packages/tailnet, ADR 0017) and keeps track of what it says.

The helper prints one JSON event per line: `needs-login` with the sign-in link, `ready` with the app's tailnet
address, `error` with a message for the person. It stops when its stdin closes, so `stop()` closes it. If it
stops on its own it's started again, a few times a minute at most; after that the status says so in plain
words. The server keeps running at `localhost` whatever the helper does.
"""

import json
import os
import subprocess
import sys
import threading
import time
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import IO, Literal

REPO_ROOT = Path(__file__).resolve().parents[3]
BINARY = "home-tailnet.exe" if sys.platform == "win32" else "home-tailnet"

State = Literal["off", "starting", "needs-login", "ready", "error"]


@dataclass(frozen=True)
class HelperStatus:
    state: State
    url: str | None = None
    message: str | None = None


def find_helper() -> Path | None:
    """The helper binary: next to the app when it's a built download, in the repo when run from source."""
    if getattr(sys, "frozen", False):
        # (PyInstaller puts it in the bundle's own folder, _MEIPASS: _internal, or Contents/Frameworks on a Mac)
        places = [Path(getattr(sys, "_MEIPASS", "")) / BINARY, Path(sys.executable).parent / BINARY]
    else:
        places = [REPO_ROOT / "packages" / "tailnet" / "bin" / BINARY]
    return next((p for p in places if p.is_file()), None)


class Helper:
    def __init__(
        self,
        command: list[str] | None,
        env: dict[str, str],
        *,
        app_name: str,
        log: IO[bytes] | None = None,
        max_restarts: int = 5,
        restart_window: float = 60.0,
        restart_delay: float = 1.0,
    ):
        self.command = command
        self.env = env
        self.app_name = app_name
        self.log = log
        self.max_restarts = max_restarts
        self.restart_window = restart_window
        self.restart_delay = restart_delay
        self._lock = threading.Lock()
        self._status = HelperStatus("off")
        self._proc: subprocess.Popen[bytes] | None = None
        self._stopping = threading.Event()
        self._restarts: deque[float] = deque()
        self._last_error: str | None = None

    @property
    def status(self) -> HelperStatus:
        with self._lock:
            return self._status

    def _set(self, status: HelperStatus) -> None:
        with self._lock:
            self._status = status

    def start(self) -> None:
        if self.command is None:
            self._set(HelperStatus("error", message=f"The Tailscale part of {self.app_name} is missing."))
            return
        self._stopping.clear()
        self._spawn()

    def stop(self) -> None:
        self._stopping.set()
        proc = self._proc
        if proc is not None and proc.poll() is None:
            if proc.stdin:
                proc.stdin.close()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        if self.command is not None:
            self._set(HelperStatus("off"))

    def _spawn(self) -> None:
        with self._lock:
            # The real helper exits right after reporting an error; keep its words on screen while it's
            # started again, until it reports something new.
            if self._status.state != "error":
                self._status = HelperStatus("starting")
        proc = subprocess.Popen(
            self.command,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=self.log if self.log is not None else subprocess.DEVNULL,
            env={**os.environ, **self.env},
        )
        self._proc = proc
        threading.Thread(target=self._watch, args=(proc,), daemon=True).start()

    def _watch(self, proc: subprocess.Popen[bytes]) -> None:
        assert proc.stdout is not None
        for raw in proc.stdout:
            self._handle(raw)
        proc.wait()
        if self._stopping.is_set():
            return
        now = time.monotonic()
        self._restarts.append(now)
        while self._restarts and now - self._restarts[0] > self.restart_window:
            self._restarts.popleft()
        if len(self._restarts) > self.max_restarts:
            message = f"The Tailscale part of {self.app_name} keeps stopping."
            if self._last_error:
                message += f" {self._last_error}"
            self._set(HelperStatus("error", message=message))
            return
        time.sleep(self.restart_delay)
        if not self._stopping.is_set():
            self._spawn()

    def _handle(self, raw: bytes) -> None:
        try:
            event = json.loads(raw)
        except ValueError:
            return
        if not isinstance(event, dict):
            return
        kind = event.get("type")
        if kind in ("needs-login", "ready"):
            self._last_error = None
            self._set(HelperStatus(kind, url=event.get("url")))
        elif kind == "error":
            self._last_error = event.get("message")
            self._set(HelperStatus("error", message=self._last_error))


def phone_view(status) -> dict:
    """What an app's "Use on your phone" page shows: where Tailscale is, the sign-in link while it needs one,
    the tailnet address once it's ready, and what went wrong if it can't start."""
    return {
        "state": status.state,
        "signInUrl": status.url if status.state == "needs-login" else None,
        "address": status.url if status.state == "ready" else None,
        "message": status.message if status.state == "error" else None,
    }
