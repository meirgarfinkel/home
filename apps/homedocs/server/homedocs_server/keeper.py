# SPDX-License-Identifier: AGPL-3.0-or-later
"""Keeps the library up to date: one background thread per engine indexes when nudged (a folder added, a document
added, the app started) and every few minutes besides, so files put in the folders by any means are found. An
indexing run skips unchanged files, so a run with nothing new is cheap."""

from __future__ import annotations

import logging
import threading
import weakref

log = logging.getLogger("homedocs.keeper")
EVERY_S = 5 * 60


class Keeper:
    def __init__(self, engine, every_s: float = EVERY_S) -> None:
        self._engine = weakref.ref(engine)
        self._every_s = every_s
        self._wake = threading.Event()
        self._thread = threading.Thread(target=self._run, name="homedocs-keeper", daemon=True)
        self._thread.start()

    def nudge(self) -> None:
        """Index now (or right after the run under way)."""
        self._wake.set()

    def _run(self) -> None:
        while True:
            self._wake.wait(self._every_s)
            self._wake.clear()
            engine = self._engine()
            if engine is None:  # (the engine is gone: so is this)
                return
            try:
                engine.index()
            except Exception:  # noqa: BLE001 - logged; the next run tries again
                log.exception("indexing failed")
            del engine


_keepers: weakref.WeakKeyDictionary = weakref.WeakKeyDictionary()
_lock = threading.Lock()


def keep(engine, every_s: float = EVERY_S) -> Keeper:
    """The engine's keeper, started the first time."""
    with _lock:
        k = _keepers.get(engine)
        if k is None:
            k = _keepers[engine] = Keeper(engine, every_s)
        return k
