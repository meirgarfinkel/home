# SPDX-License-Identifier: AGPL-3.0-or-later
"""The portable copy (PIX-1.5): a library folder carries what's known about its photos to another computer."""

import shutil
import sqlite3

from test_db import row

from homepix_server import portable
from homepix_server.db import Index, add_person


def library(tmp_path, index, where, name, *rows):
    folder = tmp_path / where / name
    folder.mkdir(parents=True, exist_ok=True)
    lib = index.add_library(f"mount:{tmp_path / where}", name, name)
    index.upsert(lib, list(rows))
    return lib, folder


def item_id(index, rel):
    return index.db.execute("SELECT id FROM items WHERE rel_path = ?", (rel,)).fetchone()[0]


def known_well(tmp_path):
    """A library folder on the first computer, with everything HomePix learns about photos."""
    index = Index(tmp_path / "first" / "index.db")
    lib, folder = library(
        tmp_path, index, "first", "Pictures",
        row("2024/a.jpg", "2024-03-02 10:00:00", fp="q1"),
        row("2024/b.jpg", "2024-03-02 10:00:05", fp="q2"),
        row("Private/c.jpg", "2024-04-01 09:00:00", fp="q3"),
    )  # fmt: skip
    index.leave_out(lib, "Private")
    with index.tx() as db:
        db.execute("UPDATE items SET phash = 77, sha256 = 'aa' WHERE rel_path = '2024/a.jpg'")
        db.executemany("INSERT INTO search_vectors VALUES (?, ?)", [("q1", b"\x01" * 8), ("q2", b"\x02" * 8)])
        ann, sam = add_person(db, "Ann Lee"), add_person(db, "Sam Porter")
        db.execute(
            "INSERT INTO faces (fingerprint, x, y, w, h, score, emb, person_id, locked, hidden, not_person) "
            "VALUES ('q1', 0.1, 0.2, 0.3, 0.4, 0.9, X'0102', ?, 1, 0, ?)",
            (ann, sam),
        )
        db.execute("INSERT INTO faces (fingerprint, x, y, w, h, score, emb) VALUES ('q2', .5, .5, .1, .1, .8, X'03')")
        db.executemany("INSERT INTO faces_read VALUES (?)", [("q1",), ("q2",)])
        db.execute("INSERT INTO dup_apart VALUES ('q1', 'q2')")
        db.execute("INSERT INTO dup_choices VALUES ('g1', ?, 0)", (item_id(index, "2024/b.jpg"),))
        db.execute("INSERT INTO dup_choices VALUES ('g2', NULL, 1)")
        db.execute("INSERT INTO declutter_kept VALUES ('q2')")
    return index, lib, folder


def test_a_library_folder_copied_to_another_computer_comes_back_with_all_that_was_known(tmp_path):
    first, lib, folder = known_well(tmp_path)
    assert portable.write(first, lib, folder)
    assert (folder / ".homepix" / "portable.db").is_file()

    shutil.copytree(folder, tmp_path / "second" / "Photos from Dad")  # (another computer, another name)
    second = Index(tmp_path / "second" / "index.db")
    lib2, folder2 = library(tmp_path, second, "second", "Photos from Dad")
    assert portable.bring_in(second, lib2, folder2)

    db = second.db
    items = db.execute("SELECT rel_path, fingerprint, size, mtime, taken, hidden FROM items ORDER BY rel_path")
    assert items.fetchall() == [
        ("2024/a.jpg", "q1", 100, 1.0, "2024-03-02 10:00:00", 0),
        ("2024/b.jpg", "q2", 100, 1.0, "2024-03-02 10:00:05", 0),
        ("Private/c.jpg", "q3", 100, 1.0, "2024-04-01 09:00:00", 1),
    ]  # fmt: skip
    assert db.execute("SELECT phash, sha256 FROM items WHERE rel_path = '2024/a.jpg'").fetchone() == (77, "aa")
    assert second.left_out(lib2) == ["Private"]
    assert dict(db.execute("SELECT fingerprint, vec FROM search_vectors")) == {"q1": b"\x01" * 8, "q2": b"\x02" * 8}
    faces = db.execute(
        "SELECT f.fingerprint, p.name, f.locked, n.name, f.emb FROM faces f LEFT JOIN people p ON p.id = f.person_id "
        "LEFT JOIN people n ON n.id = f.not_person ORDER BY f.fingerprint"
    ).fetchall()
    assert faces == [("q1", "Ann Lee", 1, "Sam Porter", b"\x01\x02"), ("q2", None, 0, None, b"\x03")]
    assert {r[0] for r in db.execute("SELECT fingerprint FROM faces_read")} == {"q1", "q2"}
    assert db.execute("SELECT a, b FROM dup_apart").fetchall() == [("q1", "q2")]
    assert {k: (keep, s) for k, keep, s in db.execute("SELECT key, keep, skipped FROM dup_choices")} == {
        "g1": (item_id(second, "2024/b.jpg"), 0),
        "g2": (None, 1),
    }
    assert db.execute("SELECT fingerprint FROM declutter_kept").fetchall() == [("q2",)]


def test_it_is_brought_in_once_and_a_folder_without_one_is_marked_too(tmp_path):
    first, lib, folder = known_well(tmp_path)
    portable.write(first, lib, folder)
    second = Index(tmp_path / "second" / "index.db")
    lib2, folder2 = library(tmp_path, second, "second", "Copy")
    shutil.copytree(folder / ".homepix", folder2 / ".homepix")
    assert portable.bring_in(second, lib2, folder2)
    assert not portable.bring_in(second, lib2, folder2)
    assert second.db.execute("SELECT count(*) FROM faces").fetchone()[0] == 2

    empty, folder3 = library(tmp_path, second, "second", "Empty")
    assert not portable.bring_in(second, empty, folder3)
    assert second.get_kv(f"portable-in:{empty}") == "done"


def test_what_this_computer_already_knows_wins(tmp_path):
    first, lib, folder = known_well(tmp_path)
    portable.write(first, lib, folder)
    second = Index(tmp_path / "second" / "index.db")
    lib2, folder2 = library(tmp_path, second, "second", "Copy", row("2024/a.jpg", "2025-01-01 00:00:00", fp="q1"))
    shutil.copytree(folder / ".homepix", folder2 / ".homepix")
    with second.tx() as db:
        db.execute("INSERT INTO faces (fingerprint, x, y, w, h, score) VALUES ('q1', 0, 0, 1, 1, 1)")
        db.execute("INSERT INTO faces_read VALUES ('q1')")
    portable.bring_in(second, lib2, folder2)
    assert second.db.execute("SELECT taken FROM items WHERE rel_path = '2024/a.jpg'").fetchone()[0].startswith("2025")
    assert second.db.execute("SELECT count(*) FROM faces WHERE fingerprint = 'q1'").fetchone()[0] == 1


def test_writing_again_follows_the_index(tmp_path):
    first, lib, folder = known_well(tmp_path)
    portable.write(first, lib, folder)
    first.remove(lib, ["2024/b.jpg"])
    with first.tx() as db:
        db.execute("UPDATE people SET name = 'Ann Porter' WHERE name = 'Ann Lee'")
        db.execute("DELETE FROM search_vectors WHERE fingerprint = 'q2'")
    portable.write(first, lib, folder)
    copy = sqlite3.connect(folder / ".homepix" / "portable.db")
    assert [r[0] for r in copy.execute("SELECT rel_path FROM items ORDER BY rel_path")] == [
        "2024/a.jpg",
        "Private/c.jpg",
    ]
    assert [r[0] for r in copy.execute("SELECT fingerprint FROM vectors")] == ["q1"]
    assert copy.execute("SELECT person FROM faces WHERE fingerprint = 'q1'").fetchone()[0] == "Ann Porter"
    assert copy.execute("SELECT count(*) FROM faces WHERE fingerprint = 'q2'").fetchone()[0] == 0


def test_a_folder_that_cant_be_written_is_skipped_quietly(tmp_path):
    first, lib, folder = known_well(tmp_path)
    (folder / ".homepix").write_text("a file where the folder would go")
    assert portable.write(first, lib, folder) is False


def test_the_keeper_writes_only_when_the_index_changed(tmp_path):
    first, lib, folder = known_well(tmp_path)
    keeper = portable.Keeper(first)
    assert keeper.keep() == []  # (not until its own portable copy was looked for)
    portable.bring_in(first, lib, folder)
    with first.tx() as db:
        db.execute("INSERT INTO declutter_kept VALUES ('q3')")
    assert keeper.keep() == [lib]
    assert keeper.keep() == []
    with first.tx() as db:
        db.execute("INSERT INTO declutter_kept VALUES ('q1')")
    assert keeper.keep() == [lib]
    keeper.close()
