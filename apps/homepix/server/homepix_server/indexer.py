# SPDX-License-Identifier: AGPL-3.0-or-later
"""Keeping the index up to date in the background: one thread, one pass over every library at a time.

Read-only on the library (PIX-G2). A library whose drive or folder is missing, or whose folder comes up empty
or unreadable (an unmounted drive's mount point looks just like an empty folder), is offline: its photos stay
in the index and the timeline, and nothing is removed (PIX-G4). New and changed files get their date, kind,
size and thumbnails in batches, so the timeline fills in as indexing goes.
"""

import datetime as dt
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from . import drives, thumbs
from .db import Index, ItemRow
from .media import dates, scan
from .media.fingerprint import quick_hash
from .media.photos import load_photo
from .media.video import video_frame, video_meta

RESCAN_EVERY = 600.0
BATCH = 100
MOTION_MAX = 4.0  # seconds: a clip this short, at the same moment as a photo, is that photo's motion
MOTION_WINDOW = dt.timedelta(seconds=2)


@dataclass(frozen=True)
class OfflineLibrary:
    label: str
    count: int


@dataclass(frozen=True)
class IndexStatus:
    state: Literal["idle", "indexing"] = "idle"
    done: int = 0
    total: int = 0
    offline: list[OfflineLibrary] = field(default_factory=list)
    unreadable: int = 0


@dataclass(frozen=True)
class AddResult:
    result: Literal["added", "already", "overlaps"]
    label: str


@dataclass
class _Found:
    """One item read in this pass, with the moment used to match a Live Photo's clip."""

    row: ItemRow
    moment: dt.datetime | None


class Indexer:
    def __init__(self, index: Index, thumbs_dir: Path):
        self.index = index
        self.thumbs_dir = thumbs_dir
        self._status = IndexStatus(unreadable=index.unreadable_count())
        self._lock = threading.Lock()
        self._wake = threading.Event()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    # --- control ------------------------------------------------------------------------------------

    @property
    def status(self) -> IndexStatus:
        with self._lock:
            return self._status

    def start(self) -> None:
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, name="indexer", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._wake.set()
        if self._thread:
            self._thread.join(timeout=30)

    def rescan(self) -> None:
        self._wake.set()

    def add_folder(self, path: Path) -> AddResult:
        ref = drives.identify(path)
        for lib in self.index.libraries():
            if lib.drive_id != ref.drive_id:
                continue
            if lib.rel_root == ref.rel_root:
                return AddResult("already", lib.label)
            if _inside(ref.rel_root, lib.rel_root) or _inside(lib.rel_root, ref.rel_root):
                return AddResult("overlaps", lib.label)
        self.index.add_library(ref.drive_id, ref.rel_root, ref.label)
        self.rescan()
        return AddResult("added", ref.label)

    def _loop(self) -> None:
        while not self._stop.is_set():
            self.run_pass()
            self._wake.wait(RESCAN_EVERY)
            self._wake.clear()

    # --- a pass -------------------------------------------------------------------------------------

    def run_pass(self) -> None:
        offline: list[OfflineLibrary] = []
        for lib in self.index.libraries():
            if self._stop.is_set():
                return
            root = drives.locate(lib.drive_id, lib.rel_root)
            found = scan.scan(root, self._stop.is_set) if root else None
            if root is None or found is None or not _usable(root, found):
                if found is None and root is not None and self._stop.is_set():
                    return
                offline.append(OfflineLibrary(lib.label, self.index.count(lib.id)))
                continue
            self._index_library(lib.id, root, found)
        self._set(state="idle", done=0, total=0, offline=offline, unreadable=self.index.unreadable_count())

    def _index_library(self, library_id: int, root: Path, found: scan.ScanResult) -> None:
        groups = scan.group(sorted(found.files), found.sidecars)
        known = self.index.known(library_id)
        movies = self.index.movies(library_id)
        rel = {g.main: Path(g.main).relative_to(root).as_posix() for g in groups}

        todo = []
        for g in groups:
            r = rel[g.main]
            if r in movies:
                continue  # already a Live Photo's motion
            st = found.files[g.main]
            if r not in known or known[r][:2] != (st.st_size, st.st_mtime):
                todo.append(g)

        present = set(rel.values())
        unreadable = list(found.unreadable)
        vanished = [r for r in known if r not in present and not any((root / r).is_relative_to(u) for u in unreadable)]
        self.index.remove(library_id, vanished)
        self.index.clear_movies(library_id, [m for m in movies if m not in present])

        self._set(state="indexing", done=0, total=len(todo))
        read: list[_Found] = []
        for start in range(0, len(todo), BATCH):
            if self._stop.is_set():
                return
            batch = [self._read(g, rel[g.main], found.files[g.main], root) for g in todo[start : start + BATCH]]
            self.index.upsert(library_id, [f.row for f in batch])
            read.extend(batch)
            self._set(state="indexing", done=min(start + BATCH, len(todo)), total=len(todo))
        self._link_motion(library_id, read)

    def _read(self, g: scan.Group, rel: str, st, root: Path) -> _Found:
        path = Path(g.main)
        is_video = g.kind == "video"
        try:
            fingerprint = quick_hash(path, st.st_size)
        except OSError as e:
            return _Found(_error_row(g, rel, st, str(e)), None)
        try:
            taken, source, moment = dates.quick_file_date(path, "video" if is_video else "photo", st.st_mtime)
            duration = video_meta(path)["duration"] if is_video else None
            image = video_frame(path, max(thumbs.SIZES)) if is_video else load_photo(path, max(thumbs.SIZES))
            if image is None:
                raise ValueError("no picture in it")
            width, height = image.size
            if not thumbs.exists(self.thumbs_dir, fingerprint):
                thumbs.make(image, fingerprint, self.thumbs_dir)
        except Exception as e:  # a file that can't be read never stops the others
            return _Found(_error_row(g, rel, st, f"{type(e).__name__}: {e}", fingerprint), None)
        movie = Path(g.movie).relative_to(root).as_posix() if g.movie else None
        row = ItemRow(
            rel_path=rel, kind=g.kind, size=st.st_size, mtime=st.st_mtime, fingerprint=fingerprint, taken=taken,
            taken_source=source, month=int(taken[:4] + taken[5:7]), duration=duration, width=width,
            height=height, movie_rel_path=movie, error=None,
        )  # fmt: skip
        when = moment or taken
        return _Found(row, dt.datetime.fromisoformat(when) if when else None)

    def _link_motion(self, library_id: int, read: list[_Found]) -> None:
        """A short clip recorded within 2 seconds of a photo's own time is that photo's motion (a Live Photo
        or motion photo with another name), as in the old homepix. Only dates the files recorded count."""
        photos = sorted(
            (f for f in read if f.row.kind == "photo" and f.row.taken_source == "exif" and f.moment),
            key=lambda f: f.moment,
        )
        clips = [
            f
            for f in read
            if f.row.kind == "video" and f.row.taken_source == "video" and f.moment
            and f.row.duration is not None and f.row.duration <= MOTION_MAX
        ]  # fmt: skip
        pairs = []
        for clip in clips:
            match = next((p for p in photos if abs(p.moment - clip.moment) <= MOTION_WINDOW), None)
            if match and match.row.movie_rel_path is None:
                pairs.append((match.row.rel_path, clip.row.rel_path))
                photos.remove(match)
        self.index.link_motion(library_id, pairs)

    def _set(self, **changes) -> None:
        with self._lock:
            current = self._status.__dict__ | changes
            self._status = IndexStatus(**current)


def _inside(child: str, parent: str) -> bool:
    return parent == "" or child.startswith(parent.rstrip("/") + "/")


def _usable(root: Path, found: scan.ScanResult) -> bool:
    """A library folder that came up empty or unreadable is treated as missing, never as deleted photos."""
    return str(root) not in found.unreadable and str(root) not in found.empty and bool(found.files)


def _error_row(g: scan.Group, rel: str, st, error: str, fingerprint: str = "") -> ItemRow:
    return ItemRow(
        rel_path=rel, kind=g.kind, size=st.st_size, mtime=st.st_mtime, fingerprint=fingerprint, taken=None,
        taken_source=None, month=None, duration=None, width=None, height=None, movie_rel_path=None, error=error,
    )  # fmt: skip
