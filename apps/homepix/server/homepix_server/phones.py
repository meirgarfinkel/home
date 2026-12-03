# SPDX-License-Identifier: AGPL-3.0-or-later
"""Paired phones (spec 16, 18). A phone is a tailnet identity (its login and device, from the helper's headers)
plus a token given at pairing, of which only the SHA-256 is kept. Each has an import of its own: Comes from is a
folder HomePix keeps for it (`<data dir>/phones/<id>/`, which only that phone can send into), Goes into a new
folder in the first library folder named after the phone. Pairing's screens are the phone app's (part 2); here
it's this function, which the tests and their test client call."""

import hashlib
import re
import secrets
import threading
import time
from dataclasses import replace
from pathlib import Path

from . import drives
from .db import ImportRow, Index, Phone

CODE_LIFE = 600  # seconds a pairing code shown on Use on your phone stays good
_UNSAFE = re.compile(r'[/\\:*?"<>|\x00-\x1f\x7f]')


def folder(data_dir: Path, phone_id: int) -> Path:
    """The folder the phone sends into."""
    return data_dir / "phones" / str(phone_id)


def folder_name(name: str) -> str:
    """The phone's name as a folder name on any system."""
    return _UNSAFE.sub("_", name).strip(" .") or "Phone"


def token_sha256(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def by_token(index: Index, token: str) -> Phone | None:
    return index.phone_by_token(token_sha256(token))


def pair(index: Index, data_dir: Path, name: str, login: str, device: str) -> tuple[int, str]:
    """Pair a phone: (its id, its token). Makes its folder, the library folder it goes into, and its import."""
    libs = index.libraries()
    if not libs:
        raise ValueError("Add a library folder first.")
    lib = min(libs, key=lambda x: x.id)
    root = drives.locate(lib.drive_id, lib.rel_root)
    if root is None:
        raise ValueError(f"{lib.label} isn't connected.")
    into = folder_name(name)
    (root / into).mkdir(exist_ok=True)
    token = secrets.token_urlsafe(32)
    # saved paused until its folder exists (the importer leaves it alone till then)
    row = ImportRow(id=None, name=name, from_drive="", from_rel="", from_label=name, into_lib=lib.id,
                    into_rel=into, empty_after=True, paused=True, phone=True)  # fmt: skip
    import_id = index.save_import(row)
    try:
        phone_id = index.add_phone(name, login, device, token_sha256(token), import_id)
        mine = folder(data_dir, phone_id)
        mine.mkdir(parents=True, exist_ok=True)
        ref = drives.identify(mine)
        index.save_import(replace(row, id=import_id, from_drive=ref.drive_id, from_rel=ref.rel_root, paused=False))
    except BaseException:
        index.remove_import(import_id)
        raise
    return phone_id, token


def pair_link(host: str, code: str) -> str:
    """What the pairing QR holds: the computer's tailnet address and a one-time code, for the HomePix app."""
    return f"homepix://pair?host={host}&code={code}"


def device_name(device: str) -> str:
    """The phone's name from its tailnet device: the app joins as `homepix-<phone name>`."""
    return device.removeprefix("homepix-") or device


class Codes:
    """The one pairing code shown now (in memory: a restart makes it stale, which only means showing a new one).
    Good for CODE_LIFE seconds and one pairing; a new one replaces it."""

    def __init__(self):
        self._lock = threading.Lock()
        self._code: str | None = None
        self._until = 0.0

    def new(self) -> tuple[str, float]:
        with self._lock:
            self._code, self._until = secrets.token_urlsafe(16), time.time() + CODE_LIFE
            return self._code, self._until

    def take(self, code: str) -> bool:
        """True once, for the current code before it runs out."""
        with self._lock:
            ok = self._code is not None and secrets.compare_digest(code, self._code) and time.time() < self._until
            if ok:
                self._code = None
            return ok
