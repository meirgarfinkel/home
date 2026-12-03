# SPDX-License-Identifier: AGPL-3.0-or-later
"""Receiving a paired phone's files (spec 17, 18). The phone asks which of its files are wanted (by SHA-256,
with the quick fingerprint so what's already in the library isn't sent), then sends each in chunks. A file is
written to a hidden part-file (`.receiving/<sha256>.part`, which a check never takes), so a cut-off upload
resumes from the bytes on disk, even after a restart. Once whole, its SHA-256 is checked, it gets the phone's
time and takes its place at its path on the phone (how an edited photo is known as a new version, PIX-9.6),
never over anything. Nothing is ever written outside the phone's own folder: its path is checked part by part,
and the import (the phone's own) does the rest."""

import contextlib
import hashlib
import math
import os
import re
import shutil
import threading
import time
from collections.abc import Iterable
from pathlib import Path

from . import fileops, incoming, phones
from .db import Index, Phone
from .media.scan import MEDIA_EXTS
from .safefs import free_name, rename_noreplace

MAX_FILE = 64 * 2**30  # the largest file a phone may send
RESERVE = 2**30  # free space always left on the computer's disk
PARTS_KEPT = 7 * 86400  # seconds an untouched part-file is kept (a phone that never came back)
LATEST = 4102444800.0  # 2100-01-01: a time from the phone later than this (or before 1970) is left out
RECEIVING = ".receiving"
_SHA = re.compile(r"^[0-9a-f]{64}$")
_BAD = re.compile(r'[\\:*?"<>|\x00-\x1f\x7f]')


class Refused(Exception):
    def __init__(self, status: int, message: str, received: int | None = None):
        super().__init__(message)
        self.status, self.message, self.received = status, message, received


def safe_path(path: str) -> str | None:
    """The phone's path for a file, when it's safe to use inside the phone's folder on any system; else None."""
    parts = path.split("/")
    if len(path.encode()) > 1024 or len(parts) > 16:
        return None
    for p in parts:
        if not p or p.startswith(".") or _BAD.search(p) or len(p.encode()) > 255 or p != p.strip():
            return None
    if incoming._arriving(parts[-1]) or os.path.splitext(parts[-1])[1].lower() not in MEDIA_EXTS:
        return None
    return "/".join(parts)


class Receiver:
    def __init__(self, index: Index, data_dir: Path):
        self.index, self.data_dir = index, data_dir
        self._active: set[tuple[int, str]] = set()  # files being written now: one writer each
        self._guard = threading.Lock()

    def _part(self, phone: Phone, sha256: str) -> Path:
        return phones.folder(self.data_dir, phone.id) / RECEIVING / f"{sha256}.part"

    def _received(self, phone: Phone, sha256: str) -> int:
        try:
            return self._part(phone, sha256).stat().st_size
        except FileNotFoundError:
            return 0

    # --- asking -------------------------------------------------------------------------------------------

    def wanted(self, phone: Phone, files: list[dict]) -> list[dict]:
        """Which of these the computer wants: not dealt with before, not in the library, not already waiting in
        the phone's folder. Each with what's been received of it (to resume from)."""
        self._clear_old_parts(phone)
        folder = phones.folder(self.data_dir, phone.id)
        places = fileops.Places(self.index)
        sizes = {f["size"] for f in files}
        waiting = {
            incoming.sha256_of(p, st)
            for p, st in incoming.settled(folder, time.time(), settle=0)
            if st.st_size in sizes
        }  # (only those that could match: a phone's folder holds a few files at most, between checks)
        out, asked = [], set()
        for f in files:
            sha = f["sha256"]
            if sha in asked or not _SHA.match(sha):
                continue
            asked.add(sha)
            if sha in waiting or incoming._history(self.index, sha) is not None:
                continue
            if f.get("fingerprint") and incoming._in_library(self.index, places, f["fingerprint"], f["size"], sha):
                continue
            received = self._received(phone, sha)
            if received and received == f["size"] and self._finish(phone, f):
                continue  # (all of it had arrived; a restart came before it got its place)
            out.append({"sha256": sha, "received": self._received(phone, sha)})
        return out

    def _finish(self, phone: Phone, f: dict) -> bool:
        try:
            return self.write(phone, f["sha256"], f["path"], f["time"], f["size"], f["size"], [])[1]
        except Refused:
            return False

    def _clear_old_parts(self, phone: Phone) -> None:
        here = phones.folder(self.data_dir, phone.id) / RECEIVING
        if not here.is_dir():
            return
        now = time.time()
        for p in here.iterdir():
            with contextlib.suppress(OSError):
                st = p.stat()  # (its change time: a whole part has its photo's time already)
                if p.suffix == ".part" and now - max(st.st_mtime, st.st_ctime) > PARTS_KEPT:
                    p.unlink()

    # --- sending ------------------------------------------------------------------------------------------

    def write(
        self, phone: Phone, sha256: str, path: str, when: float, start: int, total: int, chunks: Iterable[bytes]
    ) -> tuple[int, bool]:
        """Add chunks (from start) to the file being received; when it's whole, check it and give it its place.
        Returns (bytes received, whole). Raises Refused."""
        rel = safe_path(path)
        if not _SHA.match(sha256) or rel is None:
            raise Refused(400, "That isn't a photo or video this computer can take.")
        if not 0 < total <= MAX_FILE or not 0 <= start <= total:
            raise Refused(400, "That size isn't right.")
        key = (phone.id, sha256)
        with self._guard:
            busy = key in self._active
            self._active.add(key)
        if busy:
            raise Refused(409, "That file is already being received.", self._received(phone, sha256))
        try:
            return self._write(phone, sha256, rel, when, start, total, chunks)
        finally:
            with self._guard:
                self._active.discard(key)

    def _write(self, phone, sha256, rel, when, start, total, chunks) -> tuple[int, bool]:
        part = self._part(phone, sha256)
        part.parent.mkdir(parents=True, exist_ok=True)
        have = self._received(phone, sha256)
        if start != have:
            raise Refused(409, "Send it from where it stopped.", have)
        if total - start > shutil.disk_usage(part.parent).free - RESERVE:
            raise Refused(507, "The computer's disk is full.", have)
        with open(part, "ab") as out:
            try:
                for chunk in chunks:
                    room = total - out.tell()
                    out.write(chunk[:room])
                    if len(chunk) > room:
                        raise Refused(400, "More arrived than the file's size.", total)
            finally:
                out.flush()
                os.fsync(out.fileno())
            got = out.tell()
        if got < total:
            return got, False
        if _sha256(part) != sha256:
            part.unlink()
            raise Refused(422, "The file arrived damaged; send it again.", 0)
        if not math.isfinite(when) or not 0 <= when <= LATEST:
            when = time.time()
        os.utime(part, (when, when))
        self._place(phone, part, rel, sha256)
        return total, True

    def _place(self, phone: Phone, part: Path, rel: str, sha256: str) -> None:
        """At its path on the phone; when this computer can't make that (a folder name that's a file here, a
        name too long once numbered, a name Windows keeps for itself), at the top as <sha256 start><ext>."""
        mine = phones.folder(self.data_dir, phone.id)
        *dirs, name = rel.split("/")
        try:
            _rename_into(part, mine.joinpath(*dirs), name)
        except OSError:  # (a folder in the way is a FileExistsError too)
            _rename_into(part, mine, sha256[:16] + os.path.splitext(name)[1].lower())


def _rename_into(part: Path, parent: Path, name: str) -> None:
    parent.mkdir(parents=True, exist_ok=True)
    while True:
        try:
            rename_noreplace(part, parent / free_name(parent, name))
            return
        except FileExistsError:  # (taken just now: the next free name)
            continue


def _sha256(path: Path) -> str:
    d = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(1 << 20):
            d.update(chunk)
    return d.hexdigest()
