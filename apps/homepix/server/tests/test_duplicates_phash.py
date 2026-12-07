# SPDX-License-Identifier: AGPL-3.0-or-later
"""The perceptual hash: the old homepix's, taken here from the viewer's 480 px preview (the whole picture).

Measured (plan Task 2): the old app's hash of its JPEG thumbnail and this one of the WebP preview were up to 12
bits apart for the same synthetic photo (NEAR_BITS is 4), so the old app's hashes aren't brought in: every photo
is hashed again here, and all hashes come from one path."""

import random

import numpy as np
import pytest
from PIL import Image
from synthetic import _picture

from homepix_server.duplicates.phash import phash

# the old homepix's core/duplicates.py phash, verbatim: the reference
_N = 32
_DCT = np.cos(np.pi * np.outer(np.arange(_N), 2 * np.arange(_N) + 1) / (2 * _N))


def old_phash(img):
    px = np.asarray(img.convert("L").resize((_N, _N), Image.LANCZOS), np.float64)
    low = (_DCT @ px @ _DCT.T)[:8, :8]
    bits = (low > np.median(low)).flatten()
    return int(np.packbits(bits).view(">u8")[0].astype(np.int64))


@pytest.mark.parametrize("seed", [1, 2])
def test_phash_matches_the_old_apps_values(seed):
    img = _picture(random.Random(seed), 400, 300)
    assert phash(img) == old_phash(img)
    assert -(2**63) <= phash(img) < 2**63
