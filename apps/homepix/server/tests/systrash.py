# SPDX-License-Identifier: AGPL-3.0-or-later
"""The test's own system Trash, read the same way on Linux (freedesktop.org: <tmp>/share/Trash) and on Windows (a
Recycle Bin folder: <tmp>/bin, set for every test by conftest)."""

import os
import struct
import urllib.parse
from pathlib import Path

WINDOWS = os.name == "nt"


def files(tmp_path: Path) -> list[Path]:
    """The trashed files themselves."""
    if WINDOWS:
        return sorted((tmp_path / "bin").glob("$R*"))
    return sorted((tmp_path / "share" / "Trash" / "files").glob("*"))


def origins(tmp_path: Path) -> list[str]:
    """Where each trashed file came from, as its record says."""
    out = []
    if WINDOWS:
        for info in sorted((tmp_path / "bin").glob("$I*")):
            data = info.read_bytes()
            (n,) = struct.unpack_from("<i", data, 24)
            out.append(data[28 : 28 + 2 * n].decode("utf-16-le").rstrip("\0"))
        return out
    for info in sorted((tmp_path / "share" / "Trash" / "info").glob("*.trashinfo")):
        line = next(x for x in info.read_text().splitlines() if x.startswith("Path="))
        out.append(urllib.parse.unquote(line[5:]))
    return out


def names(tmp_path: Path) -> list[str]:
    """The trashed files' own names, sorted."""
    return sorted(os.path.basename(p) for p in origins(tmp_path))
