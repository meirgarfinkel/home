# SPDX-License-Identifier: AGPL-3.0-or-later
"""Imports running by themselves (PIX-9.3, 9.8–9.12): checked at start; then each Comes from folder is listed
every minute (names only) and checked when something has finished arriving, and fully every hour; Check now.

What a check finds (incoming.py) is done as one change to files, in the Changes queue like any other (so it's
journaled, waits its turn and is undone with Undo): the files are moved or copied in, then indexed, before the
change counts as done, so they're in the timeline at once. Only what finished is remembered as dealt with; the
rest is tried again next time. An import set to ask first keeps what it found for Review instead."""

import datetime as dt
import logging
import threading
import time
from pathlib import Path

from . import fileops, imports, incoming
from .changes import Changes
from .db import Index
from .indexer import Indexer

log = logging.getLogger("homepix.importer")

LIST_EVERY = 60.0
FULL_EVERY = 3600.0


def _now() -> str:
    return dt.datetime.now().isoformat(sep=" ", timespec="seconds")


class Importer:
    def __init__(self, index: Index, changes: Changes, indexer: Indexer, data_dir: Path):
        self.index, self.changes, self.indexer, self.data_dir = index, changes, indexer, data_dir
        self._pending: dict[int, incoming.Batch] = {}  # ask-first imports' finds, waiting for Review
        self._lock = threading.Lock()
        self._checking = threading.Lock()  # one check at a time (the thread's, Check now's)
        self._queued: int | None = None  # the last batch queued: the next check waits for it (no file twice)
        self._wake = threading.Event()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    # --- control -----------------------------------------------------------------------------------------

    def start(self) -> None:
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, name="importer", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._wake.set()
        if self._thread:
            self._thread.join(timeout=30)
            self._thread = None

    def check_now(self) -> None:
        self._wake.set()

    def _loop(self) -> None:
        last_look, last_full = None, 0.0
        while not self._stop.is_set():
            woken = self._wake.is_set()
            self._wake.clear()
            try:
                rows = [r for r in self.index.imports() if not r.paused]
                look = incoming.looks(rows, time.time())
                if woken or look != last_look or time.monotonic() - last_full >= FULL_EVERY:
                    self.check(should_stop=self._stop.is_set)
                    last_full = time.monotonic()
                last_look = look
            except Exception:  # never stop importing for good
                log.exception("checking imports failed")
            self._wake.wait(LIST_EVERY)

    # --- checking ------------------------------------------------------------------------------------------

    def check(self, now: float | None = None, should_stop=lambda: False) -> int | None:
        """Check every import that isn't paused: queue what the automatic ones found as one change (its ticket),
        keep what ask-first ones found for Review, and note each one's status. None when nothing is to be done."""
        with self._checking:
            if self._queued is not None:
                self.changes.wait(self._queued)
            self._queued = self._check(now, should_stop)
            return self._queued

    def _check(self, now, should_stop) -> int | None:
        auto = []
        for row in self.index.imports():
            if row.paused or should_stop():
                continue
            why = imports.waiting(self.index, row)
            if why:
                self.index.set_import_status(row.id, checked=_now(), waiting=why)
                continue
            batch = incoming.check(self.index, row, now, should_stop)
            self.index.set_import_status(row.id, checked=_now(), waiting=None)
            if row.ask_first:
                self._remember(batch.unwanted, None, batch.row.id)  # (left alone: not read again)
                with self._lock:
                    if batch.imports or batch.updates:
                        self._pending[row.id] = batch
                    else:
                        self._pending.pop(row.id, None)
            elif batch.steps or batch.unwanted or batch.already:
                auto.append(batch)
        if not auto:
            return None
        if not any(b.steps for b in auto):
            with self.changes.held:
                self.run_batches(auto)  # (only remembering what's left alone)
            return None
        return self.changes.add(incoming.summary(auto), lambda: self.run_batches(auto))

    def pending(self, import_id: int) -> incoming.Batch | None:
        with self._lock:
            return self._pending.get(import_id)

    def run_review(self, import_id: int, unticked: list[str]) -> int | None:
        """Import what Review left ticked (the unticked stay where they are and are offered again)."""
        with self._lock:
            batch = self._pending.pop(import_id, None)
        if batch is None:
            return None
        batch = batch.without(unticked)
        return self.changes.add(incoming.summary([batch]), lambda: self.run_batches([batch]))

    def cancel_review(self, import_id: int) -> None:
        with self._lock:
            self._pending.pop(import_id, None)

    # --- doing it (in the Changes queue: `held` is held) -----------------------------------------------------

    def _remember(self, files: list[incoming.Incoming], op_id: int | None, import_id: int, items=None) -> None:
        items = items or {}
        with self.index.tx() as db:
            db.executemany(
                "INSERT INTO import_seen (import_id, rel_path, size, mtime, sha256, op_id, item_id, seen) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT (import_id, rel_path) DO UPDATE SET size = excluded.size, "
                "mtime = excluded.mtime, sha256 = excluded.sha256, op_id = excluded.op_id, "
                "item_id = excluded.item_id, seen = excluded.seen",
                [
                    (
                        import_id,
                        f.rel,
                        f.size,
                        f.mtime,
                        f.sha256,
                        f.op_id if op_id is None else op_id,
                        items.get(str(f.path)),
                        _now(),
                    )
                    for f in files
                ],  # fmt: skip
            )

    def run_batches(self, batches: list[incoming.Batch], progress=None, should_stop=None) -> fileops.Result | None:
        """Do what the checks planned, as one operation; index what came in; remember what was dealt with. A file
        that couldn't be done isn't remembered: it's tried again next time."""
        for b in batches:
            left = b.unwanted + ([] if b.row.empty_after else b.already)
            self._remember(left, None, b.row.id)
        steps = [s for b in batches for s in b.steps]
        if not steps:
            return None
        result = fileops.run(self.index, "import", incoming.summary(batches), steps, progress, should_stop)
        with self.index.lock:
            done = self.index.db.execute(
                "SELECT src, dst, action FROM op_steps WHERE op_id = ? AND done = ?", (result.op_id, fileops.FINISHED)
            ).fetchall()
        went = {src: dst for src, dst, action in done if action in ("move", "copy")}
        trashed = {src for src, _, action in done if action == "trash"}
        places = fileops.Places(self.index)
        by_lib: dict[int, list[str]] = {}
        for dst in went.values():
            where = places.where(dst)
            if where:
                by_lib.setdefault(where[0], []).append(where[1])
        for lib_id, rels in by_lib.items():
            self.indexer.index_now(lib_id, rels)
        items = {}
        for src, dst in went.items():
            where = places.where(dst)
            item = self.index.item_at(*where) if where else None
            if item is not None:
                items[src] = item.id
        for b in batches:
            came = [f for f, _ in b.imports + b.updates if str(f.path) in went]
            cleared = [f for f in b.already if str(f.path) in trashed] if b.row.empty_after else []
            self._remember(came + cleared, result.op_id, b.row.id, items)
            if came:
                self.index.set_import_status(b.row.id, imported=_now(), imported_count=len(came))
        return result
