# SPDX-License-Identifier: AGPL-3.0-or-later
"""The index's tables for search: readings, people and faces, all kept by fingerprint."""

import sqlite3

import numpy as np
from test_db import row

from homepix_server.db import FaceRow, Index, open_db


def vec(seed: int) -> bytes:
    v = np.random.default_rng(seed).standard_normal(512).astype(np.float32)
    return (v / np.linalg.norm(v)).astype(np.float16).tobytes()


def face(fp: str, person: int | None, hidden: int = 0) -> FaceRow:
    return FaceRow(fp, 0.1, 0.1, 0.2, 0.2, 0.9, None, person, 0, hidden, None)


def library(tmp_path, *rows):
    index = Index(tmp_path / "index.db")
    lib = index.add_library("drive-1", "Pictures", "Pictures")
    index.upsert(lib, list(rows))
    return index, lib


def test_a_fresh_index_and_a_version_5_one_both_have_the_search_tables(tmp_path):
    db = open_db(tmp_path / "a.db")
    tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert {"search_vectors", "people", "faces"} <= tables
    assert db.execute("PRAGMA user_version").fetchone()[0] == 10
    db.executescript(
        "DROP TABLE dup_apart; DROP TABLE dup_choices; ALTER TABLE items DROP COLUMN phash; "
        "ALTER TABLE items DROP COLUMN sized; "
        "DROP TABLE faces_read; DROP TABLE faces; DROP TABLE people; DROP TABLE search_vectors; "
        "DROP TABLE declutter_kept; PRAGMA user_version=5;"
    )
    db.close()
    again = open_db(tmp_path / "a.db")
    tables = {r[0] for r in again.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert {"search_vectors", "people", "faces"} <= tables
    assert again.execute("PRAGMA user_version").fetchone()[0] == 10


def test_vectors_are_kept_by_fingerprint_so_a_moved_photo_keeps_them(tmp_path):
    index, lib = library(tmp_path, row("a.jpg", "2026-03-02 10:00:00", fp="f1"))
    before = index.vectors_changed()
    index.put_vectors([("f1", vec(1))])
    assert index.vectors_changed() > before
    index.remove(lib, ["a.jpg"])
    index.upsert(lib, [row("moved/a.jpg", "2026-03-02 10:00:00", fp="f1")])
    assert index.unread_fingerprints(10) == []
    fps, mat = index.vectors()
    assert fps == ["f1"] and mat.shape == (1, 512) and mat.dtype == np.float16


def test_unread_fingerprints_skip_hidden_and_unreadable_items(tmp_path):
    index, lib = library(
        tmp_path,
        row("a.jpg", "2026-03-02 10:00:00", fp="f1"),
        row("b.jpg", "2026-03-03 10:00:00", fp="f2", error="couldn't read"),
        row("c.jpg", "2026-03-04 10:00:00", fp="f3"),
    )
    index.db.execute("UPDATE items SET hidden = 1 WHERE fingerprint = 'f3'")
    assert index.unread_fingerprints(10) == ["f1"]


def test_reading_progress_counts_read_and_all(tmp_path):
    index, _ = library(
        tmp_path,
        row("a.jpg", "2026-03-02 10:00:00", fp="f1"),
        row("b.jpg", "2026-03-03 10:00:00", fp="f2"),
        row("c.jpg", "2026-03-04 10:00:00", fp="f3"),
    )
    index.put_vectors([("f2", vec(2))])
    assert index.reading_progress() == (1, 3)


def test_person_id_is_one_per_name(tmp_path):
    index, _ = library(tmp_path)
    assert index.person_id("Ann") == index.person_id("Ann")
    assert index.people() == [(index.person_id("Ann"), "Ann")]


def test_candidates_need_every_person(tmp_path):
    index, _ = library(
        tmp_path, row("a.jpg", "2026-03-02 10:00:00", fp="A"), row("b.jpg", "2026-03-03 10:00:00", fp="B")
    )
    ann, bo = index.person_id("Ann"), index.person_id("Bo")
    index.add_faces([face("A", ann), face("A", bo), face("B", ann)])
    found = index.search_candidates([ann, bo], "1", [])
    assert [c.fingerprint for c in found] == ["A"]
    assert {c.fingerprint for c in index.search_candidates([ann], "1", [])} == {"A", "B"}
    assert len(index.search_candidates([], "taken >= ?", ["2026-03-03"])) == 1


def test_hidden_faces_dont_count_for_a_person(tmp_path):
    index, _ = library(tmp_path, row("a.jpg", "2026-03-02 10:00:00", fp="A"))
    ann = index.person_id("Ann")
    index.add_faces([face("A", ann, hidden=1)])
    assert index.search_candidates([ann], "1", []) == []


def test_items_in_order_keeps_the_order_given(tmp_path):
    index, _ = library(
        tmp_path,
        row("a.jpg", "2026-03-02 10:00:00", fp="fa"),
        row("b.jpg", "2026-03-03 10:00:00", fp="fb"),
        row("c.jpg", "2026-03-04 10:00:00", fp="fc"),
    )
    ids = {c.fingerprint: c.id for c in index.search_candidates([], "1", [])}
    order = [ids["fc"], ids["fa"], ids["fb"]]
    got = index.items_in_order(order)
    assert got.ids == order and got.fingerprints == ["fc", "fa", "fb"] and got.kinds == "ppp"


def test_the_old_tables_are_untouched_by_the_migration(tmp_path):
    db = open_db(tmp_path / "a.db")
    assert isinstance(db, sqlite3.Connection)
    assert db.execute("SELECT count(*) FROM items").fetchone()[0] == 0


def test_readings_and_faces_leave_the_months_counted(tmp_path):
    index, _ = library(tmp_path, row("a.jpg", "2026-03-02 10:00:00", fp="f1"))
    index.months()
    index.put_vectors([("f1", vec(1))])
    index.add_faces([face("f1", index.person_id("Ann"))])
    assert index._months is not None


def test_a_person_with_many_faces_is_found_quickly_in_a_big_library(tmp_path):
    import time

    index, lib = library(tmp_path)
    index.upsert(lib, [row(f"p{i}.jpg", "2025-06-01 10:00:00", fp=f"f{i:06d}") for i in range(20_000)])
    ann = index.person_id("Ann")
    index.add_faces([face(f"f{i:06d}", ann) for i in range(0, 20_000, 4)])
    start = time.perf_counter()
    found = index.search_candidates([ann], "1", [])
    assert len(found) == 5_000
    assert time.perf_counter() - start < 0.5


def test_progress_and_unread_stay_right_as_photos_come_and_are_read(tmp_path):
    index, lib = library(tmp_path, row("a.jpg", "2026-03-02 10:00:00", fp="f1"))
    assert index.reading_progress() == (0, 1)
    index.put_vectors([("f1", vec(1))])
    assert index.reading_progress() == (1, 1) and index.unread_fingerprints(10) == []
    index.upsert(lib, [row("b.jpg", "2026-03-03 10:00:00", fp="f2")])
    assert index.reading_progress() == (1, 2) and index.unread_fingerprints(10) == ["f2"]
    index.put_vectors([("f2", vec(2)), ("f2", vec(3))])
    assert index.reading_progress() == (2, 2)


def test_new_readings_come_in_without_reloading_the_rest(tmp_path):
    index, _ = library(tmp_path, row("a.jpg", "2026-03-02 10:00:00", fp="f1"))
    index.put_vectors([("f1", vec(1))])
    fps, mat, last = index.vectors_since(0)
    assert fps == ["f1"] and last > 0
    index.put_vectors([("f2", vec(2)), ("f1", vec(3))])
    fps2, mat2, last2 = index.vectors_since(last)
    assert sorted(fps2) == ["f1", "f2"] and last2 > last
