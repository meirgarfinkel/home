# SPDX-License-Identifier: Apache-2.0
"""One copy of an app at a time. Starting it again opens the browser on the copy that's already running."""

import contextlib
import json
import os
import socket
import sys
import time
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass

from filelock import FileLock, Timeout

from .places import Places


@dataclass(frozen=True)
class Claim:
    """This is the first copy. It holds the lock until `release()`."""

    port: int
    release: Callable[[], None]


@dataclass(frozen=True)
class Running:
    """Another copy is running at `url`."""

    url: str


class AlreadyStarting(Exception):
    """Another copy holds the lock but doesn't answer yet."""


def claim(places: Places, app_name: str, preferred_port: int, wait: float = 10.0) -> Claim | Running:
    lock = FileLock(places.instance_file.with_suffix(".lock"))
    try:
        lock.acquire(timeout=0)
    except Timeout:
        return _find_running(places, app_name, wait)

    port = preferred_port if preferred_port and _free(preferred_port) else _any_free_port()
    places.instance_file.write_text(json.dumps({"pid": os.getpid(), "port": port}))

    def release() -> None:
        places.instance_file.unlink(missing_ok=True)
        lock.release()

    return Claim(port=port, release=release)


def _find_running(places: Places, app_name: str, wait: float) -> Running:
    end = time.monotonic() + wait
    while True:
        with contextlib.suppress(OSError, ValueError, KeyError):
            port = int(json.loads(places.instance_file.read_text())["port"])
            url = f"http://127.0.0.1:{port}/api/health"
            with urllib.request.urlopen(url, timeout=2) as response:
                if json.load(response).get("app") == app_name:
                    return Running(url=f"http://localhost:{port}/")
        if time.monotonic() > end:
            raise AlreadyStarting(app_name)
        time.sleep(0.2)


def _free(port: int) -> bool:
    """Whether the port can be listened on now. Like uvicorn, it ignores connections still closing (TIME_WAIT)
    from a copy that just quit, so homepix keeps its address; a live listener still counts as taken."""
    with socket.socket() as s:
        if sys.platform == "win32":
            s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        else:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind(("127.0.0.1", port))
        except OSError:
            return False
    return True


def _any_free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]
