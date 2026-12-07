# SPDX-License-Identifier: AGPL-3.0-or-later
"""Searching: people, dates and a description together (the search design)."""

import datetime as dt
import time
import zlib

import numpy as np
from test_db import row

from homepix_server.db import FaceRow, Index
from homepix_server.search.engine import Search, nothing_found
from homepix_server.search.model import ModelMissing
from homepix_server.search.words import read

NAMES = ["Meir Garfinkel", "Yedida Garfinkel", "Meir Cohen", "Ann Lee"]
TODAY = dt.date(2026, 12, 4)


def onehot(i: int) -> np.ndarray:
    v = np.zeros(512, np.float32)
    v[i] = 1
    return v


class FakeText:
    """A phrase's reading: one number set, chosen by the phrase."""

    def phrase(self, text: str) -> np.ndarray:
        return onehot(zlib.crc32(text.encode()) % 512)


def slot(text: str) -> int:
    return zlib.crc32(text.encode()) % 512


def noise(seed: int, toward: str | None = None, strength: float = 0.0) -> bytes:
    """A photo's reading: random, with its likeness to "boat" set (`strength`) or small (a photo of nothing in
    particular)."""
    rng = np.random.default_rng(seed)
    v = rng.standard_normal(512).astype(np.float32) * 0.03
    v[slot("boat")] = strength if toward else rng.uniform(-0.01, 0.01)
    return v.astype(np.float16).tobytes()


class Lib:
    def __init__(self, tmp_path):
        self.index = Index(tmp_path / "index.db")
        self.lib = self.index.add_library("drive-1", "Pictures", "Pictures")
        self.n = 0

    def add(self, taken="2025-06-01 10:00:00", vec=None, people=(), source="exif", read=True):
        self.n += 1
        fp = f"fp{self.n:04d}"
        r = row(f"{fp}.jpg", taken, fp=fp)
        self.index.upsert(self.lib, [r.__class__(**{**r.__dict__, "taken_source": source})])
        if read:
            self.index.put_vectors([(fp, vec or noise(self.n))])
        self.index.add_faces([FaceRow(fp, 0, 0, 1, 1, 1, None, self.index.person_id(p), 0, 0, None) for p in people])
        return next(c.id for c in self.index.search_candidates([], "fingerprint = ?", [fp]))

    def search(self, text=None):
        for name in NAMES:
            self.index.person_id(name)
        return Search(self.index, FakeText)


def ids(found, key):
    return next((g.ids for g in found.groups if g.key == key), [])


def test_a_description_finds_the_photos_that_stand_out(tmp_path):
    lib = Lib(tmp_path)
    boats = [lib.add(vec=noise(100 + i, "boat", 0.5)) for i in range(3)]
    for _ in range(37):
        lib.add()
    found = lib.search().run("boat", TODAY)
    assert sorted(ids(found, "matches")) == sorted(boats)
    assert found.parts == ['"boat"']


def test_people_and_a_date_narrow_a_description(tmp_path):
    lib = Lib(tmp_path)
    hers = lib.add("2026-05-04 12:00:00", noise(1, "boat", 0.5), people=["Ann Lee"])
    lib.add("2025-05-04 12:00:00", noise(2, "boat", 0.5), people=["Ann Lee"])
    lib.add("2026-05-04 12:00:00", noise(3, "boat", 0.5))
    for _ in range(37):
        lib.add()
    found = lib.search().run("ann lee on a boat in 2026", TODAY)
    assert ids(found, "matches") == [hers]


def test_the_bar_is_the_whole_librarys_not_the_narrowed_photos(tmp_path):
    lib = Lib(tmp_path)
    for i in range(5):  # Ann's photos: all a little like a boat, none clearly
        lib.add(vec=noise(i, "boat", 0.015), people=["Ann Lee"])
    for i in range(3):
        lib.add(vec=noise(50 + i, "boat", 0.5))
    for _ in range(32):
        lib.add()
    found = lib.search().run("ann lee boat", TODAY)
    assert ids(found, "matches") == []


def test_names_and_dates_alone_are_newest_first_by_month(tmp_path):
    lib = Lib(tmp_path)
    march = lib.add("2026-03-10 10:00:00", people=["Ann Lee"])
    may1 = lib.add("2026-05-01 10:00:00", people=["Ann Lee"])
    may2 = lib.add("2026-05-20 10:00:00", people=["Ann Lee"])
    lib.add("2025-05-20 10:00:00", people=["Ann Lee"])
    found = lib.search().run("ann lee 2026", TODAY)
    assert [(g.key, g.ids) for g in found.groups] == [("2026-05", [may2, may1]), ("2026-03", [march])]


def test_a_date_alone_finds_that_day(tmp_path):
    lib = Lib(tmp_path)
    that_day = lib.add("2026-05-04 23:59:00")
    lib.add("2026-05-05 00:00:00")
    found = lib.search().run("may 4, 2026", TODAY)
    assert found.total == 1 and ids(found, "2026-05") == [that_day] and found.parts == ["May 4, 2026"]


def test_a_date_guessed_from_the_file_comes_last_under_its_heading(tmp_path):
    lib = Lib(tmp_path)
    sure = lib.add("2026-05-04 10:00:00")
    guessed = lib.add("2026-05-04 11:00:00", source="file-modified")
    found = lib.search().run("may 4, 2026", TODAY)
    assert [(g.key, g.title, g.ids) for g in found.groups] == [
        ("2026-05", None, [sure]),
        ("guessed", "Dates guessed", [guessed]),
    ]


def test_a_shared_first_name_returns_which_and_no_groups(tmp_path):
    lib = Lib(tmp_path)
    lib.add(people=["Meir Cohen"])
    found = lib.search().run("meir", TODAY)
    assert found.groups == [] and found.which[0].names == ["Meir Cohen", "Meir Garfinkel"]
    assert found.nothing is None


def test_nothing_found_says_what_was_searched():
    assert (
        nothing_found(read("meir garfinkel and yedida garfinkel in 2026", NAMES, TODAY))
        == "No photos of Meir Garfinkel and Yedida Garfinkel together in 2026."
    )
    assert nothing_found(read("boat", NAMES, TODAY)) == 'No photos of "boat".'
    assert nothing_found(read("ann lee on a boat", NAMES, TODAY)) == 'No photos of Ann Lee with "boat".'
    assert nothing_found(read("may 4, 2026", NAMES, TODAY)) == "No photos from May 4, 2026."


def test_while_reading_it_says_how_far_and_searches_what_is_read(tmp_path):
    lib = Lib(tmp_path)
    boat = lib.add(vec=noise(1, "boat", 0.5))
    for _ in range(9):
        lib.add()
    for _ in range(5):
        lib.add(read=False)
    found = lib.search().run("boat", TODAY)
    assert found.reading == (10, 15) and ids(found, "matches") == [boat]


def test_a_missing_model_still_finds_names_and_dates_but_not_descriptions(tmp_path):
    lib = Lib(tmp_path)
    hers = lib.add("2026-05-04 10:00:00", people=["Ann Lee"])

    def missing():
        raise ModelMissing("couldn't download clip_text.onnx (no network)")

    search = Search(lib.index, missing)
    lib.index.person_id("Ann Lee")
    assert search.run("ann lee 2026", TODAY).total == 1 and ids(search.run("ann lee", TODAY), "2026-05") == [hers]
    found = search.run("ann lee on a boat", TODAY)
    assert found.groups == [] and found.nothing is None
    assert found.problem == "Search by description isn't ready yet: couldn't download clip_text.onnx (no network)"


def test_hidden_items_are_never_found(tmp_path):
    lib = Lib(tmp_path)
    gone = lib.add("2026-05-04 10:00:00", people=["Ann Lee"])
    lib.index.db.execute("UPDATE items SET hidden = 1 WHERE id = ?", (gone,))
    assert lib.search().run("ann lee", TODAY).total == 0


def test_new_readings_are_seen_by_the_next_search(tmp_path):
    lib = Lib(tmp_path)
    for _ in range(20):
        lib.add()
    search = lib.search()
    assert ids(search.run("boat", TODAY), "matches") == []
    boat = lib.add(vec=noise(99, "boat", 0.5))
    assert ids(search.run("boat", TODAY), "matches") == [boat]


def test_a_search_of_60000_readings_takes_under_200_ms(tmp_path):
    lib = Lib(tmp_path)
    n = 60_000
    fps = [f"f{i:06d}" for i in range(n)]
    lib.index.upsert(lib.lib, [row(f"{fp}.jpg", "2025-06-01 10:00:00", fp=fp) for fp in fps])
    mat = np.random.default_rng(0).standard_normal((n, 512)).astype(np.float16)
    lib.index.put_vectors([(fp, mat[i].tobytes()) for i, fp in enumerate(fps)])
    search = lib.search()
    search.run("boat", TODAY)  # (the first loads the readings)
    best = min(_timed(search) for _ in range(3))
    assert best < 0.2, best


def _timed(search):
    start = time.perf_counter()
    search.run("boat", TODAY)
    return time.perf_counter() - start


def test_only_filler_finds_nothing_and_says_what_to_type(tmp_path):
    lib = Lib(tmp_path)
    lib.add()
    found = lib.search().run("photos of the", TODAY)
    assert found.groups == [] and found.nothing == "Type a name, a date or what's in the photo."


def test_a_missing_model_is_not_tried_again_at_every_search(tmp_path):
    lib = Lib(tmp_path)
    lib.add()
    tries = []

    def missing():
        tries.append(1)
        raise ModelMissing("no network")

    search = Search(lib.index, missing)
    search.run("boat", TODAY)
    search.run("beach", TODAY)
    assert len(tries) == 1


def test_readings_taken_in_later_do_not_change_what_an_earlier_caller_holds(tmp_path):
    """(Declutter and search ask at once: one's view stays as it was while the other takes in new readings.)"""
    lib = Lib(tmp_path)
    lib.add()
    search = lib.search()
    fps, row, _ = search._current()
    lib.add()
    search._current()
    assert len(row) == len(fps) == 1
