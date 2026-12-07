# SPDX-License-Identifier: AGPL-3.0-or-later
"""A photo's perceptual hash, the old homepix's: the usual pHash (the low frequencies of a 32x32 greyscale DCT,
each above or below their median), as a signed 64-bit int for SQLite. Taken from the whole picture shrunk to
320 px, as the old app took it from its whole-picture thumbnail; here from the viewer's 480 px preview (the
thumbnails are squares of the middle). The old app's own hashes didn't match these closely enough (measured:
tests), so every photo is hashed here."""

from pathlib import Path

import numpy as np
from PIL import Image

_N = 32
_DCT = np.cos(np.pi * np.outer(np.arange(_N), 2 * np.arange(_N) + 1) / (2 * _N))
SIZE = 320  # the size hashes were taken at in the old app


def phash(img: Image.Image) -> int:
    px = np.asarray(img.convert("L").resize((_N, _N), Image.LANCZOS), np.float64)
    low = (_DCT @ px @ _DCT.T)[:8, :8]
    bits = (low > np.median(low)).flatten()
    return int(np.packbits(bits).view(">u8")[0].astype(np.int64))


def from_preview(path: Path) -> int:
    with Image.open(path) as img:
        img.thumbnail((SIZE, SIZE))
        return phash(img)
