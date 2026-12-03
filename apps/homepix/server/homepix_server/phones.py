# SPDX-License-Identifier: AGPL-3.0-or-later
"""Paired phones (spec 16, 18). A phone is a tailnet identity (its login and device, from the helper's headers)
plus a token given at pairing, of which only the SHA-256 is kept. Each has an import of its own: Comes from is a
folder HomePix keeps for it (`<data dir>/phones/<id>/`, which only that phone can send into), Goes into a new
folder in the first library folder named after the phone. Pairing's screens are the phone app's (part 2); here
it's this function, which the tests and their test client call."""

import hashlib
import re
import secrets
from dataclasses import replace
from pathlib import Path

from . import drives
from .db import ImportRow, Index, Phone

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
