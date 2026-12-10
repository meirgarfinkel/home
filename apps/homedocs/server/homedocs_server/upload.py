# SPDX-License-Identifier: AGPL-3.0-or-later
"""Documents added from a phone (or the computer's browser): saved into the Added folder, unless the same bytes
are already in the library (then nothing is written) or the file is of a kind homedocs doesn't read. A name
already taken gets " (2)", " (3)"... so nothing is overwritten. The body is written to a temporary file in the
Added folder and moved into place once it's whole."""

import hashlib
import os
import uuid
from pathlib import Path

from .config import FILE_TYPES
from .indexer import file_hash

MAX_UPLOAD_MB = 500  # a bigger file is refused (the indexer's own limit, MAX_FILE_MB, still applies to reading)
MAX_BYTES = MAX_UPLOAD_MB * 1024 * 1024


def clean_name(name: str) -> str:
    return os.path.basename(name.replace("\\", "/")).strip()


def supported(name: str) -> bool:
    return os.path.splitext(name)[1].lower() in FILE_TYPES


def known_hashes(db) -> set[str]:
    return {row[0] for row in db.execute("SELECT hash FROM files WHERE hash IS NOT NULL")}


def _unique(folder: Path, name: str) -> Path:
    stem, ext = os.path.splitext(name)
    candidate, n = folder / name, 2
    while candidate.exists():
        candidate = folder / f"{stem} ({n}){ext}"
        n += 1
    return candidate


class Upload:
    """One file being written. write() each chunk; finish() moves it into place or drops it."""

    def __init__(self, added: Path, name: str, max_bytes: int = MAX_BYTES):
        self.added, self.name, self.max_bytes = added, clean_name(name), max_bytes
        self.size, self.digest = 0, hashlib.sha256()
        self.temp: Path | None = None
        self.refused: dict | None = None
        if not self.name or not supported(self.name):
            self.refused = {"name": self.name, "status": "unsupported",
                            "why": "homedocs reads PDF, Word, Markdown and text files."}  # fmt: skip
        else:
            added.mkdir(parents=True, exist_ok=True)
            self.temp = added / f".upload-{uuid.uuid4().hex}.part"
            self.file = open(self.temp, "wb")  # noqa: SIM115 - closed in finish() or abort()

    def write(self, chunk: bytes) -> bool:
        """False once the file is over the limit (it's then dropped)."""
        if self.refused:
            return False
        self.size += len(chunk)
        if self.size > self.max_bytes:
            self.abort({"name": self.name, "status": "too_large",
                        "why": f"Bigger than {self.max_bytes // (1024 * 1024)} MB."})  # fmt: skip
            return False
        self.digest.update(chunk)
        self.file.write(chunk)
        return True

    def abort(self, result: dict) -> dict:
        self.refused = result
        self.file.close()
        self.temp.unlink(missing_ok=True)
        return result

    def _in_added_folder(self) -> bool:
        """Files added but not indexed yet (the library doesn't know their hash yet): same size, same bytes."""
        for path in self.added.iterdir():
            same_size = path != self.temp and path.is_file() and path.stat().st_size == self.size
            if same_size and file_hash(path) == self.digest.hexdigest():
                return True
        return False

    def finish(self, known: set[str]) -> dict:
        if self.refused:
            return self.refused
        self.file.close()
        if self.digest.hexdigest() in known or self._in_added_folder():
            self.temp.unlink(missing_ok=True)
            return {"name": self.name, "status": "already_here", "why": None}
        target = _unique(self.added, self.name)
        os.replace(self.temp, target)
        return {"name": target.name, "status": "saved", "why": None}


def store(added: Path, name: str, chunks, known: set[str], max_bytes: int = MAX_BYTES) -> dict:
    """Saves one whole file from an iterable of chunks (the route streams instead; see routes.py)."""
    up = Upload(added, name, max_bytes)
    for chunk in chunks:
        if not up.write(chunk):
            return up.refused
    return up.finish(known)
