# SPDX-License-Identifier: AGPL-3.0-or-later
import time
from dataclasses import replace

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
    assert index.db.execute("PRAGMA user_version").fetchone()[0] == dbmod.VERSION == 10
    assert index.db.execute("SELECT rel_path FROM items").fetchall() == [("a.jpg",)]
    assert index.db.execute("SELECT COUNT(*) FROM ops").fetchone()[0] == 0


# --- left-out folders (Settings): hidden at once, back at once, nothing read again ----------------------


def _three(tmp_path):
    index = Index(tmp_path / "index.db")
    lib = index.add_library("drive-1", "Pictures", "Pictures")
    index.upsert(lib, [
        row("2015/a.jpg", "2015-01-02 10:00:00"), row("2015/x/b.jpg", "2015-01-03 10:00:00"),
        row("2016/c.jpg", "2016-01-04 10:00:00"),
    ])  # fmt: skip
    ids = {r: index.item_at(lib, r).id for r in ("2015/a.jpg", "2015/x/b.jpg", "2016/c.jpg")}
    return index, lib, ids


def test_leaving_out_a_folder_hides_its_items_at_once_and_bring_back_shows_them(tmp_path):
    index, lib, ids = _three(tmp_path)
    assert index.leave_out(lib, "2015") == "left-out"
    assert index.months() == [(201601, 1)]
    assert index.count(lib) == 1
    assert index.item(ids["2015/a.jpg"]) is None
    assert index.hidden_count(lib, "2015") == 2
    assert index.bring_back(lib, "2015") is True
    assert index.months() == [(201601, 1), (201501, 2)]
    assert index.item(ids["2015/a.jpg"]).rel_path == "2015/a.jpg"
    assert index.bring_back(lib, "2015") is False


def test_a_left_out_folder_is_matched_by_whole_folder_names(tmp_path):
    index = Index(tmp_path / "index.db")
    lib = index.add_library("drive-1", "Pictures", "Pictures")
    index.upsert(lib, [row("2015/a.jpg", "2015-01-02 10:00:00"), row("2015-trip/b.jpg", "2015-02-02 10:00:00")])
    index.leave_out(lib, "2015")
    assert index.months() == [(201502, 1)]


def test_leaving_out_inside_or_around_a_left_out_folder(tmp_path):
    index, lib, _ = _three(tmp_path)
    index.leave_out(lib, "2015")
    assert index.leave_out(lib, "2015/x") == "already"
    assert index.leave_out(lib, "2015") == "already"
    import pytest

    with pytest.raises(ValueError):
        index.leave_out(lib, "")
    index.bring_back(lib, "2015")
    index.leave_out(lib, "2015/x")
    assert index.leave_out(lib, "2015") == "left-out"
    assert index.left_out(lib) == ["2015"]


def test_rows_written_into_a_left_out_folder_are_hidden(tmp_path):
    index, lib, _ = _three(tmp_path)
    index.leave_out(lib, "2015")
    index.upsert(lib, [row("2015/new.jpg", "2015-01-09 10:00:00")])
    assert index.months() == [(201601, 1)]
    assert index.hidden_count(lib, "2015") == 3


def test_version_2_index_is_migrated(tmp_path):
    import sqlite3

    from homepix_server import db as dbmod

    path = tmp_path / "index.db"
    old = sqlite3.connect(path, isolation_level=None)
    old.executescript(f"BEGIN; {dbmod.SCHEMA} PRAGMA user_version=2; COMMIT;")
    old.execute("INSERT INTO libraries (id, drive_id, rel_root, label) VALUES (1, 'mount:/x', 'P', 'Pictures')")
    old.execute(
        "INSERT INTO items (library_id, rel_path, kind, size, mtime, fingerprint, month, taken) "
        "VALUES (1, 'a.jpg', 'photo', 1, 0, 'f', 202001, '2020-01-01 00:00:00')"
    )
    old.close()
    index = Index(path)
    assert index.db.execute("PRAGMA user_version").fetchone()[0] == VERSION
    assert index.months() == [(202001, 1)]
    assert index.left_out(1) == []


def test_kv_keeps_a_value(tmp_path):
    index = Index(tmp_path / "index.db")
    index.set_kv("k", "v")
    assert index.get_kv("k") == "v"
    assert index.get_kv("other") is None


def test_motion_never_pairs_across_a_left_out_folder(tmp_path):
    index = Index(tmp_path / "index.db")
    lib = index.add_library("drive-1", "Pictures", "Pictures")
    index.leave_out(lib, "backup")
    clip = replace(row("phone/a.mov", "2020-01-01 10:00:01", kind="video", duration=2.0), taken_source="video")
    index.upsert(lib, [row("backup/a.jpg", "2020-01-01 10:00:00"), clip])
    assert index.link_motion(lib) == 0
    assert index.months() == [(202001, 1)]


def test_unreadable_files_in_a_left_out_folder_are_not_counted(tmp_path):
    index, lib, _ = _three(tmp_path)
    index.upsert(lib, [row("2015/bad.jpg", "2015-01-05 10:00:00", error="read error: x")])
    assert index.unreadable_count() == 1
    index.leave_out(lib, "2015")
    assert index.unreadable_count() == 0


def test_a_removed_folder_forgets_that_the_old_app_was_carried_over(tmp_path):
    index = Index(tmp_path / "index.db")
    lib = index.add_library("drive-1", "Pictures", "Pictures")
    index.set_kv(f"oldapp-left-out:{lib}", "done")
    index.remove_library(lib)
    again = index.add_library("drive-1", "Other", "Other")
    assert index.get_kv(f"oldapp-left-out:{again}") is None


def _an_import(lib, **changes):
    from homepix_server.db import ImportRow

    base = ImportRow(id=None, name="Inbox", from_drive="mount:/x", from_rel="Inbox", from_label="Inbox",
                     into_lib=lib, into_rel="Imported")  # fmt: skip
    return replace(base, **changes)


def test_imports_are_kept_and_removed(tmp_path):
    index = Index(tmp_path / "index.db")
    lib = index.add_library("drive-1", "Pictures", "Pictures")
    new = index.save_import(_an_import(lib))
    got = index.import_(new)
    assert (got.name, got.tidy, got.empty_after, got.ask_first, got.paused) == ("Inbox", False, True, False, False)
    index.save_import(replace(got, name="iCloud", paused=True))
    assert [(r.id, r.name, r.paused) for r in index.imports()] == [(new, "iCloud", True)]
    index.set_import_status(new, checked="2026-12-03 10:00:00", waiting="Not connected.")
    assert (index.import_(new).checked, index.import_(new).waiting) == ("2026-12-03 10:00:00", "Not connected.")
    index.remove_import(new)
    assert index.imports() == [] and index.import_(new) is None


def test_an_items_sha256_is_computed_once(tmp_path):
    index = Index(tmp_path / "index.db")
    lib = index.add_library("drive-1", "Pictures", "Pictures")
    index.upsert(lib, [row("a.jpg", "2020-01-01 10:00:00")])
    item = index.item_at(lib, "a.jpg").id
    calls = []
    compute = lambda: calls.append(1) or "abc"  # noqa: E731
    assert index.item_sha256(item, compute) == "abc"
    assert index.item_sha256(item, compute) == "abc"
    assert len(calls) == 1
    index.upsert(lib, [row("a.jpg", "2020-01-01 10:00:00", fp="changed")])  # read again: its content may differ
    assert index.item_sha256(item, compute) == "abc" and len(calls) == 2


def test_version_3_index_is_migrated(tmp_path):
    import sqlite3

    from homepix_server import db as dbmod

    path = tmp_path / "index.db"
    old = sqlite3.connect(path, isolation_level=None)
    old.executescript(f"BEGIN; {dbmod.SCHEMA} {dbmod.FOLDERS} PRAGMA user_version=3; COMMIT;")
    old.execute("INSERT INTO libraries (id, drive_id, rel_root, label) VALUES (1, 'mount:/x', 'P', 'Pictures')")
    old.execute(
        "INSERT INTO items (library_id, rel_path, kind, size, mtime, fingerprint, month, taken) "
        "VALUES (1, 'a.jpg', 'photo', 1, 0, 'f', 202001, '2020-01-01 00:00:00')"
    )
    old.execute("INSERT INTO ops (id, kind, summary, started, state) VALUES (1, 'trash', 'Deleted', 'now', 'done')")
    old.execute("INSERT INTO op_steps (op_id, seq, action, src, done) VALUES (1, 0, 'trash', '/x/P/b.jpg', 2)")
    old.close()
    index = Index(path)
    assert index.db.execute("PRAGMA user_version").fetchone()[0] == VERSION
    assert index.months() == [(202001, 1)]
    assert index.db.execute("SELECT src, src_ref FROM op_steps").fetchall() == [("/x/P/b.jpg", None)]
    assert index.imports() == []
    assert index.db.execute("SELECT COUNT(*) FROM import_seen").fetchone()[0] == 0


def _a_phones_import(index, **more):
    from homepix_server.db import ImportRow

    lib = index.add_library("mount:/x", "P", "Pictures")
    return index.save_import(ImportRow(None, "Meir's phone", "mount:/d", "phones/1", "1", lib, "Meir's phone", **more))


def test_a_phone_goes_with_its_import(tmp_path):
    index = Index(tmp_path / "index.db")
    imp = _a_phones_import(index, phone=True)
    assert index.import_(imp).phone is True
    phone_id = index.add_phone("Meir's phone", "meir@example.com", "pixel", "h" * 64, imp)
    found = index.phone_by_token("h" * 64)
    assert (found.id, found.name, found.login, found.device, found.import_id) == (
        phone_id, "Meir's phone", "meir@example.com", "pixel", imp,
    )  # fmt: skip
    assert index.phone_of_import(imp) == found
    assert index.phone_by_token("x" * 64) is None
    index.save_import(replace(index.import_(imp), phone=False, name="Renamed"))  # an edit never changes it
    assert index.import_(imp).phone is True
    index.remove_import(imp)
    assert index.phone_by_token("h" * 64) is None


def test_version_4_index_is_migrated(tmp_path):
    import sqlite3

    from homepix_server import db as dbmod

    path = tmp_path / "index.db"
    old = sqlite3.connect(path, isolation_level=None)
    old.executescript(f"BEGIN; {dbmod.SCHEMA} {dbmod.FOLDERS} {dbmod.IMPORTS} PRAGMA user_version=4; COMMIT;")
    old.execute("INSERT INTO libraries (id, drive_id, rel_root, label) VALUES (1, 'mount:/x', 'P', 'Pictures')")
    old.execute(
        "INSERT INTO imports (id, name, from_drive, from_rel, from_label, into_lib, into_rel) "
        "VALUES (1, 'Inbox', 'mount:/y', 'In', 'In', 1, '')"
    )
    old.close()
    index = Index(path)
    assert index.db.execute("PRAGMA user_version").fetchone()[0] == VERSION == 10
    assert [(r.name, r.phone) for r in index.imports()] == [("Inbox", False)]
    assert index.db.execute("SELECT COUNT(*) FROM phones").fetchone()[0] == 0
