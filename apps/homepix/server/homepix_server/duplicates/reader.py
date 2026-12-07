# SPDX-License-Identifier: AGPL-3.0-or-later
"""Perceptual hashes, worked out in the background (and, first, the own sizes of photos indexed before they were
kept) (as search's readings are): from each photo's 480 px preview,
which indexing already made, so the library's drives are read only for a photo that has none. Woken after each
indexing pass; a preview that can't be read is skipped until the next start."""

import contextlib
import logging
import os
import threading
from pathlib import Path

from .. import info, views
from ..db import Index
from ..media.photos import photo_size
from .phash import from_preview

log = logging.getLogger(__name__)

IDLE = 600.0  # seconds between looks when there's nothing to do (sooner when woken)


class DupReader:
    def __init__(self, index: Index, views_dir: Path):
        self.index = index
        self.views_dir = views_dir
        self._failed: set[str] = set()
        self._away: set[int] = set()
        self._wake = threading.Event()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def read_some(self, limit: int = 200) -> int:
        """Size, then hash, up to `limit` photos each; how many were done."""
        return self._size_some(limit) + self._hash_some(limit)

    def _size_some(self, limit: int) -> int:
        """Photos indexed before their own size was kept: read from their headers (the drive is read, little)."""
        out = []
        todo = [i for i in self.index.unsized(limit + len(self._away)) if i not in self._away][:limit]
        for item_id in todo:
            if self._stop.is_set():
                break
            ref = self.index.item(item_id)
            file = info.resolve(self.index, ref) if ref else None
            try:
                w, h = photo_size(file) if file else (None, None)
            except Exception as e:  # (unreadable now: its size is left as it was)
                log.info("couldn't read the size of %s: %s", file, e)
                w, h = None, None
            if file is None and ref is not None:
                self._away.add(item_id)  # (its drive is unplugged: after the next start)
                continue
            out.append((item_id, w, h))
        self.index.put_sizes(out)
        return len(out)

    def _hash_some(self, limit: int) -> int:
        todo = [fp for fp in self.index.unhashed_photos(limit + len(self._failed)) if fp not in self._failed][:limit]
        out = []
        for fp in todo:
            if self._stop.is_set():
                break
            try:
                out.append((fp, from_preview(self._preview(fp))))
            except Exception as e:  # (a damaged preview, an unplugged drive: the others still get hashed)
                log.info("couldn't hash %s for duplicates: %s", fp, e)
                self._failed.add(fp)
        self.index.put_phashes(out)
        return len(out)

    def _preview(self, fp: str) -> Path:
        path = views.screen_path(self.views_dir, fp, views.PREVIEW)
        if path.is_file():
            return path
        with self.index.lock:
            r = self.index.db.execute("SELECT id FROM items WHERE fingerprint = ? LIMIT 1", (fp,)).fetchone()
        ref = self.index.item(r[0]) if r else None
        file = info.resolve(self.index, ref) if ref else None
        if file is None:
            raise FileNotFoundError("its file isn't there")
        return views.screen(file, fp, self.views_dir, False, views.PREVIEW)

    def start(self) -> None:
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, name="duplicates-reader", daemon=True)
        self._thread.start()

    def wake(self) -> None:
        self._wake.set()

    def stop(self) -> None:
        self._stop.set()
        self._wake.set()
        if self._thread:
            self._thread.join(timeout=30)

    def _loop(self) -> None:
        with contextlib.suppress(AttributeError, OSError):
            os.nice(10)  # (this thread only, on Linux): the computer stays quick while photos are hashed
        while not self._stop.is_set():
            try:
                done = self.read_some()
            except Exception:
                log.exception("hashing photos for duplicates failed")
                done = 0
            if done == 0:
                self._wake.wait(IDLE)
                self._wake.clear()
