# SPDX-License-Identifier: AGPL-3.0-or-later
# The old homepix's left-out ("excluded") folders, carried over once per library folder; its file only read.
import os

from synthetic import make_library

from homepix_server import oldapp
from homepix_server.db import Index
from homepix_server.indexer import Indexer


def _setup(tmp_path):
    lib = tmp_path / "Pictures"
    make_library(lib, 12, seed=2)
    index = Index(tmp_path / "data" / "index.db")
    indexer = Indexer(index, tmp_path / "data" / "thumbs")
    indexer.add_folder(lib)
    indexer.run_pass()
    year = sorted(p.name for p in lib.iterdir() if p.is_dir() and not p.name.startswith("."))[0]
    return lib, index, year


def test_old_excluded_folders_are_carried_over_once(tmp_path):
    lib, index, year = _setup(tmp_path)
    old = tmp_path / "settings.json"
    old.write_text('{"folders": [], "excluded": ["%s", "/nowhere/x"]}' % (lib / year))
    os.utime(old, (1_000_000, 1_000_000))
    before = old.read_bytes()
    lib_id = index.libraries()[0].id
    assert oldapp.carry_over_left_out(index, old) == 1
    assert index.left_out(lib_id) == [year]
    assert old.read_bytes() == before and old.stat().st_mtime == 1_000_000
    index.bring_back(lib_id, year)
    assert oldapp.carry_over_left_out(index, old) == 0
    assert index.left_out(lib_id) == []


def test_a_damaged_old_settings_file_is_left_alone(tmp_path):
    lib, index, year = _setup(tmp_path)
    old = tmp_path / "settings.json"
    old.write_bytes(b"\x00{not json")
    assert oldapp.carry_over_left_out(index, old) == 0
    assert old.read_bytes() == b"\x00{not json"
    assert oldapp.carry_over_left_out(index, tmp_path / "missing.json") == 0


def test_a_folder_added_later_gets_the_old_left_out_folders_too(tmp_path):
    lib = tmp_path / "Pictures"
    make_library(lib, 12, seed=2)
    year = sorted(p.name for p in lib.iterdir() if p.is_dir() and not p.name.startswith("."))[0]
    old = tmp_path / "settings.json"
    old.write_text('{"excluded": ["%s"]}' % (lib / year))
    index = Index(tmp_path / "data" / "index.db")
    indexer = Indexer(index, tmp_path / "data" / "thumbs", old_settings=old)
    indexer.add_folder(lib)
    assert index.left_out(index.libraries()[0].id) == [year]


# --- its imports (13b): rules carried over paused; what it already dealt with isn't imported again ----------


def _old_app(tmp_path, rules, seen=(), ops=()):
    import json
    import sqlite3

    settings = tmp_path / "settings.json"
    settings.write_text(json.dumps({"import_rules": rules}))
    db_path = tmp_path / "homepix.db"
    db = sqlite3.connect(db_path)
    db.execute("CREATE TABLE ops (id INTEGER PRIMARY KEY, state TEXT)")
    db.execute("CREATE TABLE import_seen (path TEXT PRIMARY KEY, size INTEGER, mtime REAL, sha256 TEXT, op_id INTEGER)")
    db.executemany("INSERT INTO ops VALUES (?, ?)", ops)
    db.executemany("INSERT INTO import_seen VALUES (?, ?, ?, ?, ?)", seen)
    db.commit()
    db.close()
    return settings, db_path


def _imports_home(tmp_path):
    import datetime as dt
    import random

    from synthetic import write_photo

    lib, inbox = tmp_path / "Pictures", tmp_path / "Inbox"
    (lib / "Imported").mkdir(parents=True)
    write_photo(inbox / "a.jpg", dt.datetime(2024, 5, 1), random.Random(1), size=(64, 48))
    write_photo(inbox / "b.jpg", dt.datetime(2024, 5, 2), random.Random(2), size=(64, 48))
    index = Index(tmp_path / "data" / "index.db")
    Indexer(index, tmp_path / "data" / "thumbs").add_folder(lib)
    rule = {"name": "Phone", "watch": str(inbox), "dest": str(lib / "Imported"), "auto": False, "tidy": False,
            "after": "leave", "enabled": True, "id": "r1"}  # fmt: skip
    return index, lib, inbox, rule


def test_old_import_rules_come_over_paused(tmp_path):
    index, lib, inbox, rule = _imports_home(tmp_path)
    gone = rule | {"name": "Gone", "dest": str(tmp_path / "nowhere")}
    settings, db = _old_app(tmp_path, [rule, gone])
    assert oldapp.carry_over_imports(index, settings, db) == 1
    [row] = index.imports()
    assert (row.name, row.paused, row.ask_first, row.empty_after, row.tidy, row.into_rel) == (
        "Phone", True, True, False, False, "Imported",
    )  # fmt: skip
    from homepix_server import imports

    assert imports.comes_from(row) == inbox


def test_what_the_old_app_imported_is_not_imported_again(tmp_path):
    import time

    from homepix_server import incoming

    index, lib, inbox, rule = _imports_home(tmp_path)
    sha_a, sha_b = incoming.sha256_of(inbox / "a.jpg"), incoming.sha256_of(inbox / "b.jpg")
    seen = [("/old/place/a.jpg", 1, 1.0, sha_a, 3), ("/old/place/b.jpg", 1, 1.0, sha_b, 4)]
    settings, db = _old_app(tmp_path, [rule], seen, ops=[(3, "done"), (4, "undone")])
    oldapp.carry_over_imports(index, settings, db)
    batch = incoming.check(index, index.imports()[0], time.time() + 10_000)
    assert [f.rel for f in batch.already] == ["a.jpg"]
    assert [f.rel for f in batch.unwanted] == ["b.jpg"]  # its import was undone there: not wanted
    assert batch.imports == []


def test_the_old_files_are_only_read_and_carried_over_once(tmp_path):
    index, lib, inbox, rule = _imports_home(tmp_path)
    settings, db = _old_app(tmp_path, [rule], [("/x/a.jpg", 1, 1.0, "s", None)])
    for f in (settings, db):
        os.utime(f, (1_000_000, 1_000_000))
    before = {f: f.read_bytes() for f in (settings, db)}
    assert oldapp.carry_over_imports(index, settings, db) == 1
    assert oldapp.carry_over_imports(index, settings, db) == 0
    assert len(index.imports()) == 1
    assert index.db.execute("SELECT COUNT(*) FROM import_seen").fetchone()[0] == 1
    for f, b in before.items():
        assert f.read_bytes() == b and f.stat().st_mtime == 1_000_000
    assert sorted(p.name for p in tmp_path.iterdir() if p.name.startswith("homepix.db")) == ["homepix.db"]
    missing = Index(tmp_path / "other.db")
    assert oldapp.carry_over_imports(missing, tmp_path / "no.json", tmp_path / "no.db") == 0
