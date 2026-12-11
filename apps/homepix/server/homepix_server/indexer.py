# SPDX-License-Identifier: AGPL-3.0-or-later
"""Keeping the index up to date in the background: one thread, one pass over every library at a time.

Read-only on the library (PIX-G2). A library whose drive or folder is missing, or whose folder comes up empty
or unreadable (an unmounted drive's mount point looks just like an empty folder), is offline: its photos stay
in the index and the timeline, and nothing is removed (PIX-G4). The same holds if the drive goes away while
it's being read: the pass for that library stops and nothing it couldn't read is marked unreadable. New and
changed files get their date, kind, size and thumbnails in batches, so the timeline fills in as indexing goes.
Hidden folders are never added (a library's own hidden folders are never entered; see media/scan.py).
"""

import logging
import os
import threading
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Literal

from . import drives, oldapp, portable, thumbs, views
from .db import READ_ERROR, Index, ItemRow
from .media import dates, scan
from .media.fingerprint import quick_hash
from .media.photos import load_photo, photo_size
from .media.video import video_frame, video_meta

log = logging.getLogger("homepix.indexer")

RESCAN_EVERY = 600.0
RETRY_AFTER_ERROR = 30.0
BATCH = 100


@dataclass(frozen=True)
class OfflineLibrary:
    label: str
    count: int


@dataclass(frozen=True)
class IndexStatus:
    state: Literal["idle", "indexing", "error"] = "idle"
    done: int = 0
    total: int = 0
    scanning: str | None = None  # the library being looked through, before its files are counted
    offline: list[OfflineLibrary] = field(default_factory=list)
    unreadable: int = 0
    message: str | None = None


@dataclass(frozen=True)
class AddResult:
    result: Literal["added", "already", "overlaps", "hidden"]
    label: str


class DriveGone(Exception):
    """The library's folder went away while it was being read (a drive pulled out)."""


class Indexer:
    def __init__(self, index: Index, thumbs_dir: Path, views_dir: Path | None = None, old_settings: Path | None = None):
        self.index = index
        self.old_settings = old_settings  # the old homepix's settings.json: its left-out folders carry over
        self.thumbs_dir = thumbs_dir
        self.views_dir = views_dir or thumbs_dir.parent / "views"  # (as the server's)
        # held while a library is scanned and its index updated; a change to files holds it too (changes.py),
        # so the two never interleave (a file mid-move would look deleted)
        self.held = threading.Lock()
        self.on_pass: Callable[[], None] | None = None  # after each pass (new thumbnails: search reads them)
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

    def request_stop(self) -> None:
        """Ask the thread to stop (at its next check), without waiting: it lets go of the library at once."""
        self._stop.set()
        self._wake.set()

    def stop(self) -> None:
        self._stop.set()
        self._wake.set()
        if self._thread:
            self._thread.join(timeout=30)

    def rescan(self) -> None:
        self._wake.set()

    def add_folder(self, path: Path) -> AddResult:
        if any(part.startswith(".") for part in path.resolve().parts):
            return AddResult("hidden", path.name)
        ref = drives.identify(path)
        for lib in self.index.libraries():
            if lib.drive_id != ref.drive_id:
                continue
            if lib.rel_root == ref.rel_root:
                return AddResult("already", lib.label)
            if _inside(ref.rel_root, lib.rel_root) or _inside(lib.rel_root, ref.rel_root):
                return AddResult("overlaps", lib.label)
        try:
            self.index.add_library(ref.drive_id, ref.rel_root, ref.label)
        except Exception:  # added a moment ago by another request
            return AddResult("already", ref.label)
        if self.old_settings is not None:
            oldapp.carry_over_left_out(self.index, self.old_settings)
        self._set(state="indexing", done=0, total=0, scanning=ref.label, message=None)
        self.rescan()
        return AddResult("added", ref.label)

    def index_now(self, library_id: int, rel_paths: list[str]) -> None:
        """Read these files of a library folder into the index now (an import's, so they're in the timeline as
        soon as the import is done). The caller holds `held` (a change to files does)."""
        lib = self.index.library(library_id)
        root = drives.locate(lib.drive_id, lib.rel_root) if lib else None
        if root is None or not rel_paths:
            return
        paths = [root.joinpath(*r.split("/")) for r in rel_paths]
        stats = {}
        for path in paths:
            try:
                stats[str(path)] = path.stat()
            except OSError:
                continue
        main = [p for p in stats if os.path.splitext(p)[1].lower() not in scan.SIDECAR_EXTS]
        sides = {p for p in stats if os.path.splitext(p)[1].lower() in scan.SIDECAR_EXTS}
        rows = []
        for g in scan.group(sorted(main), sides):
            rel = Path(g.main).relative_to(root).as_posix()
            try:
                rows.append(self._read(g, rel, stats[g.main], root))
            except DriveGone:
                return
        self.index.upsert(library_id, rows)
        self.index.link_motion(library_id)

    def _loop(self) -> None:
        while not self._stop.is_set():
            wait = RESCAN_EVERY
            try:
                self.run_pass()
                if self.on_pass:
                    self.on_pass()
            except Exception as e:  # never stop indexing for good; say so, and try again soon
                log.exception("indexing failed")
                self._set(state="error", scanning=None, message=f"Indexing stopped: {e}. Trying again shortly.")
                wait = RETRY_AFTER_ERROR
            self._wake.wait(wait)
            self._wake.clear()

    # --- a pass -------------------------------------------------------------------------------------

    def run_pass(self) -> None:
        offline: list[OfflineLibrary] = []
        for lib in self.index.libraries():
            if self._stop.is_set():
                return
            self._set(state="indexing", done=0, total=0, scanning=lib.label, message=None)
            later = plan = None
            with self.held:  # the scan and what it removes agree with each other: no change in between
                root = drives.locate(lib.drive_id, lib.rel_root)
                if root is not None:  # (first time here: what its portable copy knows, so it isn't read again)
                    portable.bring_in(self.index, lib.id, root)
                found = scan.scan(root, self._stop.is_set) if root else None
                if self._stop.is_set():
                    return
                if root is None or found is None or not _usable(root, found):
                    offline.append(OfflineLibrary(lib.label, self.index.count(lib.id)))
                    continue
                plan = self._plan_library(lib.id, root, found)
            try:
                later = self._read_library(plan)  # held per batch only: a change waits one batch, not the pass
            except DriveGone:
                offline.append(OfflineLibrary(lib.label, self.index.count(lib.id)))
            if later:
                later()  # the previews: slow the first time, so not while changes wait
            if self._stop.is_set():
                return
        self._set(
            state="idle",
            done=0,
            total=0,
            scanning=None,
            offline=offline,
            unreadable=self.index.unreadable_count(),
            message=None,
        )

    def _plan_library(self, library_id: int, root: Path, found: scan.ScanResult) -> dict:
        """What vanished goes from the index (under the held lock, with the scan); returns what's to read."""
        left = self.index.left_out(library_id)
        inside_left = lambda r: any(r.startswith(d + "/") for d in left)  # noqa: E731
        groups = scan.group(sorted(found.files), found.sidecars)
        known = self.index.known(library_id)
        movies = self.index.movies(library_id)
        rel = {g.main: Path(g.main).relative_to(root).as_posix() for g in groups}
        groups = [g for g in groups if not inside_left(rel[g.main])]  # left out: not read (Settings)
        present = set(rel.values()) | {Path(g.movie).relative_to(root).as_posix() for g in groups if g.movie}

        todo = []
        for g in groups:
            r = rel[g.main]
            if r in movies:
                continue  # a Live Photo's motion, paired by time
            st = found.files[g.main]
            k = known.get(r)
            if k is None or (k.size, k.mtime) != (st.st_size, st.st_mtime) or (k.error or "").startswith(READ_ERROR):
                todo.append(g)

        unreadable = list(found.unreadable)
        vanished = [
            r
            for r in known
            if r not in present and not inside_left(r) and not any((root / r).is_relative_to(u) for u in unreadable)
        ]
        self.index.remove(library_id, vanished)
        self.index.clear_movies(library_id, [m for m in movies if m not in present and not inside_left(m)])
        return {"library_id": library_id, "root": root, "found": found, "groups": groups, "known": known,
                "movies": movies, "rel": rel, "todo": todo}  # fmt: skip

    def _read_library(self, plan: dict):
        """Read what's new or changed, a batch at a time: reading (decoding, thumbnails) outside the held lock,
        saving under it, only for files still as the scan found them (one a change moved meanwhile is the next
        pass's). Returns what's left to do afterwards (the previews)."""
        library_id, root, found, rel, todo = (plan[k] for k in ("library_id", "root", "found", "rel", "todo"))
        groups, known, movies = plan["groups"], plan["known"], plan["movies"]
        self._set(state="indexing", done=0, total=len(todo), scanning=None)
        for start in range(0, len(todo), BATCH):
            if self._stop.is_set():
                break
            batch = todo[start : start + BATCH]
            rows = [self._read(g, rel[g.main], found.files[g.main], root) for g in batch]
            with self.held:
                if self.index.library(library_id) is None:
                    return None  # removed meanwhile (Remove in the menu): nothing more to do for it
                keep = [row for g, row in zip(batch, rows, strict=True) if _unchanged(g.main, found.files[g.main])]
                self.index.upsert(library_id, keep)
            self._set(state="indexing", done=min(start + BATCH, len(todo)), total=len(todo))
        with self.held:
            if self.index.library(library_id) is None:
                return None
            self.index.link_motion(library_id)
        just_read = {g.main for g in todo}
        rest = [g for g in groups if g.main not in just_read]
        return lambda: self._make_missing_previews(rest, rel, known, movies, root)

    def _make_missing_previews(self, groups, rel, known, movies, root: Path) -> None:
        """Previews for photos indexed before previews existed (those read in this pass got theirs then), and
        thumbnails for photos brought in from a portable copy (made on another computer)."""
        missing = []
        for g in groups:
            k = known.get(rel[g.main])
            if rel[g.main] in movies or k is None or k.error or not k.fingerprint:
                continue
            has_preview = views.screen_path(self.views_dir, k.fingerprint, views.PREVIEW).is_file()
            if not has_preview or not thumbs.exists(self.thumbs_dir, k.fingerprint):
                missing.append((g, k.fingerprint))
        for n, (g, fingerprint) in enumerate(missing):
            if self._stop.is_set():
                return
            if n % BATCH == 0:
                self._set(state="indexing", done=n, total=len(missing), scanning=None)
            try:
                path = Path(g.main)
                size = max(views.PREVIEW, *thumbs.SIZES)
                image = video_frame(path, size) if g.kind == "video" else load_photo(path, size)
                if image is not None:
                    if not thumbs.exists(self.thumbs_dir, fingerprint):
                        thumbs.make(image, fingerprint, self.thumbs_dir)
                    views.save_preview(image, fingerprint, self.views_dir)
            except OSError:
                if not root.is_dir():
                    raise DriveGone(str(root)) from None
            except Exception:  # noqa: BLE001  one photo that can't be decoded never stops the others
                log.debug("no preview for %s", g.main)

    def _read(self, g: scan.Group, rel: str, st, root: Path) -> ItemRow:
        path = Path(g.main)
        is_video = g.kind == "video"
        movie = Path(g.movie).relative_to(root).as_posix() if g.movie else None
        base = ItemRow(
            rel_path=rel, kind=g.kind, size=st.st_size, mtime=st.st_mtime, fingerprint="", taken=None,
            taken_source=None, month=None, duration=None, width=None, height=None, movie_rel_path=movie, error=None,
        )  # fmt: skip
        try:
            fingerprint = quick_hash(path, st.st_size)
            taken, source, _moment = dates.quick_file_date(path, "video" if is_video else "photo", st.st_mtime)
            duration = video_meta(path)["duration"] if is_video else None
            image = video_frame(path, max(thumbs.SIZES)) if is_video else load_photo(path, max(thumbs.SIZES))
            if image is None:
                raise ValueError("no picture in it")
            if not thumbs.exists(self.thumbs_dir, fingerprint):
                thumbs.make(image, fingerprint, self.thumbs_dir)
            views.save_preview(image, fingerprint, self.views_dir)
            size = image.size if is_video else photo_size(path)
        except OSError as e:
            if not root.is_dir():
                raise DriveGone(str(root)) from e  # the drive went away: stop, mark nothing unreadable
            return replace(base, error=f"{READ_ERROR} {e}")  # tried again next pass
        except Exception as e:  # a file that can't be decoded never stops the others
            return replace(base, error=f"{type(e).__name__}: {e}")
        return replace(
            base,
            fingerprint=fingerprint,
            taken=taken,
            taken_source=source,
            month=int(taken[:4] + taken[5:7]),
            duration=duration,
            # (a photo's own size, not the decoded copy's: duplicates keep the one with the most pixels)
            width=size[0],
            height=size[1],
        )

    def _set(self, **changes) -> None:
        with self._lock:
            self._status = replace(self._status, **changes)


def _unchanged(path, st) -> bool:
    """The file is still where the scan found it, as it was then."""
    try:
        now = os.stat(path)
    except OSError:
        return False
    return (now.st_size, now.st_mtime) == (st.st_size, st.st_mtime)


def _inside(child: str, parent: str) -> bool:
    return parent == "" or child.startswith(parent.rstrip("/") + "/")


def _usable(root: Path, found: scan.ScanResult) -> bool:
    """A library folder that came up empty or unreadable is treated as missing, never as deleted photos."""
    return str(root) not in found.unreadable and str(root) not in found.empty and bool(found.files)
