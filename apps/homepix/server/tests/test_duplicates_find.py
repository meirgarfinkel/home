# SPDX-License-Identifier: AGPL-3.0-or-later
"""Finding duplicates, with the old homepix's rules: exact copies (the same bytes) and near ones (a perceptual hash
within 4 bits and the search model seeing nearly the same picture), never two shots; the keeper chosen for the
owner (most pixels, then the camera's own format, then the bigger file)."""

import time
from dataclasses import replace

import numpy as np
import pytest
from test_db import row

from homepix_server.db import Index, group_key
from homepix_server.duplicates.find import Finder, find

T = "2024-05-01 10:00:00"


def look(seed: int, near: float | None = None, base: int = 0) -> bytes:
    """A search reading; near: how alike it is to seed `base`'s (cosine)."""
    rng = np.random.default_rng(seed)
    if near is None:
        v = rng.standard_normal(512)
    else:
        a = np.random.default_rng(base).standard_normal(512)
        a /= np.linalg.norm(a)
        o = rng.standard_normal(512)
        o -= o.dot(a) * a
        o /= np.linalg.norm(o)
        v = near * a + np.sqrt(1 - near**2) * o
    return (v / np.linalg.norm(v)).astype(np.float16).tobytes()


class Lib:
    def __init__(self, tmp_path):
        self.root = tmp_path / "Pictures"
        self.root.mkdir(parents=True)
        self.index = Index(tmp_path / "index.db")
        self.lib = self.index.add_library(f"mount:{tmp_path}", "Pictures", "Pictures")

    def put(self, rel, *, content=b"x", fp=None, w=4032, h=3024, size=None, taken=T, source="exif", kind="photo",
            phash=None, vec=None, hidden=False, error=None):  # fmt: skip
        (self.root / rel).parent.mkdir(parents=True, exist_ok=True)
        (self.root / rel).write_bytes(content)
        r = replace(row(rel, taken, kind=kind, fp=fp or rel, error=error), width=w, height=h,
                    size=size or len(content), taken_source=source)  # fmt: skip
        self.index.upsert(self.lib, [r])
        if phash is not None:
            self.index.put_phashes([(r.fingerprint, phash)])
        if vec is not None:
            self.index.put_vectors([(r.fingerprint, vec)])
        if hidden:
            self.index.leave_out(self.lib, rel.split("/")[0])
        return self.index.db.execute("SELECT id FROM items WHERE rel_path = ?", (rel,)).fetchone()[0]


@pytest.fixture
def lib(tmp_path):
    return Lib(tmp_path)


def names(groups):
    return [[c.rel_path for c in g.copies] for g in groups]


def test_same_bytes_are_one_exact_group(lib):
    lib.put("a/IMG_1.jpg", content=b"same", fp="f")
    lib.put("b/IMG_1.jpg", content=b"same", fp="f", taken="2024-05-02 10:00:00")
    groups = find(lib.index)
    assert [g.how for g in groups] == ["exact"]
    assert sorted(names(groups)[0]) == ["a/IMG_1.jpg", "b/IMG_1.jpg"]


def test_same_fingerprint_other_bytes_are_not_a_group(lib):
    lib.put("a.jpg", content=b"one", fp="f")
    lib.put("b.jpg", content=b"two", fp="f")
    assert find(lib.index) == []


def near_pair(lib, bits: int, alike: float, *, taken_b="2024-07-01 10:00:00", w_b=2016, h_b=1512):
    lib.put("big.jpg", content=b"b" * 300, phash=0, vec=look(1))
    lib.put("small.jpg", content=b"s" * 100, phash=(1 << bits) - 1, vec=look(2, alike, 1), w=w_b, h=h_b,
            taken=taken_b)  # fmt: skip


def test_near_needs_both_hash_and_look(tmp_path):
    for bits, alike, found in [(3, 0.97, True), (5, 0.99, False), (2, 0.93, False)]:
        lib = Lib(tmp_path / f"{bits}-{alike}")
        near_pair(lib, bits, alike)
        groups = find(lib.index)
        assert bool(groups) is found, (bits, alike)
        if found:
            assert groups[0].how == "near" and names(groups) == [["big.jpg", "small.jpg"]]


def test_two_shots_within_an_hour_are_not_copies(lib):
    near_pair(lib, 1, 0.99, taken_b="2024-05-01 10:30:00")
    assert find(lib.index) == []


def test_same_pixels_and_similar_size_are_not_copies(lib):
    lib.put("a.jpg", content=b"a" * 100, phash=0, vec=look(1))
    lib.put("b.jpg", content=b"b" * 120, phash=1, vec=look(2, 0.99, 1), taken="2024-09-01 10:00:00")
    assert find(lib.index) == []


def test_dng_is_only_an_exact_copy(lib):
    lib.put("a.dng", content=b"a" * 300, phash=0, vec=look(1))
    lib.put("a.jpg", content=b"b" * 100, phash=1, vec=look(2, 0.99, 1), w=2016, h=1512,
            taken="2024-09-01 10:00:00")  # fmt: skip
    assert find(lib.index) == []


def test_keeper_most_pixels_then_heic_over_bigger_jpeg_then_bigger_file(tmp_path):
    a = Lib(tmp_path / "a")
    a.put("IMG_1.heic", content=b"h" * 150, phash=0, vec=look(1))
    a.put("IMG_1.jpg", content=b"j" * 300, phash=1, vec=look(2, 0.99, 1), taken="2024-09-01 10:00:00")
    # (same pixels and sizes 2x apart: not "two shots")
    assert names(find(a.index)) == [["IMG_1.heic", "IMG_1.jpg"]]
    b = Lib(tmp_path / "b")
    b.put("IMG_1.heic", content=b"h" * 150, phash=0, vec=look(1), w=2016, h=1512)
    b.put("IMG_1.jpg", content=b"j" * 100, phash=1, vec=look(2, 0.99, 1), taken="2024-09-01 10:00:00")
    assert names(find(b.index)) == [["IMG_1.jpg", "IMG_1.heic"]]
    c = Lib(tmp_path / "c")
    c.put("x/IMG_1.png", content=b"p" * 100, phash=0, vec=look(1))
    c.put("y/IMG_1.png", content=b"q" * 300, phash=1, vec=look(2, 0.99, 1), taken="2024-09-01 10:00:00")
    assert names(find(c.index)) == [["y/IMG_1.png", "x/IMG_1.png"]]


def test_no_chains(lib):
    """Two shots of a burst (A, B, a minute apart, hashes 4 bits apart) each with a smaller copy (a, b) whose hash
    is close to both shots'. Each copy goes with its own shot: the groups don't chain into one."""
    lib.put("A.jpg", content=b"A" * 400, phash=0b0, vec=look(1))
    lib.put("B.jpg", content=b"B" * 400, phash=0b1111, vec=look(3), taken="2024-05-01 10:01:00")
    lib.put("a.jpg", content=b"a" * 100, phash=0b11, w=2016, h=1512, vec=look(2, 0.99, 1), taken="2024-09-01 10:00:00")
    lib.put("b.jpg", content=b"b" * 100, phash=0b111, w=2016, h=1512, vec=look(4, 0.99, 3), taken="2024-12-01 10:00:00")
    assert sorted(names(find(lib.index))) == [["A.jpg", "a.jpg"], ["B.jpg", "b.jpg"]]


def test_apart_pair_drops_the_group(lib):
    lib.put("a.jpg", content=b"same", fp="f")
    lib.put("b.jpg", content=b"same", fp="f")
    with lib.index.tx(items=False) as db:
        db.execute("INSERT INTO dup_apart (a, b) VALUES ('f', 'f')")
    assert find(lib.index) == []


def test_remembered_keep_applies_and_is_forgotten_when_the_group_changes(lib):
    lib.put("a.jpg", content=b"same", fp="f")
    b = lib.put("b.jpg", content=b"same", fp="f")
    lib.index.set_keep(group_key(["f", "f"]), b)
    assert names(find(lib.index)) == [["b.jpg", "a.jpg"]]
    lib.put("c.jpg", content=b"same", fp="f")  # (a third copy: another group)
    assert names(find(lib.index))[0][0] == "a.jpg"


def test_skipped_group_goes_last(lib):
    lib.put("old1.jpg", content=b"o", fp="o", taken="2020-01-01 10:00:00")
    lib.put("old2.jpg", content=b"o", fp="o", taken="2020-01-01 10:00:00")
    lib.put("new1.jpg", content=b"n", fp="n", taken="2025-01-01 10:00:00")
    lib.put("new2.jpg", content=b"n", fp="n", taken="2025-01-01 10:00:00")
    assert [g.copies[0].rel_path[:3] for g in find(lib.index)] == ["new", "old"]
    lib.index.set_skipped(group_key(["n", "n"]), True)
    groups = find(lib.index)
    assert [(g.copies[0].rel_path[:3], g.skipped) for g in groups] == [("old", False), ("new", True)]


def test_hidden_and_errors_left_out(lib):
    lib.put("a.jpg", content=b"same", fp="f")
    lib.put("x/b.jpg", content=b"same", fp="f", hidden=True)
    lib.put("c.jpg", content=b"same", fp="f", error="broken")
    assert find(lib.index) == []


def test_videos_are_exact_copies_too(lib):
    lib.put("a.mp4", content=b"v", fp="v", kind="video")
    lib.put("b.mp4", content=b"v", fp="v", kind="video")
    assert [g.how for g in find(lib.index)] == ["exact"]


def test_finder_caches_until_the_index_changes(lib):
    lib.put("a.jpg", content=b"same", fp="f")
    lib.put("b.jpg", content=b"same", fp="f")
    finder = Finder(lib.index)
    first = finder.groups()
    assert finder.groups() is first
    lib.put("c.jpg", content=b"other", fp="g")
    assert finder.groups() is not first


def test_speed_60000_photos_under_3_seconds(lib):
    rng = np.random.default_rng(0)
    n = 60_000
    rows = [replace(row(f"p/{i}.jpg", T, fp=f"fp{i}"), size=1000 + i) for i in range(n)]
    lib.index.upsert(lib.lib, rows)
    hashes = rng.integers(-(2**63), 2**63 - 1, n, dtype=np.int64)
    lib.index.put_phashes([(f"fp{i}", int(hashes[i])) for i in range(n)])
    vecs = rng.standard_normal((n, 512)).astype(np.float16)
    lib.index.put_vectors([(f"fp{i}", vecs[i].tobytes()) for i in range(n)])
    start = time.monotonic()
    find(lib.index)
    assert time.monotonic() - start < 3


def test_comparing_by_chunks_finds_exactly_what_comparing_all_finds():
    from homepix_server.duplicates.find import NEAR_BITS, _close_hashes

    rng = np.random.default_rng(3)
    base = rng.integers(0, 2**63, 40, dtype=np.int64).view(np.uint64)
    flips = [np.uint64(sum(1 << int(b) for b in rng.choice(64, k, replace=False))) for k in rng.integers(0, 7, 400)]
    h = np.array([base[i % 40] ^ f for i, f in enumerate(flips)], np.uint64)
    d = np.bitwise_count(h[:, None] ^ h[None, :])
    a, b = np.nonzero(d <= NEAR_BITS)
    want = {(int(x), int(y), int(d[x, y])) for x, y in zip(a, b, strict=True) if x < y}
    got = {tuple(int(v) for v in r) for r in _close_hashes(h)}
    assert got == want and len(want) > 100
