# SPDX-License-Identifier: AGPL-3.0-or-later
"""Reading photos for search, in the background: what each photo looks like to the search model, read from its
256 px thumbnail (a square of its middle, exactly what the model looks at), so the library's drives aren't read
again. Newest photos first; woken after each indexing pass, when new thumbnails have been made. The model is
loaded on first need, so a missing model never stops the app: the reader says why and tries again later."""

import contextlib
import logging
import os
import threading
from collections.abc import Callable
from pathlib import Path

import numpy as np
from PIL import Image

from .. import thumbs
from ..db import Index
from .model import ModelMissing

log = logging.getLogger(__name__)

LOOK = 5000  # how many unread photos to look through for ones whose thumbnail is made
RETRY = 600.0  # seconds before trying a missing model again (sooner when woken)


class Reader:
    def __init__(self, index: Index, thumbs_dir: Path, model: Callable[[], object]):
        self.index = index
        self.thumbs_dir = thumbs_dir
        self._make_model = model
        self._model = None
        self.problem: str | None = None  # why photos can't be read now (the model couldn't be had)
        self._failed: set[str] = set()  # thumbnails that couldn't be read (tried again after a restart)
        self._wake = threading.Event()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def read_some(self, limit: int = 64) -> int:
        """Read up to `limit` photos whose thumbnails are made; how many were read."""
        todo = [
            fp
            for fp in self.index.unread_fingerprints(LOOK)
            if fp not in self._failed and thumbs.path(self.thumbs_dir, fp, 256).is_file()
        ][:limit]
        if not todo:
            return 0
        if self._model is None:
            try:
                self._model = self._make_model()
                self.problem = None
            except ModelMissing as e:
                if self.problem != str(e):
                    log.warning("search can't read photos yet: %s", e)
                self.problem = str(e)
                return 0
        out = []
        for fp in todo:
            try:
                with Image.open(thumbs.path(self.thumbs_dir, fp, 256)) as im:
                    vec = self._model.embed(im.convert("RGB"))
            except Exception as e:  # (a damaged thumbnail: the others still get read)
                log.warning("couldn't read %s's thumbnail for search: %s", fp, e)
                self._failed.add(fp)
                continue
            out.append((fp, np.asarray(vec, np.float32).astype(np.float16).tobytes()))
        self.index.put_vectors(out)
        return len(out)

    def start(self) -> None:
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, name="search-reader", daemon=True)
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
            os.nice(10)  # (this thread only, on Linux): the computer stays quick while photos are read
        while not self._stop.is_set():
            try:
                read = self.read_some()
            except Exception:
                log.exception("reading photos for search failed")
                read = 0
            if read == 0:
                self._wake.wait(RETRY)
                self._wake.clear()
