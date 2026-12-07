# SPDX-License-Identifier: AGPL-3.0-or-later
"""The index's part of Declutter: kept photos, remembered by fingerprint, kept and forgotten as a change in the
journal (so Undo takes a Keep back), and following a photo to a new fingerprint."""

import pytest
from test_db import row

from homepix_server import changes as ch
from homepix_server import db as dbmod
from homepix_server.db import Index, open_db
from homepix_server.duplicates import keyed


def _tables(db) -> set[str]:
    return {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}


def test_a_new_index_has_declutter_kept(tmp_path):
    db = open_db(tmp_path / "index.db")
    assert db.execute("PRAGMA user_version").fetchone()[0] == dbmod.VERSION == 10
    assert "declutter_kept" in _tables(db)


def test_version_9_upgrades(tmp_path):
    old = open_db(tmp_path / "index.db")
    old.executescript("BEGIN; DROP TABLE declutter_kept; PRAGMA user_version=9; COMMIT;")
    old.close()
    again = open_db(tmp_path / "index.db")
    assert again.execute("PRAGMA user_version").fetchone()[0] == 10
    assert "declutter_kept" in _tables(again)


@pytest.fixture
def journal(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))
    monkeypatch.setenv("HOME_DATA_DIR", str(tmp_path / "data"))
    index = Index(tmp_path / "data" / "index.db")
    changes = ch.Changes(index)
    changes.start()
    yield index, changes
    changes.stop()


def _keep(changes, fps):
    step = {"old": {"fps": fps, "kept": False}, "new": {"fps": fps, "kept": True}}
    ticket = changes.submit(
        "kept", "Kept 1 photo", lambda: [{"action": "kept", "src": None, "dst": None, "before": step}]
    )
    changes.wait(ticket, 10)
    assert changes.done(ticket)


def test_kept_step_keeps_and_undo_forgets(journal):
    index, changes = journal
    _keep(changes, ["fpA"])
    assert index.kept_fingerprints() == {"fpA"}
    changes.wait(changes.undo(), 10)
    assert index.kept_fingerprints() == set()
    changes.wait(changes.redo(), 10)
    assert index.kept_fingerprints() == {"fpA"}


def _with_items(tmp_path, *fps):
    index = Index(tmp_path / "index.db")
    lib = index.add_library("drive-1", "Pictures", "Pictures")
    index.upsert(lib, [row(f"{i}.jpg", "2024-05-01 10:00:00", fp=fp) for i, fp in enumerate(fps)])
    return index


def test_kept_follows_a_new_fingerprint(tmp_path):
    index = _with_items(tmp_path, "fpA")
    with index.tx(items=False) as db:
        db.execute("INSERT INTO declutter_kept (fingerprint) VALUES ('fpA')")
        db.execute("UPDATE items SET fingerprint = 'fpB'")
        keyed.follow(db, "fpA", "fpB")
    assert index.kept_fingerprints() == {"fpB"}


def test_kept_is_copied_while_a_same_bytes_copy_keeps_the_old_fingerprint(tmp_path):
    index = _with_items(tmp_path, "fpA", "fpA")
    with index.tx(items=False) as db:
        db.execute("INSERT INTO declutter_kept (fingerprint) VALUES ('fpA')")
        db.execute("UPDATE items SET fingerprint = 'fpB' WHERE rel_path = '0.jpg'")
        keyed.follow(db, "fpA", "fpB")
    assert index.kept_fingerprints() == {"fpA", "fpB"}
