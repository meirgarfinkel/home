# SPDX-License-Identifier: AGPL-3.0-or-later
"""Bringing in what the old homepix knew about a library folder: its people, faces and search readings."""

import sqlite3

import numpy as np
from test_db import row

from homepix_server.db import Index
from homepix_server.search.oldlibrary import ImportCount, bring_in, bring_in_duplicates, bring_in_face_marks

OLD_SCHEMA = """
CREATE TABLE photos (id INTEGER PRIMARY KEY, path TEXT, size INTEGER, mtime REAL, qhash TEXT, kind TEXT, taken TEXT,
    taken_source TEXT, moment TEXT, duration REAL, clip BLOB, faces_done INTEGER, error TEXT, error_reader TEXT,
    keywords TEXT, description TEXT, details_done INTEGER, sha256 TEXT, phash TEXT, width INTEGER, height INTEGER);
CREATE TABLE people (id INTEGER PRIMARY KEY, name TEXT);
CREATE TABLE faces (id INTEGER PRIMARY KEY, photo_id INTEGER, x REAL, y REAL, w REAL, h REAL, score REAL, emb BLOB,
    px BLOB, person_id INTEGER, locked INTEGER, hidden INTEGER, not_person INTEGER);
"""


def clip(seed: int) -> bytes:
    v = np.random.default_rng(seed).standard_normal(512).astype(np.float32)
    return (v / np.linalg.norm(v)).astype(np.float16).tobytes()


def old_library_db(path, photos, people, faces):
    """photos: (id, qhash, clip or None); people: (id, name); faces: (photo_id, person_id or None)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path)
    db.executescript(OLD_SCHEMA)
    db.executemany("INSERT INTO photos (id, path, qhash, clip) VALUES (?, ?, ?, ?)",
                   [(i, f"/old/{i}.jpg", q, c) for i, q, c in photos])  # fmt: skip
    db.executemany("INSERT INTO people (id, name) VALUES (?, ?)", people)
    db.executemany(
        "INSERT INTO faces (photo_id, x, y, w, h, score, emb, person_id, locked, hidden, not_person) "
        "VALUES (?, 0.1, 0.2, 0.3, 0.4, 0.9, ?, ?, 0, 0, NULL)",
        [(p, b"\x00" * 16, who) for p, who in faces],
    )
    db.commit()
    db.close()


def library_folder(tmp_path, index, name, *rows):
    (tmp_path / name).mkdir(exist_ok=True)
    lib = index.add_library(f"mount:{tmp_path}", name, name)
    index.upsert(lib, list(rows))
    return lib, tmp_path / name / ".homepix" / "library.db"


def test_readings_people_and_faces_come_in_by_fingerprint(tmp_path):
    index = Index(tmp_path / "index.db")
    lib, old = library_folder(tmp_path, index, "Pictures", row("a.jpg", "2026-03-02 10:00:00", fp="q1"))
    old_library_db(old, [(1, "q1", clip(1))], [(7, "Ann Lee")], [(1, 7), (1, None)])
    assert bring_in(index) == {lib: ImportCount(readings=1, people=1, faces=2, unmatched=0)}
    assert index.vectors()[0] == ["q1"]
    ann = index.person_id("Ann Lee")
    assert [c.fingerprint for c in index.search_candidates([ann], "1", [])] == ["q1"]
    assert index.db.execute("SELECT count(*), count(person_id), count(emb) FROM faces").fetchone() == (2, 1, 2)


def test_photos_not_in_the_new_index_are_skipped_and_counted(tmp_path):
    index = Index(tmp_path / "index.db")
    lib, old = library_folder(tmp_path, index, "Pictures", row("a.jpg", "2026-03-02 10:00:00", fp="q1"))
    old_library_db(old, [(1, "q1", clip(1)), (2, "gone", clip(2))], [(7, "Ann Lee")], [(2, 7)])
    assert bring_in(index) == {lib: ImportCount(readings=1, people=1, faces=0, unmatched=1)}


def test_it_runs_once_per_library_folder(tmp_path):
    index = Index(tmp_path / "index.db")
    _, old = library_folder(tmp_path, index, "Pictures", row("a.jpg", "2026-03-02 10:00:00", fp="q1"))
    old_library_db(old, [(1, "q1", clip(1))], [(7, "Ann Lee")], [(1, 7)])
    bring_in(index)
    assert bring_in(index) == {}
    assert index.db.execute("SELECT count(*) FROM faces").fetchone()[0] == 1


def test_the_same_name_in_two_library_folders_is_one_person(tmp_path):
    index = Index(tmp_path / "index.db")
    _, old1 = library_folder(tmp_path, index, "One", row("a.jpg", "2026-03-02 10:00:00", fp="q1"))
    _, old2 = library_folder(tmp_path, index, "Two", row("b.jpg", "2026-03-03 10:00:00", fp="q2"))
    old_library_db(old1, [(1, "q1", None)], [(7, "Ann Lee")], [(1, 7)])
    old_library_db(old2, [(1, "q2", None)], [(3, "Ann Lee")], [(1, 3)])
    bring_in(index)
    assert [name for _, name in index.people()] == ["Ann Lee"]
    ann = index.person_id("Ann Lee")
    assert {c.fingerprint for c in index.search_candidates([ann], "1", [])} == {"q1", "q2"}


def test_the_old_file_is_not_changed(tmp_path):
    index = Index(tmp_path / "index.db")
    _, old = library_folder(tmp_path, index, "Pictures", row("a.jpg", "2026-03-02 10:00:00", fp="q1"))
    old_library_db(old, [(1, "q1", clip(1))], [(7, "Ann Lee")], [(1, 7)])
    before = (old.read_bytes(), old.stat().st_mtime_ns)
    bring_in(index)
    assert (old.read_bytes(), old.stat().st_mtime_ns) == before
    assert sorted(p.name for p in old.parent.iterdir()) == ["library.db"]


def test_a_library_without_an_old_database_is_marked_done(tmp_path):
    index = Index(tmp_path / "index.db")
    lib, _ = library_folder(tmp_path, index, "Pictures", row("a.jpg", "2026-03-02 10:00:00", fp="q1"))
    assert bring_in(index) == {}
    assert index.get_kv(f"oldapp-search:{lib}") == "done"


def test_an_unplugged_library_is_left_for_next_time(tmp_path):
    index = Index(tmp_path / "index.db")
    lib = index.add_library(f"mount:{tmp_path}/unplugged", "Pictures", "Pictures")
    assert bring_in(index) == {}
    assert index.get_kv(f"oldapp-search:{lib}") is None


def test_not_this_person_is_mapped_to_the_new_person(tmp_path):
    index = Index(tmp_path / "index.db")
    _, old = library_folder(tmp_path, index, "Pictures", row("a.jpg", "2026-03-02 10:00:00", fp="q1"))
    old_library_db(old, [(1, "q1", None)], [(3, "Bo Ray"), (7, "Ann Lee")], [(1, None)])
    db = sqlite3.connect(old)
    db.execute("UPDATE faces SET not_person = 7")
    db.commit()
    db.close()
    bring_in(index)
    assert index.db.execute("SELECT not_person FROM faces").fetchone()[0] == index.person_id("Ann Lee")


def test_the_old_library_is_brought_in_after_the_indexers_pass(tmp_path, monkeypatch):
    from synthetic import make_library
    from test_api_timeline import PORT, TAILNET, StubHelper

    from home_core.helper import HelperStatus
    from home_core.launch import LaunchContext
    from home_core.places import Places
    from homepix_server.app import create_app
    from homepix_server.indexer import Indexer

    monkeypatch.setenv("HOME_DATA_DIR", str(tmp_path / "data"))
    make_library(tmp_path / "Pictures", 5, seed=3)
    index = Index(tmp_path / "index.db")
    indexer = Indexer(index, tmp_path / "thumbs")
    ctx = LaunchContext(
        places=Places("homepix"), helper=StubHelper(HelperStatus("ready", url=f"https://{TAILNET}")),
        secret="s", port=PORT, tailnet_host=lambda: TAILNET,
    )  # fmt: skip
    create_app(ctx, None, index=index, indexer=indexer, thumbs_dir=indexer.thumbs_dir)
    indexer.add_folder(tmp_path / "Pictures")
    fp = None
    indexer.run_pass()
    fp = index.search_candidates([], "1", [])[0].fingerprint
    old_library_db(tmp_path / "Pictures" / ".homepix" / "library.db", [(1, fp, None)], [(7, "Ann Lee")], [(1, 7)])
    indexer.on_pass()
    assert [c.fingerprint for c in index.search_candidates([index.person_id("Ann Lee")], "1", [])] == [fp]


def test_the_old_apps_read_marks_and_face_sizes_come_in_once(tmp_path):
    index = Index(tmp_path / "index.db")
    lib, old = library_folder(
        tmp_path, index, "Pictures",
        row("a.jpg", "2026-03-02 10:00:00", fp="q1"), row("b.jpg", "2026-03-03 10:00:00", fp="q2"),
    )  # fmt: skip
    old_library_db(old, [(1, "q1", None), (2, "q2", None)], [(7, "Ann Lee")], [(1, 7)])
    db = sqlite3.connect(old)
    db.executescript("UPDATE photos SET faces_done = (id = 1); UPDATE faces SET px = 140.5;")
    db.commit()
    db.close()
    bring_in(index)
    assert bring_in_face_marks(index) == {lib: 1}
    assert [fp for _, fp in index.unread_for_faces(10)] == ["q2"]
    assert index.db.execute("SELECT px FROM faces").fetchall() == [(140.5,)]
    assert bring_in_face_marks(index) == {}


def _apart(old, pairs):
    db = sqlite3.connect(old)
    db.executescript("CREATE TABLE apart (a INTEGER, b INTEGER, PRIMARY KEY (a, b));")
    db.executemany("INSERT INTO apart (a, b) VALUES (?, ?)", pairs)
    db.commit()
    db.close()


def test_old_apart_pairs_come_in_as_fingerprint_pairs(tmp_path):
    index = Index(tmp_path / "index.db")
    lib, old = library_folder(
        tmp_path, index, "Pictures",
        row("a.jpg", "2026-03-02 10:00:00", fp="q2"), row("b.jpg", "2026-03-03 10:00:00", fp="q1"),
    )  # fmt: skip
    old_library_db(old, [(1, "q1", None), (2, "q2", None), (3, "q3", None)], [], [])
    _apart(old, [(1, 2), (2, 3)])  # (photo 3 isn't in this index)
    bring_in(index)
    assert bring_in_duplicates(index) == {lib: 1}
    assert index.apart_pairs() == {("q1", "q2")}


def test_old_duplicates_brought_in_once(tmp_path):
    index = Index(tmp_path / "index.db")
    lib, old = library_folder(tmp_path, index, "Pictures", row("a.jpg", "2026-03-02 10:00:00", fp="q1"))
    old_library_db(old, [(1, "q1", None)], [], [])
    bring_in(index)
    assert bring_in_duplicates(index) == {lib: 0}  # (an old database with no apart table)
    assert bring_in_duplicates(index) == {}
