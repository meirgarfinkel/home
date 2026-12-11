# SPDX-License-Identifier: AGPL-3.0-or-later
"""The portable copy (PIX-1.5, the portable copy design): `<library folder>/.homepix/portable.db` carries what's
known about the folder's photos, so on another computer (any path, any drive), or after the app's data is lost,
it comes back without reading every photo again and naming everyone again.

The index stays the working copy. `write` mirrors one library folder's part of it into its portable copy: by
path and fingerprint, never by the index's own ids, people by name. `bring_in` reads a portable copy once, before
the folder's first indexing pass on this computer; what this computer already knows wins. The old homepix's
`.homepix/library.db` is another file (search/oldlibrary.py), never written.
"""

import logging
import sqlite3
import threading
from pathlib import Path

from . import drives
from .db import Index, add_person, apply_left_out

log = logging.getLogger(__name__)

FOLDER = ".homepix"
NAME = "portable.db"
FORMAT = 1
DONE = "portable-in:{}"  # the index's mark: this library folder's portable copy was looked for and brought in

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS items (
    rel_path TEXT PRIMARY KEY, kind TEXT NOT NULL, size INTEGER NOT NULL, mtime REAL NOT NULL,
    fingerprint TEXT NOT NULL, taken TEXT, taken_source TEXT, month INTEGER, duration REAL, width INTEGER,
    height INTEGER, movie_rel_path TEXT, phash INTEGER, sha256 TEXT
);
CREATE TABLE IF NOT EXISTS left_out (rel_dir TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS vectors (fingerprint TEXT PRIMARY KEY, vec BLOB NOT NULL);
-- face: the index's id when written (only to tell rows apart when writing again)
CREATE TABLE IF NOT EXISTS faces (
    face INTEGER PRIMARY KEY, fingerprint TEXT NOT NULL, x REAL, y REAL, w REAL, h REAL, score REAL, emb BLOB,
    person TEXT, locked INTEGER NOT NULL, hidden INTEGER NOT NULL, not_person TEXT
);
CREATE TABLE IF NOT EXISTS faces_read (fingerprint TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS dup_apart (a TEXT NOT NULL, b TEXT NOT NULL, PRIMARY KEY (a, b));
CREATE TABLE IF NOT EXISTS dup_choices (key TEXT PRIMARY KEY, keep_path TEXT, skipped INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS declutter_kept (fingerprint TEXT PRIMARY KEY);
"""

ITEM_COLUMNS = (
    "rel_path, kind, size, mtime, fingerprint, taken, taken_source, month, duration, width, height, "
    "movie_rel_path, phash, sha256"
)
FACE_COLUMNS = "face, fingerprint, x, y, w, h, score, person, locked, hidden, not_person"

IN_COPY = "fingerprint IN (SELECT fingerprint FROM p.items)"

# What the index holds about one library folder (?1: its id), named as the portable copy keeps it.
MIRROR = {
    "items": f"SELECT {ITEM_COLUMNS} FROM main.items WHERE library_id = ?1 AND error IS NULL",
    "left_out": "SELECT rel_dir FROM main.left_out WHERE library_id = ?1",
    "faces": (
        "SELECT f.id AS face, f.fingerprint, f.x, f.y, f.w, f.h, f.score, who.name AS person, f.locked, f.hidden, "
        "notwho.name AS not_person FROM main.faces f LEFT JOIN main.people who ON who.id = f.person_id "
        f"LEFT JOIN main.people notwho ON notwho.id = f.not_person WHERE f.{IN_COPY}"
    ),
    "faces_read": f"SELECT fingerprint FROM main.faces_read WHERE {IN_COPY}",
    "dup_apart": (
        "SELECT a, b FROM main.dup_apart "
        "WHERE a IN (SELECT fingerprint FROM p.items) AND b IN (SELECT fingerprint FROM p.items)"
    ),
    # a choice names the copy kept by its path; one with no copy kept (skipped for now) can't be told apart by
    # folder, so every folder carries those (they're small)
    "dup_choices": (
        "SELECT c.key, i.rel_path AS keep_path, c.skipped FROM main.dup_choices c "
        "LEFT JOIN main.items i ON i.id = c.keep WHERE c.keep IS NULL OR i.library_id = ?1"
    ),
    "declutter_kept": f"SELECT fingerprint FROM main.declutter_kept WHERE {IN_COPY}",
}
KEYS = {"items": "rel_path", "left_out": "rel_dir", "faces": "face", "dup_choices": "key"}  # rows that change
SETS = {"faces_read": "fingerprint", "dup_apart": "a, b", "declutter_kept": "fingerprint"}  # rows that don't


def path(root: Path) -> Path:
    return root / FOLDER / NAME


def _index_file(index: Index) -> str:
    return next(r[2] for r in index.db.execute("PRAGMA database_list") if r[1] == "main")


def write(index: Index, library_id: int, root: Path, conn: sqlite3.Connection | None = None) -> bool:
    """Bring one library folder's portable copy up to date with the index: rows gone are deleted, new or changed
    ones written. False when the folder can't be written (read-only, full, a file in the way): skipped quietly."""
    own = conn is None
    if own:
        conn = _reader(index)
    try:
        target = path(root)
        target.parent.mkdir(exist_ok=True)
        conn.execute("ATTACH DATABASE ? AS p", (str(target),))
        try:
            conn.executescript(SCHEMA.replace("CREATE TABLE IF NOT EXISTS ", "CREATE TABLE IF NOT EXISTS p."))
            conn.execute("BEGIN")
            try:
                _mirror(conn, library_id)
                conn.execute("INSERT OR REPLACE INTO p.meta VALUES ('format', ?), ('written', datetime('now'))",
                             (str(FORMAT),))  # fmt: skip
                conn.execute("COMMIT")
            except BaseException:
                conn.execute("ROLLBACK")
                raise
        finally:
            conn.execute("DETACH DATABASE p")
        return True
    except (OSError, sqlite3.Error) as e:
        log.info("couldn't write the portable copy in %s: %s", root, e)
        return False
    finally:
        if own:
            conn.close()


def _run(conn: sqlite3.Connection, sql: str, lib: int) -> None:
    conn.execute(sql, (lib,) if "?1" in sql else ())


def _mirror(conn: sqlite3.Connection, lib: int) -> None:
    for table, key in KEYS.items():  # (items first: the rest follows the photos the folder holds)
        select = MIRROR[table]
        _run(conn, f"DELETE FROM p.{table} WHERE {key} NOT IN (SELECT {key} FROM ({select}))", lib)
        columns = FACE_COLUMNS if table == "faces" else "*"
        changed = f"{select} EXCEPT SELECT {columns} FROM p.{table}"
        if table == "faces":  # (with the face's reading, written only when the row is new or changed)
            sql = f"SELECT c.*, f.emb FROM ({changed}) c JOIN main.faces f ON f.id = c.face"
            _run(conn, f"INSERT OR REPLACE INTO p.faces ({FACE_COLUMNS}, emb) {sql}", lib)
        else:
            _run(conn, f"INSERT OR REPLACE INTO p.{table} {changed}", lib)
    for table, columns in SETS.items():
        select = MIRROR[table]
        _run(conn, f"DELETE FROM p.{table} WHERE ({columns}) NOT IN ({select})", lib)
        _run(conn, f"INSERT OR IGNORE INTO p.{table} {select}", lib)
    # search readings: the big part, written once per fingerprint
    conn.execute("DELETE FROM p.vectors WHERE fingerprint NOT IN (SELECT fingerprint FROM p.items)")
    conn.execute(
        "INSERT OR IGNORE INTO p.vectors SELECT fingerprint, vec FROM main.search_vectors "
        f"WHERE {IN_COPY} AND fingerprint NOT IN (SELECT fingerprint FROM p.vectors)"
    )


def _reader(index: Index) -> sqlite3.Connection:
    """A second connection to the index, for writing portable copies (the index file is in WAL: reading it
    doesn't hold up the app). Autocommit; the portable copy is attached for each write."""
    return sqlite3.connect(_index_file(index), check_same_thread=False, isolation_level=None, timeout=30)


class Keeper:
    """Keeps every plugged-in library folder's portable copy up to date: called after each indexing pass and
    when the app closes; writes only when the index changed since (SQLite's data_version). A folder is written
    only once its own portable copy was looked for (bring_in), so a copy from another computer is never written
    over before it's read."""

    def __init__(self, index: Index) -> None:
        self.index = index
        self.conn: sqlite3.Connection | None = None
        self.seen: int | None = None
        self._lock = threading.Lock()  # (after a pass, on the indexer's thread; when closing, on the app's)

    def keep(self) -> list[int]:
        """Write what changed; the library folders written."""
        with self._lock:
            return self._keep()

    def _keep(self) -> list[int]:
        if self.conn is None:
            self.conn = _reader(self.index)
        version = self.conn.execute("PRAGMA data_version").fetchone()[0]
        if version == self.seen:
            return []
        written = []
        for lib in self.index.libraries():
            if self.index.get_kv(DONE.format(lib.id)) is None:
                continue
            root = drives.locate(lib.drive_id, lib.rel_root)
            if root is not None and write(self.index, lib.id, root, self.conn):
                written.append(lib.id)
        self.seen = version
        return written

    def close(self) -> None:
        with self._lock:
            if self.conn is not None:
                self.conn.close()
                self.conn = None


def bring_in(index: Index, library_id: int, root: Path) -> bool:
    """Before a library folder's first indexing pass here: bring in its portable copy, if it has one (True), and
    mark the folder done either way. What this computer already knows wins: items it has, faces of photos it has
    read, its own choices. A copy that can't be read now is tried again at the next pass."""
    key = DONE.format(library_id)
    if index.get_kv(key) is not None:
        return False
    copy = path(root)
    if not copy.is_file():
        index.set_kv(key, "done")
        return False
    try:
        got = _read_copy(copy)
    except sqlite3.Error as e:
        log.warning("couldn't read the portable copy %s: %s", copy, e)
        return False
    with index.tx() as db:
        _merge(db, library_id, got)
        db.execute("INSERT OR REPLACE INTO kv (key, value) VALUES (?, 'done')", (key,))
    index.vectors_were_changed()
    index.faces_were_changed()
    return True


def _read_copy(copy: Path) -> dict[str, list[tuple]]:
    src = sqlite3.connect(f"file:{copy}?mode=ro", uri=True)
    try:
        return {
            "items": src.execute(f"SELECT {ITEM_COLUMNS} FROM items").fetchall(),
            "left_out": src.execute("SELECT rel_dir FROM left_out").fetchall(),
            "vectors": src.execute("SELECT fingerprint, vec FROM vectors").fetchall(),
            "faces": src.execute(
                "SELECT fingerprint, x, y, w, h, score, emb, person, locked, hidden, not_person FROM faces"
            ).fetchall(),
            "faces_read": src.execute("SELECT fingerprint FROM faces_read").fetchall(),
            "dup_apart": src.execute("SELECT a, b FROM dup_apart").fetchall(),
            "dup_choices": src.execute("SELECT key, keep_path, skipped FROM dup_choices").fetchall(),
            "declutter_kept": src.execute("SELECT fingerprint FROM declutter_kept").fetchall(),
        }
    finally:
        src.close()


def _merge(db: sqlite3.Connection, lib: int, got: dict[str, list[tuple]]) -> None:
    marks = ", ".join("?" * 14)
    db.executemany(
        f"INSERT OR IGNORE INTO items (library_id, {ITEM_COLUMNS}) VALUES (?, {marks})",
        [(lib, *r) for r in got["items"]],
    )
    db.executemany("INSERT OR IGNORE INTO left_out (library_id, rel_dir) VALUES (?, ?)",
                   [(lib, r[0]) for r in got["left_out"]])  # fmt: skip
    apply_left_out(db, lib)
    db.executemany("INSERT OR IGNORE INTO search_vectors (fingerprint, vec) VALUES (?, ?)", got["vectors"])

    read_here = {r[0] for r in db.execute("SELECT fingerprint FROM faces_read UNION SELECT fingerprint FROM faces")}
    people: dict[str, int] = {}

    def who(name: str | None) -> int | None:
        if not name:
            return None
        if name not in people:
            people[name] = add_person(db, name)
        return people[name]

    db.executemany(
        "INSERT INTO faces (fingerprint, x, y, w, h, score, emb, person_id, locked, hidden, not_person) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        [(*f[:7], who(f[7]), f[8], f[9], who(f[10])) for f in got["faces"] if f[0] not in read_here],
    )
    db.executemany("INSERT OR IGNORE INTO faces_read (fingerprint) VALUES (?)", got["faces_read"])
    db.executemany("INSERT OR IGNORE INTO dup_apart (a, b) VALUES (?, ?)", got["dup_apart"])
    ids = dict(db.execute("SELECT rel_path, id FROM items WHERE library_id = ?", (lib,)).fetchall())
    db.executemany(
        "INSERT OR IGNORE INTO dup_choices (key, keep, skipped) VALUES (?, ?, ?)",
        [(k, ids.get(p), s) for k, p, s in got["dup_choices"] if p is None or p in ids],
    )
    db.executemany("INSERT OR IGNORE INTO declutter_kept (fingerprint) VALUES (?)", got["declutter_kept"])
