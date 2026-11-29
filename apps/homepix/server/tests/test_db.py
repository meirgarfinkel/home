# SPDX-License-Identifier: AGPL-3.0-or-later
import time

from homepix_server.db import VERSION, Index, ItemRow, open_db


def row(rel, taken, kind="photo", fp=None, error=None, duration=None):
    month = int(taken[:4] + taken[5:7])
    return ItemRow(
        rel_path=rel, kind=kind, size=100, mtime=1.0, fingerprint=fp or rel.replace("/", "_"), taken=taken,
        taken_source="exif", month=month, duration=duration, width=4, height=3, movie_rel_path=None, error=error,
    )  # fmt: skip


def test_the_schema_is_made_once_and_kept(tmp_path):
    db = open_db(tmp_path / "index.db")
    assert db.execute("PRAGMA user_version").fetchone()[0] == VERSION
    assert db.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
    db.close()
    again = open_db(tmp_path / "index.db")
    assert again.execute("PRAGMA user_version").fetchone()[0] == VERSION


def test_months_are_counted_newest_first_without_unreadable_files(tmp_path):
    index = Index(tmp_path / "index.db")
    lib = index.add_library("drive-1", "Pictures", "Pictures")
    index.upsert(lib, [
        row("a.jpg", "2026-03-02 10:00:00"), row("b.jpg", "2026-03-20 10:00:00"),
        row("c.jpg", "2026-01-05 10:00:00"), row("d.jpg", "2025-12-31 23:59:59"),
        row("bad.jpg", "2026-03-01 00:00:00", error="couldn't read"),
    ])  # fmt: skip
    assert index.months() == [(202603, 2), (202601, 1), (202512, 1)]
    assert index.unreadable_count() == 1


def test_a_months_items_are_newest_first_and_compact(tmp_path):
    index = Index(tmp_path / "index.db")
    lib = index.add_library("drive-1", "Pictures", "Pictures")
    index.upsert(lib, [
        row("a.jpg", "2026-03-02 10:00:00"), row("v.mp4", "2026-03-20 10:00:00", kind="video", duration=12.5),
        row("l.heic", "2026-03-10 10:00:00", kind="live"),
    ])  # fmt: skip
    m = index.month_items(202603)
    assert m.kinds == "vlp"
    assert len(m.ids) == 3
    assert m.durations == {m.ids[0]: 12.5}
    assert m.fingerprints == ["v.mp4", "l.heic", "a.jpg"]


def test_changes_update_the_months(tmp_path):
    index = Index(tmp_path / "index.db")
    lib = index.add_library("drive-1", "Pictures", "Pictures")
    index.upsert(lib, [row("a.jpg", "2026-03-02 10:00:00")])
    assert index.months() == [(202603, 1)]
    index.upsert(lib, [row("a.jpg", "2026-04-02 10:00:00")])  # its date was read again
    assert index.months() == [(202604, 1)]
    index.remove(lib, ["a.jpg"])
    assert index.months() == []


def test_a_huge_month_is_quick(tmp_path):
    index = Index(tmp_path / "index.db")
    lib = index.add_library("drive-1", "Pictures", "Pictures")
    index.upsert(lib, [row(f"{i}.jpg", f"2026-03-{1 + i % 28:02d} 10:{i % 60:02d}:00") for i in range(10_000)])
    t = time.perf_counter()
    m = index.month_items(202603)
    assert len(m.ids) == 10_000
    assert time.perf_counter() - t < 0.05


def test_libraries_are_listed(tmp_path):
    index = Index(tmp_path / "index.db")
    a = index.add_library("drive-1", "Pictures", "Pictures")
    b = index.add_library("drive-2", "", "Photos backup")
    assert [(x.id, x.drive_id, x.rel_root, x.label) for x in index.libraries()] == [
        (a, "drive-1", "Pictures", "Pictures"),
        (b, "drive-2", "", "Photos backup"),
    ]


def test_an_index_from_before_the_journal_is_brought_up_to_date_keeping_everything(tmp_path):
    """The owner's real index is version 1: opening it adds the journal and keeps every library and item."""
    import sqlite3

    from homepix_server import db as dbmod

    path = tmp_path / "index.db"
    old = sqlite3.connect(path, isolation_level=None)
    old.executescript(f"BEGIN; {dbmod.SCHEMA.replace(dbmod.JOURNAL, '')} PRAGMA user_version=1; COMMIT;")
    old.execute("INSERT INTO libraries (id, drive_id, rel_root, label) VALUES (1, 'mount:/x', 'P', 'Pictures')")
    old.execute(
        "INSERT INTO items (library_id, rel_path, kind, size, mtime, fingerprint) "
        "VALUES (1, 'a.jpg', 'photo', 1, 0, 'f')"
    )
    old.close()
    index = dbmod.Index(path)
    assert index.db.execute("PRAGMA user_version").fetchone()[0] == dbmod.VERSION == 2
    assert index.db.execute("SELECT rel_path FROM items").fetchall() == [("a.jpg",)]
    assert index.db.execute("SELECT COUNT(*) FROM ops").fetchone()[0] == 0
