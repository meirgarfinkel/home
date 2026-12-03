# SPDX-License-Identifier: AGPL-3.0-or-later
"""Defaults for a new import automation, so nobody has to work out which folder (the owner, 2026-12-03): the
photo-sync folders found on this computer (iCloud for Windows, Dropbox, OneDrive), else a new folder named after
the import for the other app to fill; and the library folders, the first chosen."""

import os
from pathlib import Path

from .phones import folder_name

NEW_FOLDERS = "HomePix imports"  # in the home folder: where a new folder for an import is made

# (what it's called, where it may be in the home folder, the likeliest first)
SYNC_FOLDERS = (
    ("iCloud Photos", ("Pictures/iCloud Photos/Photos", "Pictures/iCloud Photos")),
    ("Dropbox Camera Uploads", ("Dropbox/Camera Uploads",)),
    ("OneDrive Camera Roll", ("OneDrive/Pictures/Camera Roll", "OneDrive/Pictures/Camera roll")),
)


def home() -> Path:
    return Path(os.environ.get("HOME") or Path.home())


def found() -> list[dict]:
    """The photo-sync folders on this computer, as {label, path}."""
    out = []
    for label, places in SYNC_FOLDERS:
        for rel in places:
            p = home().joinpath(*rel.split("/"))
            if p.is_dir():
                out.append({"label": label, "path": str(p)})
                break
    return out


def new_folder(name: str) -> Path:
    """The folder made for an import that has none to come from: <home>/HomePix imports/<its name>."""
    return home() / NEW_FOLDERS / folder_name(name)
