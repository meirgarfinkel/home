# SPDX-License-Identifier: AGPL-3.0-or-later
"""An import's settings (PIX-9.2): what can be saved, said in words when it can't, and why one waits (PIX-9.10).
Ported from the old homepix's autoimport.py (problem, waiting), on drive references: Comes from is a folder
found by its drive (so a drive plugged in at another place is still found), Goes into a folder inside a
library folder."""

from pathlib import Path

from . import drives
from .db import ImportRow, Index


def _inside(child: str, parent: str) -> bool:
    """child (a folder's path inside a drive) is parent or inside it."""
    return parent == "" or child == parent or child.startswith(parent + "/")


def _within(a: Path, b: Path) -> bool:
    return a == b or b in a.parents


def comes_from(row: ImportRow) -> Path | None:
    """The Comes from folder today; None when it isn't connected."""
    return drives.locate(row.from_drive, row.from_rel)


def goes_into(index: Index, row: ImportRow) -> Path | None:
    """Where files go today (with tidy: into its year folders); None when it isn't connected."""
    lib = index.library(row.into_lib)
    root = drives.locate(lib.drive_id, lib.rel_root) if lib else None
    if root is None or not row.into_rel:
        return root
    folder = root.joinpath(*row.into_rel.split("/"))
    return folder if folder.is_dir() else None


def waiting(index: Index, row: ImportRow) -> str | None:
    """Why an import can't run just now (a drive unplugged, a folder gone), or None."""
    if comes_from(row) is None:
        return 'The "Comes from" folder isn\'t connected.'
    if goes_into(index, row) is None:
        return 'The "Goes into" folder isn\'t connected.'
    return None


def inside_library(index: Index, row: ImportRow) -> tuple[int, str] | None:
    """(library id, the folder's place in it) when Comes from is inside a library folder: it's left out of the
    library (its photos show once imported), after the owner confirms."""
    for lib in index.libraries():
        if lib.drive_id == row.from_drive and row.from_rel != lib.rel_root and _inside(row.from_rel, lib.rel_root):
            return lib.id, row.from_rel[len(lib.rel_root) :].lstrip("/")
    return None


def place_in_library(index: Index, path: Path) -> tuple[int, str] | None:
    """(library id, folder inside it, '' for itself) of a folder in the library, or None."""
    try:
        ref = drives.identify(path)
    except OSError:
        return None
    for lib in index.libraries():
        if ref.drive_id != lib.drive_id:
            continue
        if ref.rel_root == lib.rel_root:
            return lib.id, ""
        if not lib.rel_root or ref.rel_root.startswith(lib.rel_root + "/"):
            return lib.id, ref.rel_root[len(lib.rel_root) :].lstrip("/")
    return None


def problem(index: Index, row: ImportRow, data_dir: Path) -> str | None:
    """Why an import can't be saved as it is (a message to show), or None."""
    if not row.name.strip():
        return "Give it a name."
    if row.phone:  # (its Comes from is the folder HomePix keeps for it, in its own data folder on purpose)
        return None if index.library(row.into_lib) else 'Choose a "Goes into" folder inside your library.'
    comes = comes_from(row)
    if comes is None:
        return 'Choose a "Comes from" folder that exists.'
    comes, data = comes.resolve(), data_dir.resolve()
    if _within(comes, data) or _within(data, comes):
        return "That's where HomePix keeps its own files."
    for lib in index.libraries():
        if lib.drive_id != row.from_drive:
            continue
        if lib.rel_root == row.from_rel:
            return "That's a whole library folder. Choose a folder inside it, or one outside your library."
        if _inside(lib.rel_root, row.from_rel):
            return 'The "Comes from" folder can\'t contain a library folder.'
    for other in index.imports():
        if other.id == row.id or other.from_drive != row.from_drive:
            continue
        if _inside(row.from_rel, other.from_rel) or _inside(other.from_rel, row.from_rel):
            return f'"{other.name}" already imports from that folder.'
    if index.library(row.into_lib) is None:
        return 'Choose a "Goes into" folder inside your library.'
    return None
