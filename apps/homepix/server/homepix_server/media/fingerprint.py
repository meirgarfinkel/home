# SPDX-License-Identifier: AGPL-3.0-or-later
# Adapted from homepix's core/util.py (GPL-3.0, same author).
"""A file's fingerprint: quick to compute, and the same wherever the file is moved or renamed."""

import hashlib
import os
from pathlib import Path


def quick_hash(path: Path, size: int) -> str:
    """Fingerprint from file size + first/last 64 KB: spots moved or renamed photos."""
    h = hashlib.sha1(str(size).encode())
    with open(path, "rb") as f:
        h.update(f.read(65536))
        if size > 131072:
            f.seek(-65536, os.SEEK_END)
            h.update(f.read(65536))
    return h.hexdigest()
