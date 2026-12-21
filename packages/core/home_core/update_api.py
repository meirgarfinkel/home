# SPDX-License-Identifier: Apache-2.0
"""The update offer on the app's own page (ADR 0032): the same offer as the tray's, with Check now and Update.

Anyone can see the app's version and whether an update is ready; only the computer itself checks or updates.
A copy run from source has no version and updates with its code; its Check now says what the newest release is.
An update that restarts the app (all but a .deb) closes it a moment after answering, as the tray's item does.
"""

import threading
from collections.abc import Callable

from fastapi import FastAPI, HTTPException, Request

from . import update
from .gatekeeper import require_owner
from .update import Updater


class Updates:
    """An installed copy's updater as its page sees it. `stop_app` (set once the tray is up) closes the app."""

    def __init__(
        self,
        updater: Updater | None,
        version: str,
        delay: float = 1.0,
        latest_release: Callable[[], str | None] | None = None,
    ) -> None:
        self.updater, self.version, self.delay = updater, version, delay
        self.latest_release = latest_release  # (run from source: the newest release's version, for Check now)
        self.latest: str | None = None
        self.stop_app: Callable[[], None] = lambda: None
        self.closing: threading.Thread | None = None

    def status(self) -> dict:
        u = self.updater
        return {
            "version": self.version or None,
            "can_update": u is not None,
            "offer": u.offer.version if u is not None and u.offer is not None else None,
            "restarts": bool(u is not None and u.quits),
            "latest": self.latest,
            "by_hand": getattr(u, "by_hand", None) if u is not None else None,
        }

    def check(self) -> dict:
        if self.updater is not None:
            self.updater.check()
        elif self.latest_release is not None:
            self.latest = self.latest_release()
        return self.status()

    def apply(self) -> dict:
        u = self.updater
        if u is None or u.offer is None:
            raise LookupError("no update")
        u.apply()
        if u.quits:  # (after the answer has gone: the page then says the app is restarting)
            self.closing = threading.Thread(target=self._close, name="update-close", daemon=True)
            self.closing.start()
        return self.status()

    def _close(self) -> None:
        threading.Event().wait(self.delay)
        self.stop_app()


def register(api: FastAPI, updates: Updates | None, shown: str) -> None:
    updates = updates or Updates(None, "")
    if updates.updater is None and updates.latest_release is None:
        updates.latest_release = lambda: update.newest_release(shown.lower())
    only_here = f"Updates are chosen on the computer {shown} runs on."

    @api.get("/api/update")
    def update_status() -> dict:
        return updates.status()

    @api.post("/api/update/check")
    def update_check(request: Request) -> dict:  # (a plain def: the check downloads, so it runs off the loop)
        require_owner(request, only_here)
        try:
            return updates.check()
        except Exception as e:  # noqa: BLE001 - offline, GitHub busy, a file that doesn't match: say so
            raise HTTPException(502, f"{shown} couldn't reach GitHub to check for updates. Try again later.") from e

    @api.post("/api/update")
    def update_now(request: Request) -> dict:
        require_owner(request, only_here)
        try:
            return updates.apply()
        except LookupError as e:
            raise HTTPException(409, f"There's no {shown} update ready yet.") from e
