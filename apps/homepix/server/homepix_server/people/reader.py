# SPDX-License-Identifier: AGPL-3.0-or-later
"""Reading faces in the background (the people design): every photo not read for faces yet, newest first, from
its original decoded at 1,024 px (a small face again from a bigger decode); then the people named are
recognized in the new faces. Woken after each indexing pass. Like search's reader, a missing model never stops
the app: it says why and tries again later. A photo whose drive is unplugged waits; one that can't be decoded
is marked read (with no faces), so it isn't tried at every pass."""

import contextlib
import logging
import os
import threading
from collections.abc import Callable

import numpy as np

from .. import info
from ..db import FaceRow, Index
from ..media.photos import WORK_SIZE, load_photo
from ..search.model import ModelMissing
from . import recognize

log = logging.getLogger(__name__)

RETRY = 600.0  # seconds before looking again when there's nothing to do (sooner when woken)
LOOK = 200  # unread photos looked at a time (some may be on an unplugged drive)


class FaceReader:
    def __init__(self, index: Index, finder: Callable[[], object]):
        self.index = index
        self._make_finder = finder
        self._finder = None
        self.problem: str | None = None  # why faces can't be read now
        self._waiting: set[str] = set()  # photos whose drive is unplugged (looked at again after a pass)
        self._wake = threading.Event()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def read_some(self, limit: int = 16) -> int:
        """Read up to `limit` photos for faces; how many were read (with faces or none)."""
        todo = [(i, fp) for i, fp in self.index.unread_for_faces(LOOK) if fp not in self._waiting][:limit]
        if not todo:
            return 0
        if self._finder is None:
            try:
                self._finder = self._make_finder()
                self.problem = None
            except ModelMissing as e:
                if self.problem != str(e):
                    log.warning("faces can't be read yet: %s", e)
                self.problem = str(e)
                return 0
        read = 0
        for item_id, fp in todo:
            if self._stop.is_set():
                break
            item = self.index.item(item_id)
            path = info.resolve(self.index, item) if item else None
            if path is None:  # unplugged, or gone since: later
                self._waiting.add(fp)
                continue
            try:
                img = load_photo(path, WORK_SIZE)
                found = self._finder.find(img, path)
            except Exception as e:  # (a photo that can't be decoded: no faces; the rest go on)
                log.warning("couldn't read %s for faces: %s", path.name, e)
                found = []
            self.index.put_faces(fp, [
                FaceRow(fp, x, y, w, h, score, np.asarray(emb, np.float16).tobytes(), None, 0, 0, None, px)
                for x, y, w, h, score, emb, px in found
            ])  # fmt: skip
            read += 1
        if read:
            recognize.auto_assign_if_changed(self.index, should_stop=self._stop.is_set)
        return read

    def start(self) -> None:
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, name="face-reader", daemon=True)
        self._thread.start()

    def wake(self) -> None:
        self._waiting.clear()  # (a drive may be back)
        self._wake.set()

    def stop(self) -> None:
        self._stop.set()
        self._wake.set()
        if self._thread:
            self._thread.join(timeout=30)

    def _loop(self) -> None:
        with contextlib.suppress(AttributeError, OSError):
            os.nice(10)  # (this thread only, on Linux): the computer stays quick while faces are read
        with contextlib.suppress(Exception):
            recognize.auto_assign_if_changed(self.index, should_stop=self._stop.is_set)  # (names given elsewhere)
        while not self._stop.is_set():
            try:
                read = self.read_some()
            except Exception:
                log.exception("reading faces failed")
                read = 0
            if read == 0:
                self._wake.wait(RETRY)
                self._wake.clear()
