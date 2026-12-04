# SPDX-License-Identifier: AGPL-3.0-or-later
"""Reading faces in new photos, in the background, from the originals (synthetic JPEGs; a fake finder)."""

import shutil

import numpy as np
from faces_helpers import look, name, names, put
from PIL import Image
from test_db import row

from homepix_server.db import Index
from homepix_server.people import recognize
from homepix_server.people.reader import FaceReader
from homepix_server.search.model import ModelMissing

RNG = np.random.default_rng(3)
ANN = look(1, RNG)


class FakeFinder:
    """Faces by file name: a photo named ann*.jpg has one face like Ann's."""

    def __init__(self):
        self.seen = []

    def find(self, img, path):
        self.seen.append((path.name, max(img.size)))
        if path.name.startswith("ann"):
            return [(0.1, 0.1, 0.3, 0.3, 0.99, ANN, 300.0)]
        return []


def setup(tmp_path, *names_):
    recognize.forget_state()
    folder = tmp_path / "Pictures"
    folder.mkdir()
    index = Index(tmp_path / "index.db")
    lib = index.add_library(f"mount:{tmp_path}", "Pictures", "Pictures")
    for n in names_:
        Image.new("RGB", (3000, 2000), (120, 90, 60)).save(folder / n)
    index.upsert(lib, [row(n, f"2026-03-{i + 1:02d} 10:00:00", fp=f"fp-{n}") for i, n in enumerate(names_)])
    return index, folder


def test_new_photos_get_their_faces_and_named_people_are_recognized(tmp_path):
    index, _ = setup(tmp_path, "ann1.jpg", "trees.jpg")
    named = [put(index, look(1, RNG), f"old{i}", px=200) for i in range(3)]
    name(index, named, "Ann")
    finder = FakeFinder()
    reader = FaceReader(index, lambda: finder)
    assert reader.read_some() == 2
    assert sorted(finder.seen) == [("ann1.jpg", 1024), ("trees.jpg", 1024)]  # decoded at 1,024
    found = index.db.execute("SELECT id, px FROM faces WHERE fingerprint = 'fp-ann1.jpg'").fetchall()
    assert len(found) == 1 and found[0][1] == 300.0
    assert names(index)[found[0][0]] == "Ann"
    assert index.unread_for_faces(10) == [] and reader.read_some() == 0


def test_an_unplugged_library_is_left_for_later(tmp_path):
    index, folder = setup(tmp_path, "ann1.jpg")
    shutil.move(folder, tmp_path / "away")
    reader = FaceReader(index, FakeFinder)
    assert reader.read_some() == 0
    assert len(index.unread_for_faces(10)) == 1  # not marked read
    shutil.move(tmp_path / "away", folder)
    reader.wake()  # (after the indexing pass that sees the drive back)
    assert reader.read_some() == 1


def test_a_photo_that_cant_be_decoded_is_marked_read_and_the_rest_go_on(tmp_path):
    index, folder = setup(tmp_path, "ann1.jpg", "broken.jpg")
    (folder / "broken.jpg").write_bytes(b"not a photo")
    reader = FaceReader(index, FakeFinder)
    assert reader.read_some() == 2
    assert index.unread_for_faces(10) == []
    assert index.db.execute("SELECT count(*) FROM faces").fetchone()[0] == 1


def test_a_missing_model_is_said_and_tried_again_later(tmp_path):
    index, _ = setup(tmp_path, "ann1.jpg")

    def missing():
        raise ModelMissing("no network")

    reader = FaceReader(index, missing)
    assert reader.read_some() == 0
    assert reader.problem == "no network"
    assert len(index.unread_for_faces(10)) == 1
