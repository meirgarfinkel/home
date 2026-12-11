# SPDX-License-Identifier: AGPL-3.0-or-later
"""Rotate (PIX-6.1): a quarter turn clockwise, written as the photo's orientation only (lossless), undoable. Its
size, face boxes, thumbnails and previews turn with it. Synthetic photos only; each test has its own Trash."""

import datetime as dt
import random
import shutil

import numpy as np
import pytest
from PIL import Image
from synthetic import write_photo, write_video

from homepix_server import fileops as fo
from homepix_server import thumbs, views
from homepix_server.db import FaceRow, Index
from homepix_server.indexer import Indexer
from homepix_server.media import metadata

pytestmark = pytest.mark.skipif(shutil.which("exiftool") is None, reason="ExifTool isn't installed here")

REL = "2024/IMG_1.jpg"


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))
    lib = tmp_path / "lib"
    write_photo(lib / REL, dt.datetime(2024, 5, 1, 10), random.Random(1), size=(80, 40))
    index = Index(tmp_path / "data" / "index.db")
    indexer = Indexer(index, tmp_path / "data" / "thumbs")
    index.media_dirs = (indexer.thumbs_dir, indexer.views_dir)
    indexer.add_folder(lib)
    indexer.run_pass()
    return index, indexer, lib


def item(index, rel=REL):
    return index.item_at(index.libraries()[0].id, rel)


def size(index):
    return index.db.execute("SELECT width, height FROM items WHERE rel_path = ?", (REL,)).fetchone()


def boxes(index, fp):
    return [tuple(round(v, 6) for v in r) for r in index.db.execute(
        "SELECT x, y, w, h FROM faces WHERE fingerprint = ?", (fp,)).fetchall()]  # fmt: skip


def rotate(index, lib):
    return fo.run(index, "details", "Rotated IMG_1.jpg", fo.plan_rotate(index, lib / REL))


def test_turned_cycle():
    seen = [1]
    for _ in range(4):
        seen.append(metadata.turned(seen[-1]))
    assert seen == [1, 6, 3, 8, 1]
    assert metadata.turned(2) in range(1, 9)  # a flipped photo turns too


def test_move_box_quarter_turn():
    got = metadata.move_box((0.1, 0.2, 0.3, 0.4), 1, 6)
    assert tuple(round(v, 6) for v in got) == (0.4, 0.1, 0.4, 0.3)


def test_rotate_writes_orientation_6(home):
    index, _, lib = home
    r = rotate(index, lib)
    assert r.finished == 1 and not r.skipped
    assert metadata.read([lib / REL])[str(lib / REL)].orientation == 6
    rotate(index, lib)
    assert metadata.read([lib / REL])[str(lib / REL)].orientation == 3


def test_rotate_swaps_size_and_turns_faces(home):
    index, _, lib = home
    fp = item(index).fingerprint
    index.add_faces([FaceRow(fp, 0.1, 0.2, 0.3, 0.4, 0.9, b"\0" * 16, None, 0, 0, None, 100.0)])
    assert size(index) == (80, 40)
    rotate(index, lib)
    new = item(index).fingerprint
    assert size(index) == (40, 80)
    assert boxes(index, new) == [(0.4, 0.1, 0.4, 0.3)]


def picture(path) -> np.ndarray:
    with Image.open(path) as im:
        return np.asarray(im.convert("L"), dtype=float)


def test_rotate_turns_thumbnails_and_previews(home):
    index, _, lib = home
    old = item(index).fingerprint
    was = picture(thumbs.path(index.media_dirs[0], old, 256))  # (thumbnails are square: compared by their pixels)
    rotate(index, lib)
    new = item(index).fingerprint
    now = picture(thumbs.path(index.media_dirs[0], new, 256))
    assert np.abs(now - np.rot90(was, -1)).mean() < np.abs(now - was).mean() / 3
    with Image.open(views.screen_path(index.media_dirs[1], new, views.PREVIEW)) as im:
        assert im.width < im.height


def test_undo_rotate_restores_all(home):
    index, _, lib = home
    fp = item(index).fingerprint
    index.add_faces([FaceRow(fp, 0.1, 0.2, 0.3, 0.4, 0.9, b"\0" * 16, None, 0, 0, None, 100.0)])
    rotate(index, lib)
    fo.undo(index)
    assert metadata.read([lib / REL])[str(lib / REL)].orientation == 1
    assert item(index).fingerprint == fp
    assert size(index) == (80, 40)
    assert boxes(index, fp) == [(0.1, 0.2, 0.3, 0.4)]
    with Image.open(views.screen_path(index.media_dirs[1], fp, views.PREVIEW)) as im:
        assert im.width > im.height


def test_four_turns_come_back(home):
    index, _, lib = home
    fp = item(index).fingerprint
    index.add_faces([FaceRow(fp, 0.1, 0.2, 0.3, 0.4, 0.9, b"\0" * 16, None, 0, 0, None, 100.0)])
    for _ in range(4):
        rotate(index, lib)
    assert metadata.read([lib / REL])[str(lib / REL)].orientation == 1
    assert size(index) == (80, 40)
    assert boxes(index, item(index).fingerprint) == [(0.1, 0.2, 0.3, 0.4)]


def test_png_without_orientation_gets_6(home, tmp_path):
    index, indexer, lib = home
    Image.new("RGB", (30, 20), "red").save(lib / "2024/plain.png")
    indexer.run_pass()
    fo.run(index, "details", "x", fo.plan_rotate(index, lib / "2024/plain.png"))
    assert metadata.read([lib / "2024/plain.png"])[str(lib / "2024/plain.png")].orientation == 6


def test_video_cant_rotate(home):
    index, indexer, lib = home
    write_video(lib / "2024/clip.mp4", random.Random(3))
    d = metadata.read([lib / "2024/clip.mp4"])[str(lib / "2024/clip.mp4")]
    with pytest.raises(metadata.CantChange):
        metadata.rotate_changes(lib / "2024/clip.mp4", d)
