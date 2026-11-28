# SPDX-License-Identifier: AGPL-3.0-or-later
"""homepix's index: one SQLite file, designed around the timeline (phase 3 design).

A library is stored by its drive's identity and its folder inside that drive, so a drive back under another
mount point or letter is still the same library. Items are kept by month; the months and their counts live in
memory (the timeline's first request), refreshed whenever the index changes.
"""

import sqlite3
import threading
from dataclasses import dataclass, field
from pathlib import Path

VERSION = 1

SCHEMA = """
CREATE TABLE libraries (
    id INTEGER PRIMARY KEY,
    drive_id TEXT NOT NULL,
    rel_root TEXT NOT NULL,
    label TEXT NOT NULL,
    added TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE (drive_id, rel_root)
);
CREATE TABLE items (
    id INTEGER PRIMARY KEY,
    library_id INTEGER NOT NULL REFERENCES libraries(id) ON DELETE CASCADE,
    rel_path TEXT NOT NULL,
    kind TEXT NOT NULL,             -- photo, video or live
    size INTEGER NOT NULL,
    mtime REAL NOT NULL,
    fingerprint TEXT NOT NULL,
    taken TEXT,                     -- local wall-clock time, 'YYYY-MM-DD HH:MM:SS' (media/dates.py)
    taken_source TEXT,
    month INTEGER,                  -- 202603
    duration REAL,
    width INTEGER,
    height INTEGER,
    movie_rel_path TEXT,            -- a Live Photo's movie
    error TEXT,                     -- why it couldn't be read; such items stay out of the timeline
    UNIQUE (library_id, rel_path)
);
CREATE INDEX items_timeline ON items (month DESC, taken DESC, id DESC) WHERE error IS NULL;
"""


def open_db(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("PRAGMA synchronous=NORMAL")
    version = db.execute("PRAGMA user_version").fetchone()[0]
    if version == 0:
        db.executescript(f"BEGIN; {SCHEMA} PRAGMA user_version={VERSION}; COMMIT;")
    elif version != VERSION:
        raise RuntimeError(f"homepix's index is version {version}; this homepix reads version {VERSION}.")
    return db


@dataclass(frozen=True)
class Library:
    id: int
    drive_id: str
    rel_root: str
    label: str


@dataclass(frozen=True)
class ItemRow:
    rel_path: str
    kind: str
    size: int
    mtime: float
    fingerprint: str
    taken: str | None
    taken_source: str | None
    month: int | None
    duration: float | None
    width: int | None
    height: int | None
    movie_rel_path: str | None
    error: str | None


@dataclass
class MonthItems:
    ids: list[int] = field(default_factory=list)
    kinds: str = ""
    durations: dict[int, float] = field(default_factory=dict)
    fingerprints: list[str] = field(default_factory=list)


KIND_LETTER = {"photo": "p", "video": "v", "live": "l"}
COLUMNS = (
    "rel_path, kind, size, mtime, fingerprint, taken, taken_source, month, duration, width, height, "
    "movie_rel_path, error"
)


class Index:
    """The index, safe to use from the indexer thread and the server's request threads."""

    def __init__(self, path: Path):
        self.db = open_db(path)
        self.lock = threading.RLock()
        self._months: list[tuple[int, int]] | None = None

    def add_library(self, drive_id: str, rel_root: str, label: str) -> int:
        with self.lock:
            cur = self.db.execute(
                "INSERT INTO libraries (drive_id, rel_root, label) VALUES (?, ?, ?)", (drive_id, rel_root, label)
            )
            return cur.lastrowid

    def libraries(self) -> list[Library]:
        with self.lock:
            rows = self.db.execute("SELECT id, drive_id, rel_root, label FROM libraries ORDER BY id").fetchall()
        return [Library(*r) for r in rows]

    def known(self, library_id: int) -> dict[str, tuple[int, float, str]]:
        """What's indexed in a library: path -> (size, modified time, fingerprint)."""
        with self.lock:
            rows = self.db.execute(
                "SELECT rel_path, size, mtime, fingerprint FROM items WHERE library_id = ?", (library_id,)
            ).fetchall()
        return {r[0]: (r[1], r[2], r[3]) for r in rows}

    def upsert(self, library_id: int, rows: list[ItemRow]) -> None:
        if not rows:
            return
        values = [(library_id, *(getattr(r, c.strip()) for c in COLUMNS.split(","))) for r in rows]
        marks = ", ".join("?" * (len(values[0])))
        updates = ", ".join(f"{c.strip()} = excluded.{c.strip()}" for c in COLUMNS.split(",")[1:])
        with self.lock:
            self.db.execute("BEGIN")
            self.db.executemany(
                f"INSERT INTO items (library_id, {COLUMNS}) VALUES ({marks}) "
                f"ON CONFLICT (library_id, rel_path) DO UPDATE SET {updates}",
                values,
            )
            self.db.execute("COMMIT")
            self._months = None

    def remove(self, library_id: int, rel_paths: list[str]) -> None:
        if not rel_paths:
            return
        with self.lock:
            self.db.execute("BEGIN")
            self.db.executemany(
                "DELETE FROM items WHERE library_id = ? AND rel_path = ?", [(library_id, p) for p in rel_paths]
            )
            self.db.execute("COMMIT")
            self._months = None

    def months(self) -> list[tuple[int, int]]:
        with self.lock:
            if self._months is None:
                self._months = self.db.execute(
                    "SELECT month, COUNT(*) FROM items WHERE error IS NULL AND month IS NOT NULL "
                    "GROUP BY month ORDER BY month DESC"
                ).fetchall()
            return list(self._months)

    def month_items(self, month: int) -> MonthItems:
        with self.lock:
            rows = self.db.execute(
                "SELECT id, kind, duration, fingerprint FROM items INDEXED BY items_timeline "
                "WHERE month = ? AND error IS NULL ORDER BY month DESC, taken DESC, id DESC",
                (month,),
            ).fetchall()
        out = MonthItems()
        out.ids = [r[0] for r in rows]
        out.kinds = "".join(KIND_LETTER[r[1]] for r in rows)
        out.durations = {r[0]: r[2] for r in rows if r[1] == "video" and r[2] is not None}
        out.fingerprints = [r[3] for r in rows]
        return out

    def movies(self, library_id: int) -> set[str]:
        """The movies of a library's Live Photos (they aren't items of their own)."""
        with self.lock:
            rows = self.db.execute(
                "SELECT movie_rel_path FROM items WHERE library_id = ? AND movie_rel_path IS NOT NULL", (library_id,)
            ).fetchall()
        return {r[0] for r in rows}

    def link_motion(self, library_id: int, pairs: list[tuple[str, str]]) -> None:
        """Make each (photo, clip) a Live Photo: the photo keeps the clip as its movie; the clip's own item goes."""
        if not pairs:
            return
        with self.lock:
            self.db.execute("BEGIN")
            for photo, clip in pairs:
                self.db.execute(
                    "UPDATE items SET kind = 'live', movie_rel_path = ? WHERE library_id = ? AND rel_path = ?",
                    (clip, library_id, photo),
                )
                self.db.execute("DELETE FROM items WHERE library_id = ? AND rel_path = ?", (library_id, clip))
            self.db.execute("COMMIT")
            self._months = None

    def clear_movies(self, library_id: int, movies: list[str]) -> None:
        """A Live Photo whose movie is gone is a plain photo again."""
        if not movies:
            return
        with self.lock:
            self.db.executemany(
                "UPDATE items SET kind = 'photo', movie_rel_path = NULL WHERE library_id = ? AND movie_rel_path = ?",
                [(library_id, m) for m in movies],
            )

    def count(self, library_id: int) -> int:
        with self.lock:
            return self.db.execute(
                "SELECT COUNT(*) FROM items WHERE library_id = ? AND error IS NULL", (library_id,)
            ).fetchone()[0]

    def unreadable_count(self) -> int:
        with self.lock:
            return self.db.execute("SELECT COUNT(*) FROM items WHERE error IS NOT NULL").fetchone()[0]
