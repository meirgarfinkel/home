# SPDX-License-Identifier: AGPL-3.0-or-later
"""The library's database: a fresh schema, and one from a newer homedocs refused."""

import sqlite3

import pytest

from homedocs_server.db import DatabaseVersionError, Library


def test_a_new_library_has_every_table(tmp_path):
    lib = Library(tmp_path / "data")
    names = {r[0] for r in lib.db.execute("SELECT name FROM sqlite_master")}
    assert {"files", "chunks", "chunk_search", "chunks_fts", "dense", "sparse_terms"} <= names
    assert lib.db.execute("PRAGMA user_version").fetchone()[0] == 1
    assert lib.db.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
    lib.close()


def test_a_newer_database_is_refused(tmp_path):
    Library(tmp_path).close()
    with sqlite3.connect(tmp_path / "homedocs.db") as db:
        db.execute("PRAGMA user_version = 2")
    with pytest.raises(DatabaseVersionError):
        Library(tmp_path)
