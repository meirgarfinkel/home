# SPDX-License-Identifier: AGPL-3.0-or-later
"""The library's database (one SQLite file in the data folder): its schema, with a comment on every column.

The schema version is SQLite's user_version. A new database gets TABLES and INDEXES; one from a newer
homedocs is refused, never modified. (A fresh start: 0.13's databases aren't brought over.)
"""

import sqlite3
from pathlib import Path

VERSION = 1
DB_NAME = "homedocs.db"

TABLES: dict[str, str] = {
    "files": """
        CREATE TABLE files (
            id INTEGER PRIMARY KEY,
            path TEXT NOT NULL UNIQUE,      -- the full path
            name TEXT NOT NULL,             -- the file name: searched along with each passage
            size INTEGER NOT NULL,          -- bytes, and
            mtime REAL NOT NULL,            -- modified time, when last looked at: unchanged means skip it
            hash TEXT,                      -- sha256 of the contents when last read (NULL: never read)
            status TEXT NOT NULL,           -- 'pending' (to read), 'indexed', 'failed' or 'skipped'
            error TEXT,                     -- why it failed or was skipped
            offline INTEGER NOT NULL DEFAULT 0,  -- 1: its folder can't be reached now (the passages stay)
            indexed_at REAL                 -- when it was last read
        )""",
    "chunks": """
        CREATE TABLE chunks (
            id INTEGER PRIMARY KEY,
            file_id INTEGER NOT NULL REFERENCES files(id),
            seq INTEGER NOT NULL,           -- its place in the file: 0, 1, 2...
            page INTEGER,                   -- the PDF pages it starts and ends on (from 1); NULL for other
            page_end INTEGER,               -- files
            heading TEXT,                   -- the headings it's under, like "Coverage > Deductible", or NULL
            char_start INTEGER NOT NULL,    -- where it starts and ends in the file's text (as parsers.py
            char_end INTEGER NOT NULL,      -- reads it): every quote is a slice of that text
            text TEXT NOT NULL
        )""",
    # What keyword search reads: each passage with its file name and headings
    "chunk_search": """
        CREATE VIEW chunk_search AS
        SELECT c.id, c.file_id, f.name, COALESCE(c.heading, '') AS heading, c.text
        FROM chunks c JOIN files f ON f.id = c.file_id""",
    # The keyword index, its text kept in chunks (not copied). Its rows are added and removed with the
    # passages, in the same transaction, by store.py: never with triggers, since removing a row needs the
    # exact text it was added with.
    "chunks_fts": """
        CREATE VIRTUAL TABLE chunks_fts USING fts5(
            name, heading, text, content='chunk_search', content_rowid='id',
            tokenize='porter unicode61 remove_diacritics 2'
        )""",
    "dense": """
        CREATE TABLE dense (
            chunk_id INTEGER NOT NULL REFERENCES chunks(id),
            model TEXT NOT NULL,            -- the model that made it (ModelSpec.key); several models' rows can
                                            -- sit side by side (the eval switches between them)
            digest BLOB NOT NULL,           -- a fingerprint of the text the model read (store.digest): a copy
                                            -- of a passage reuses the vector
            vec BLOB NOT NULL,              -- float32 numbers, unit length
            PRIMARY KEY (chunk_id, model)
        )""",
    "sparse_terms": """
        CREATE TABLE sparse_terms (
            chunk_id INTEGER NOT NULL REFERENCES chunks(id),
            model TEXT NOT NULL,            -- the word-expansion model that made them
            digest BLOB NOT NULL,           -- as dense.digest
            terms BLOB NOT NULL,            -- n uint32 token ids, then n float16 weights
            PRIMARY KEY (chunk_id, model)
        )""",
}

INDEXES: list[str] = [
    "CREATE INDEX IF NOT EXISTS chunks_file ON chunks(file_id, seq)",
    "CREATE INDEX IF NOT EXISTS files_status ON files(status)",
    "CREATE INDEX IF NOT EXISTS dense_digest ON dense(model, digest)",
    "CREATE INDEX IF NOT EXISTS sparse_digest ON sparse_terms(model, digest)",
]


class DatabaseVersionError(RuntimeError):
    """The database is from a newer homedocs."""


class Library:
    """The database in data_dir, opened (and created if new). .db is the connection: WAL, rows by name,
    usable from any thread (callers keep writes to one thread at a time)."""

    def __init__(self, data_dir: Path):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        path = self.data_dir / DB_NAME
        self.db = sqlite3.connect(path, timeout=30, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys = ON")
        self.db.execute("PRAGMA journal_mode = WAL")
        version = self.db.execute("PRAGMA user_version").fetchone()[0]
        if version > VERSION:
            self.db.close()
            raise DatabaseVersionError(
                f"{path} was made by a newer homedocs (database version {version}; this one knows up to {VERSION})."
            )
        if version < VERSION:
            with self.db:
                for create in TABLES.values():
                    self.db.execute(create)
                for create in INDEXES:
                    self.db.execute(create)
                self.db.execute(f"PRAGMA user_version = {VERSION}")

    def close(self):
        self.db.close()
