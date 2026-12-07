# SPDX-License-Identifier: AGPL-3.0-or-later
"""The index's part of duplicates: perceptual hashes, "not duplicates" pairs, remembered choices."""

from test_db import row

from homepix_server import db as dbmod
from homepix_server.db import Index, group_key, open_db


def test_upgrade_from_7_adds_phash_and_tables(tmp_path):
    old = open_db(tmp_path / "index.db")
    old.executescript(
        "BEGIN; DROP TABLE dup_apart; DROP TABLE dup_choices; DROP TABLE declutter_kept; "
        "ALTER TABLE items DROP COLUMN phash; "
        "ALTER TABLE items DROP COLUMN sized; "
        "PRAGMA user_version=7; COMMIT;"
    )
    old.close()
    again = open_db(tmp_path / "index.db")
    assert again.execute("PRAGMA user_version").fetchone()[0] == dbmod.VERSION == 10
    assert "phash" in [r[1] for r in again.execute("PRAGMA table_info(items)")]
    names = {r[0] for r in again.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert {"dup_apart", "dup_choices"} <= names


def test_upgrade_from_8_marks_photos_to_be_sized_again(tmp_path):
    old = open_db(tmp_path / "index.db")
    old.executescript(
        "BEGIN; ALTER TABLE items DROP COLUMN sized; DROP TABLE declutter_kept; "
        "INSERT INTO libraries (id, drive_id, rel_root, label) VALUES (1, 'd', 'P', 'P'); "
        "INSERT INTO items (library_id, rel_path, kind, fingerprint, size, mtime, width, height) VALUES "
        "(1, 'a.jpg', 'photo', 'fa', 1, 1, 640, 480), (1, 'b.mp4', 'video', 'fb', 1, 1, 640, 360); "
        "PRAGMA user_version=8; COMMIT;"
    )
    old.close()
    again = open_db(tmp_path / "index.db")
    assert again.execute("PRAGMA user_version").fetchone()[0] == 10
    assert dict(again.execute("SELECT rel_path, sized FROM items")) == {"a.jpg": 0, "b.mp4": 1}


def _index(tmp_path):
    index = Index(tmp_path / "index.db")
    lib = index.add_library("drive-1", "Pictures", "Pictures")
    return index, lib


def test_put_phashes_sets_every_item_with_the_fingerprint(tmp_path):
    index, lib = _index(tmp_path)
    index.upsert(lib, [row("a.jpg", "2026-03-02 10:00:00", fp="same"), row("b.jpg", "2026-03-02 10:00:00", fp="same")])
    index.put_phashes([("same", -5)])
    assert [r[0] for r in index.db.execute("SELECT phash FROM items")] == [-5, -5]


def test_unhashed_photos_skips_videos_errors_hidden_and_hashed(tmp_path):
    index, lib = _index(tmp_path)
    index.upsert(lib, [
        row("a.jpg", "2026-03-02 10:00:00"), row("b.mp4", "2026-03-02 10:00:00", kind="video"),
        row("c.jpg", "2026-03-02 10:00:00", error="broken"), row("d.jpg", "2026-03-02 10:00:00"),
        row("e.heic", "2026-03-02 10:00:00", kind="live"), row("x/f.jpg", "2026-03-02 10:00:00"),
    ])  # fmt: skip
    index.leave_out(lib, "x")
    index.put_phashes([("d.jpg", 1)])
    assert sorted(index.unhashed_photos(10)) == ["a.jpg", "e.heic"]
    assert index.unhashed_count() == 2


def test_apart_pairs_round_trip(tmp_path):
    index, _ = _index(tmp_path)
    with index.tx(items=False) as db:
        db.execute("INSERT INTO dup_apart (a, b) VALUES ('a', 'b'), ('c', 'c')")
    assert index.apart_pairs() == {("a", "b"), ("c", "c")}


def test_choices_keep_and_skip_round_trip(tmp_path):
    index, _ = _index(tmp_path)
    before = index.dups_changed()
    index.set_keep("k1", 7)
    index.set_skipped("k1", True)
    index.set_skipped("k2", True)
    index.set_keep("k3", 4)
    index.set_keep("k3", None)
    assert index.choices() == {"k1": (7, True), "k2": (None, True), "k3": (None, False)}
    assert index.dups_changed() > before


def test_group_key_is_order_free_and_counts_repeats():
    assert group_key(["b", "a"]) == group_key(["a", "b"])
    assert group_key(["a", "a"]) != group_key(["a"])
    assert len(group_key(["a"])) == 16


def test_changes_to_items_and_readings_bump_the_duplicates_version(tmp_path):
    index, lib = _index(tmp_path)
    v = index.dups_changed()
    index.upsert(lib, [row("a.jpg", "2026-03-02 10:00:00")])
    assert index.dups_changed() > v
    v = index.dups_changed()
    index.put_vectors([("a.jpg", b"\0" * 1024)])
    assert index.dups_changed() > v
    v = index.dups_changed()
    index.put_phashes([("a.jpg", 3)])
    assert index.dups_changed() > v


def test_a_file_read_again_with_new_content_loses_its_hash_and_a_new_copy_takes_its_twins(tmp_path):
    index, lib = _index(tmp_path)
    index.upsert(lib, [row("a.jpg", "2026-03-02 10:00:00", fp="one")])
    index.put_phashes([("one", 9)])
    index.upsert(lib, [row("b.jpg", "2026-03-02 10:00:00", fp="one"), row("a.jpg", "2026-03-02 10:00:00", fp="two")])
    hashes = dict(index.db.execute("SELECT rel_path, phash FROM items"))
    assert hashes == {"a.jpg": None, "b.jpg": 9}
