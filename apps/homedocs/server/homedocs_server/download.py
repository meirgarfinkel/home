# SPDX-License-Identifier: AGPL-3.0-or-later
"""The models the app uses, downloaded on the first run: each file from its pinned Hugging Face commit, checked
against its sha256 (models.json), resumed from a .part file if the connection drops. The development tool
(tools/fetch_models.py) uses the same functions, so there's one download path."""

import hashlib
import json
import threading
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from . import models


class DownloadError(RuntimeError):
    """A file didn't come whole or doesn't match its sha256; the message says what to do."""


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def hub_files(spec: models.ModelSpec) -> dict[str, tuple[int, str | None]]:
    """The repository's files at the pinned revision: name -> (size, sha256 if the Hub keeps one)."""
    url = f"https://huggingface.co/api/models/{spec.repo}/revision/{spec.revision}?blobs=true"
    with urllib.request.urlopen(url, timeout=60) as r:
        data = json.load(r)
    return {s["rfilename"]: (s.get("size"), (s.get("lfs") or {}).get("sha256")) for s in data["siblings"]}


def fetch(
    spec: models.ModelSpec,
    name: str,
    want: str,
    size: int | None,
    on_bytes: Callable[[int], None] = lambda n: None,
) -> Path:
    """A file of spec's, downloaded whole (size bytes) and, if want is given, matching that sha256. on_bytes is
    told each block's size as it arrives (a file already there is not reported again)."""
    dest = spec.folder / name
    if dest.is_file() and (size is None or dest.stat().st_size == size) and (not want or sha256(dest) == want):
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    have = part.stat().st_size if part.exists() else 0
    url = f"https://huggingface.co/{spec.repo}/resolve/{spec.revision}/{name}"
    req = urllib.request.Request(url, headers={"Range": f"bytes={have}-"} if have else {})
    with urllib.request.urlopen(req, timeout=60) as r, open(part, "ab" if r.status == 206 else "wb") as f:
        while block := r.read(1 << 20):
            f.write(block)
            on_bytes(len(block))
    if size is not None and part.stat().st_size != size:  # the connection ended early: resume next time
        raise DownloadError(f"{spec.key}: {name} stopped at {part.stat().st_size:,} of {size:,} bytes; try again")
    if want and sha256(part) != want:
        part.unlink()
        raise DownloadError(f"{spec.key}: {name} doesn't match its sha256; deleted, try again")
    part.replace(dest)
    return dest


@dataclass
class Progress:
    state: str = "idle"  # idle, downloading, done, error
    done: int = 0  # bytes so far, of total
    total: int = 0
    file: str | None = None
    error: str | None = None
    extra: dict = field(default_factory=dict)


class Downloader:
    """Downloads the given models in a background thread. on_done runs once they're all there."""

    def __init__(self, specs: list[models.ModelSpec], on_done: Callable[[], None] = lambda: None):
        self.specs = specs
        self.on_done = on_done
        self.progress = Progress()
        self._lock = threading.Lock()

    def pending(self) -> list[models.ModelSpec]:
        return [s for s in self.specs if not s.ready()]

    def status(self) -> dict:
        with self._lock:
            p = self.progress
            return {"state": p.state, "done": p.done, "total": p.total, "file": p.file, "error": p.error}

    def start(self) -> bool:
        """Starts the download unless one is running or nothing is missing. True if it started."""
        with self._lock:
            if self.progress.state == "downloading":
                return False
            if not self.pending():
                self.progress = Progress(state="done")
                return False
            self.progress = Progress(state="downloading")
        threading.Thread(target=self._run, daemon=True).start()
        return True

    def _set(self, **changes) -> None:
        with self._lock:
            for k, v in changes.items():
                setattr(self.progress, k, v)

    def _add(self, n: int) -> None:
        with self._lock:
            self.progress.done += n

    def _run(self) -> None:
        try:
            plan = []  # (spec, name, want, size)
            for spec in self.pending():
                hub = hub_files(spec)
                for name, want in spec.files.items():
                    size, hub_sha = hub[name]
                    plan.append((spec, name, hub_sha or want, size))
            with self._lock:
                self.progress.total = sum(size or 0 for _, _, _, size in plan)
            for spec, name, want, size in plan:
                self._set(file=name)
                fetch(spec, name, want, size, self._add)
            self._set(state="done", file=None)
            self.on_done()
        except Exception as e:  # noqa: BLE001 - shown to the owner in plain words
            self._set(state="error", error=str(e) or "The download didn't finish. Try again.")
