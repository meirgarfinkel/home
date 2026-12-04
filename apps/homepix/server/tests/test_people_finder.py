# SPDX-License-Identifier: AGPL-3.0-or-later
"""Finding faces (the old homepix's finder): boxes as fractions of the photo, small faces read again from a
bigger decode, tiny ones left out. Synthetic images only."""

from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from homepix_server.people.finder import Finder

MODELS = Path.home() / ".local/share/homepix/models"


class Rec:
    def __init__(self, seen):
        self.seen = seen

    def alignCrop(self, src, row):  # noqa: N802 (OpenCV's name)
        self.seen.append((src.shape[1], [float(v) for v in row[:4]]))
        return np.zeros((112, 112, 3), np.uint8)

    def feature(self, img):
        return np.ones((1, 128), np.float32)


class Det:
    def __init__(self, rows):
        self.rows = rows

    def setInputSize(self, size):  # noqa: N802
        pass

    def detect(self, img):
        return 1, np.array(self.rows, np.float32)


def fake(rows, seen):
    import cv2

    f = object.__new__(Finder)
    f.cv2, f.det, f.rec = cv2, Det(rows), Rec(seen)
    return f


def test_small_faces_are_read_from_a_bigger_decode(tmp_path):
    """A face 40 pixels across in the 1,024 px photo the detector looks at is read again from the photo decoded
    big enough for it to be 112 (the recognizer's size), its box and landmarks scaled; a big face isn't."""
    Image.new("RGB", (4096, 3072), "gray").save(tmp_path / "big.jpg")
    small = [100, 100, 40, 40] + [110, 110, 130, 110, 120, 120, 112, 130, 128, 130] + [0.95]
    big = [500, 300, 200, 200] + [550, 350, 650, 350, 600, 400, 560, 450, 640, 450] + [0.99]
    seen = []
    found = fake([small, big], seen).find(Image.new("RGB", (1024, 768)), tmp_path / "big.jpg")
    k = seen[0][0] / 1024
    assert seen[0][0] > 2800 and seen[0][1] == pytest.approx([100 * k, 100 * k, 40 * k, 40 * k])
    assert seen[1][0] == 1024 and seen[1][1] == [500, 300, 200, 200]
    assert [round(f[6]) for f in found] == [round(40 * k), 200] and 40 * k >= 112
    assert found[0][:4] == (100 / 1024, 100 / 768, 40 / 1024, 40 / 768)
    assert np.linalg.norm(found[0][5]) == pytest.approx(1.0)


def test_faces_under_36_px_are_ignored():
    tiny = [10, 10, 30, 30] + [0] * 10 + [0.95]
    ok = [100, 100, 50, 50] + [0] * 10 + [0.95]
    found = fake([tiny, ok], []).find(Image.new("RGB", (1024, 768)), None)
    assert len(found) == 1 and found[0][2] == 50 / 1024


@pytest.mark.skipif(not (MODELS / "face_embed.onnx").exists(), reason="the face models aren't on this computer")
def test_a_photo_with_no_face_has_none():
    g = np.linspace(0, 255, 1024 * 768 * 3).reshape(768, 1024, 3).astype(np.uint8)
    assert Finder(MODELS).find(Image.fromarray(g), None) == []
