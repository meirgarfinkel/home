# SPDX-License-Identifier: AGPL-3.0-or-later
"""Reading photos for search, in the background, from the thumbnails the app already has."""

import numpy as np
from PIL import Image
from test_db import row

from homepix_server import thumbs
from homepix_server.db import Index
from homepix_server.search.model import ModelMissing
from homepix_server.search.reader import Reader


class FakeModel:
    def __init__(self):
        self.seen = []

    def embed(self, img):
        self.seen.append(img.size)
        v = np.zeros(512, np.float32)
        v[0] = 1
        return v


def setup(tmp_path, *fps, made=None):
    index = Index(tmp_path / "index.db")
    lib = index.add_library("drive-1", "Pictures", "Pictures")
    index.upsert(lib, [row(f"{fp}.jpg", f"2026-03-{i + 1:02d} 10:00:00", fp=fp) for i, fp in enumerate(fps)])
    folder = tmp_path / "thumbs"
    for fp in fps if made is None else made:
        thumbs.make(Image.new("RGB", (800, 600), (10, 200, 30)), fp, folder)
    return index, folder


def test_photos_with_thumbnails_are_read_and_stored(tmp_path):
    index, folder = setup(tmp_path, "aa11", "bb22")
    model = FakeModel()
    reader = Reader(index, folder, lambda: model)
    assert reader.read_some() == 2
    assert index.reading_progress() == (2, 2)
    assert model.seen == [(256, 256), (256, 256)]
    assert reader.read_some() == 0


def test_a_photo_without_its_thumbnail_waits(tmp_path):
    index, folder = setup(tmp_path, "aa11", made=[])
    assert Reader(index, folder, FakeModel).read_some() == 0
    assert index.reading_progress() == (0, 1)


def test_a_broken_thumbnail_does_not_stop_the_others(tmp_path):
    index, folder = setup(tmp_path, "aa11", "bb22")
    thumbs.path(folder, "bb22", 256).write_bytes(b"not a picture")
    reader = Reader(index, folder, FakeModel)
    assert reader.read_some() == 1
    assert index.vectors()[0] == ["aa11"]
    assert reader.read_some() == 0  # (not tried again and again)


def test_a_missing_model_leaves_the_app_running(tmp_path):
    index, folder = setup(tmp_path, "aa11")

    def missing():
        raise ModelMissing("couldn't download clip_vision.onnx (no network)")

    reader = Reader(index, folder, missing)
    assert reader.read_some() == 0
    assert reader.problem == "couldn't download clip_vision.onnx (no network)"


def test_it_reads_in_the_background_until_stopped(tmp_path):
    index, folder = setup(tmp_path, "aa11", "bb22")
    reader = Reader(index, folder, FakeModel)
    reader.start()
    try:
        for _ in range(100):
            if index.reading_progress() == (2, 2):
                break
            reader.wake()
            import time

            time.sleep(0.02)
    finally:
        reader.stop()
    assert index.reading_progress() == (2, 2)


def test_the_indexer_wakes_search_after_a_pass(tmp_path):
    from homepix_server.indexer import Indexer

    index = Index(tmp_path / "index.db")
    indexer = Indexer(index, tmp_path / "thumbs")
    woken = []
    indexer.on_pass = lambda: woken.append(1)
    indexer.start()
    try:
        import time

        for _ in range(100):
            if woken:
                break
            time.sleep(0.02)
    finally:
        indexer.stop()
    assert woken
