# SPDX-License-Identifier: Apache-2.0
"""The setup (a fresh install's first run, shared by the computer apps): whether it's finished, one flag per app
in its data folder (`setup.json`), and its two routes.

An install that's already set up (the app's own check: a library folder, a camera, ...) counts as finished, so
an update never shows the setup. That's decided once, the first time the flag is read, and written down: adding
a folder halfway through the setup doesn't skip its rest.
"""

import json
from collections.abc import Callable
from pathlib import Path

from fastapi import FastAPI, Request

from .gatekeeper import require_owner

FILE = "setup.json"


class SetupFlag:
    def __init__(self, data_dir: Path, already_set_up: Callable[[], bool]) -> None:
        self.path = Path(data_dir) / FILE
        self.already_set_up = already_set_up
        self._finished: bool | None = None

    @property
    def finished(self) -> bool:
        if self._finished is None:
            try:
                self._finished = bool(json.loads(self.path.read_text())["finished"])
            except (OSError, ValueError, KeyError, TypeError):
                self._write(bool(self.already_set_up()))
        return bool(self._finished)

    def finish(self) -> None:
        self._write(True)

    def _write(self, finished: bool) -> None:
        self._finished = finished
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps({"finished": finished}))


def register(api: FastAPI, flag: SetupFlag) -> None:
    """`GET /api/setup` for the page to choose the setup or the app; `POST /api/setup/finish`, the computer only."""

    @api.get("/api/setup")
    def get_setup() -> dict:
        return {"finished": flag.finished}

    @api.post("/api/setup/finish")
    def finish_setup(request: Request) -> dict:
        require_owner(request, "Only on the computer this app runs on.")
        flag.finish()
        return {"finished": True}
