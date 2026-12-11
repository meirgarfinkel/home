# SPDX-License-Identifier: AGPL-3.0-or-later
"""homepix's index: one SQLite file, designed around the timeline (phase 3 design).

A library is stored by its drive's identity and its folder inside that drive, so a drive back under another
mount point or letter is still the same library. Items are kept by month; the months and their counts live in
memory (the timeline's first request), refreshed whenever the index changes.
"""

import datetime as dt
import hashlib
import sqlite3
import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field, fields
from pathlib import Path

import numpy as np

VERSION = 10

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

JOURNAL = """
-- the journal of changes to files (fileops.py): written before any file is touched
CREATE TABLE ops (
    id INTEGER PRIMARY KEY,
    kind TEXT NOT NULL,             -- trash, move, copy, rename, undo, redo ...
    summary TEXT NOT NULL,          -- what the owner sees: "Deleted IMG_1.jpg"
    started TEXT NOT NULL,
    finished TEXT,
    state TEXT NOT NULL,            -- running, done, interrupted, undone
    undoes INTEGER                  -- an undo's (or redo's) operation
);
CREATE TABLE op_steps (
    id INTEGER PRIMARY KEY,
    op_id INTEGER NOT NULL REFERENCES ops(id),
    seq INTEGER NOT NULL,
    action TEXT NOT NULL,           -- move, copy, trash, restore
    src TEXT,
    dst TEXT,
    done INTEGER NOT NULL DEFAULT 0, -- 0 planned, 1 under way, 2 finished, 3 skipped
    before TEXT,                    -- JSON: a trashed item's row, to put back
    after TEXT                      -- JSON: why it was skipped
);
CREATE INDEX op_steps_op ON op_steps (op_id, seq);
"""
SCHEMA += JOURNAL

FOLDERS = """
-- left-out folders (Settings): their items stay, hidden, so Bring back is instant
ALTER TABLE items ADD COLUMN hidden INTEGER NOT NULL DEFAULT 0;
CREATE TABLE left_out (
    library_id INTEGER NOT NULL REFERENCES libraries(id) ON DELETE CASCADE,
    rel_dir TEXT NOT NULL,          -- a folder inside the library, '/' separators
    PRIMARY KEY (library_id, rel_dir)
);
CREATE TABLE kv (key TEXT PRIMARY KEY, value TEXT NOT NULL);
DROP INDEX items_timeline;
CREATE INDEX items_timeline ON items (month DESC, taken DESC, id DESC) WHERE error IS NULL AND hidden = 0;
"""


IMPORTS = """
-- where each step's files are, by drive: a drive plugged back in at another mount point is still found
ALTER TABLE op_steps ADD COLUMN src_ref TEXT;  -- JSON [drive_id, the folder's path inside the drive]
ALTER TABLE op_steps ADD COLUMN dst_ref TEXT;
-- a file's full content hash, computed the first time an import needs it (is this already in the library?)
ALTER TABLE items ADD COLUMN sha256 TEXT;
CREATE INDEX items_fingerprint ON items (fingerprint);
-- imports (Settings): a folder another app fills, brought into a folder of the library
CREATE TABLE imports (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    from_drive TEXT NOT NULL,       -- Comes from, by drive (drives.py)
    from_rel TEXT NOT NULL,
    from_label TEXT NOT NULL,
    into_lib INTEGER NOT NULL REFERENCES libraries(id) ON DELETE CASCADE,  -- Goes into
    into_rel TEXT NOT NULL,         -- a folder inside that library folder ('' for the folder itself)
    tidy INTEGER NOT NULL DEFAULT 0,        -- Rename and organize into year folders
    empty_after INTEGER NOT NULL DEFAULT 1, -- Empty that folder after importing
    ask_first INTEGER NOT NULL DEFAULT 0,   -- Ask me before importing
    paused INTEGER NOT NULL DEFAULT 0,
    checked TEXT,                   -- when it last checked
    imported TEXT,                  -- when it last imported, and how many
    imported_count INTEGER,
    waiting TEXT                    -- why it can't run now (a folder not connected), shown in Settings
);
-- what each import has dealt with: by its place in Comes from (not read again) and by content (not imported
-- again, even after it's deleted from the library; an undone import's files weren't wanted)
CREATE TABLE import_seen (
    id INTEGER PRIMARY KEY,
    import_id INTEGER REFERENCES imports(id) ON DELETE SET NULL,
    rel_path TEXT,                  -- inside Comes from
    size INTEGER,
    mtime REAL,
    sha256 TEXT NOT NULL,
    op_id INTEGER,                  -- the change that brought it in (or cleared it); NULL: left alone
    item_id INTEGER,                -- the item it became
    seen TEXT NOT NULL,
    UNIQUE (import_id, rel_path)
);
CREATE INDEX import_seen_sha256 ON import_seen (sha256);
"""


PHONES = """
-- a phone's own import: Comes from is a folder HomePix keeps, which the phone sends into
ALTER TABLE imports ADD COLUMN phone INTEGER NOT NULL DEFAULT 0;
-- paired phones: a tailnet identity (login, device) plus a token from pairing (only its SHA-256 is kept)
CREATE TABLE phones (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    login TEXT NOT NULL,
    device TEXT NOT NULL,
    token_sha256 TEXT NOT NULL UNIQUE,
    import_id INTEGER NOT NULL REFERENCES imports(id) ON DELETE CASCADE,  -- removing the import unpairs it
    paired TEXT NOT NULL
);
"""


SEARCH = """
-- search (the search design): what each photo looks like to the search model, people, and faces; all kept
-- by fingerprint, so a moved or renamed photo keeps them
CREATE TABLE search_vectors (fingerprint TEXT PRIMARY KEY, vec BLOB NOT NULL);  -- 512 float16, unit length
CREATE TABLE people (id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE);
CREATE TABLE faces (
    id INTEGER PRIMARY KEY,
    fingerprint TEXT NOT NULL,
    x REAL, y REAL, w REAL, h REAL,  -- the box, as the old homepix kept it
    score REAL,
    emb BLOB,                        -- the face's recognition reading
    person_id INTEGER REFERENCES people(id) ON DELETE SET NULL,
    locked INTEGER NOT NULL DEFAULT 0,
    hidden INTEGER NOT NULL DEFAULT 0,
    not_person INTEGER               -- "not this person"
);
CREATE INDEX faces_fingerprint ON faces (fingerprint);
CREATE INDEX faces_person ON faces (person_id) WHERE person_id IS NOT NULL;
"""

# Finding faces (the people design): each face's size where it was read, and which photos were read for faces.
FACES_READ = """
ALTER TABLE faces ADD COLUMN px REAL;   -- the face's size in the pixels it was read from
CREATE TABLE faces_read (fingerprint TEXT PRIMARY KEY) WITHOUT ROWID;
"""

# Duplicates (the duplicates design): each photo's perceptual hash (kept per item, worked out once per
# fingerprint), pairs of fingerprints the owner said aren't duplicates (a = b: copies with the same bytes), and
# the remembered choices for a group (keyed by group_key): which copy to keep, and skipped for now.
DUPLICATES = """
ALTER TABLE items ADD COLUMN phash INTEGER;
CREATE TABLE dup_apart (a TEXT NOT NULL, b TEXT NOT NULL, PRIMARY KEY (a, b)) WITHOUT ROWID;  -- a <= b
CREATE TABLE dup_choices (key TEXT PRIMARY KEY, keep INTEGER, skipped INTEGER NOT NULL DEFAULT 0);
"""

# Until version 9 a photo's width and height were those of the copy decoded for its thumbnails (640 px at most),
# not the photo's own: those are read again in the background (duplicates' reader; `sized` 0). New rows are right.
SIZES = """
ALTER TABLE items ADD COLUMN sized INTEGER NOT NULL DEFAULT 1;
UPDATE items SET sized = 0 WHERE kind != 'video';
"""

# Declutter (the declutter design): photos the owner kept, by fingerprint, so they aren't listed again.
DECLUTTER = """
CREATE TABLE declutter_kept (fingerprint TEXT PRIMARY KEY) WITHOUT ROWID;
"""


def group_key(fingerprints: list[str]) -> str:
    """A group of duplicates' name, from its copies' fingerprints (in any order; copies with the same bytes
    count each): its remembered choices are forgotten when the group changes."""
    return hashlib.sha1(",".join(sorted(fingerprints)).encode()).hexdigest()[:16]


def next_person_id(db: sqlite3.Connection) -> int:
    """An id for a new person that no one has had, ever: a forgotten person's id is never given again (Undo
    brings them back at it). Taken in the caller's transaction."""
    last = db.execute("SELECT value FROM kv WHERE key = 'people-last-id'").fetchone()
    pid = max(db.execute("SELECT COALESCE(MAX(id), 0) FROM people").fetchone()[0], int(last[0]) if last else 0) + 1
    db.execute(
        "INSERT INTO kv (key, value) VALUES ('people-last-id', ?) "
        "ON CONFLICT (key) DO UPDATE SET value = excluded.value",
        (str(pid),),
    )
    return pid


def add_person(db: sqlite3.Connection, name: str) -> int:
    """Someone's id by name, added (with an id no one has had) if they're new. In the caller's transaction."""
    r = db.execute("SELECT id FROM people WHERE name = ?", (name,)).fetchone()
    if r:
        return r[0]
    pid = next_person_id(db)
    db.execute("INSERT INTO people (id, name) VALUES (?, ?)", (pid, name))
    return pid


def apply_left_out(db: sqlite3.Connection, library_id: int, rel_path: str | None = None) -> None:
    """Recompute `hidden` for one item (or the whole library): hidden when it's inside a left-out folder. Whole
    folder names only: leaving out 2015 doesn't hide 2015-trip."""
    under = (
        "EXISTS (SELECT 1 FROM left_out l WHERE l.library_id = items.library_id AND "
        "substr(items.rel_path, 1, length(l.rel_dir) + 1) = l.rel_dir || '/')"
    )
    if rel_path is None:
        db.execute(f"UPDATE items SET hidden = {under} WHERE library_id = ?", (library_id,))
    else:
        db.execute(f"UPDATE items SET hidden = {under} WHERE library_id = ? AND rel_path = ?", (library_id, rel_path))


def open_db(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("PRAGMA synchronous=NORMAL")
    version = db.execute("PRAGMA user_version").fetchone()[0]
    # what each older version lacks: 1 the journal of changes to files, 2 left-out folders, 3 imports, 4 phones,
    # 5 search, 6 faces read, 7 duplicates, 8 photos' own sizes, 9 Declutter's kept photos
    upgrades = [JOURNAL, FOLDERS, IMPORTS, PHONES, SEARCH, FACES_READ, DUPLICATES, SIZES, DECLUTTER]
    if version == 0:
        db.executescript(f"BEGIN; {SCHEMA} {' '.join(upgrades[1:])} PRAGMA user_version={VERSION}; COMMIT;")
    elif 1 <= version < VERSION:
        db.executescript(f"BEGIN; {' '.join(upgrades[version - 1 :])} PRAGMA user_version={VERSION}; COMMIT;")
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
class FaceRow:
    fingerprint: str
    x: float
    y: float
    w: float
    h: float
    score: float | None
    emb: bytes | None
    person_id: int | None
    locked: int
    hidden: int
    not_person: int | None
    px: float | None = None  # the face's size in the pixels it was read from


@dataclass(frozen=True)
class Candidate:
    """An item a search may find."""

    id: int
    fingerprint: str
    taken: str | None
    taken_source: str | None
    month: int | None


@dataclass(frozen=True)
class ItemRef:
    """One item as the viewer needs it."""

    id: int
    library_id: int
    rel_path: str
    kind: str
    size: int
    fingerprint: str
    taken: str | None
    taken_source: str | None
    duration: float | None
    width: int | None
    height: int | None
    movie_rel_path: str | None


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
    shapes: list[int] = field(default_factory=list)  # width, height, width, height… (proportions only)


KIND_LETTER = {"photo": "p", "video": "v", "live": "l"}


@dataclass(frozen=True)
class ImportRow:
    id: int | None
    name: str
    from_drive: str
    from_rel: str
    from_label: str
    into_lib: int
    into_rel: str
    tidy: bool = False
    empty_after: bool = True
    ask_first: bool = False
    paused: bool = False
    checked: str | None = None
    imported: str | None = None
    imported_count: int | None = None
    waiting: str | None = None
    phone: bool = False  # a phone's own import (set when it's made; an edit never changes it)


IMPORT_COLUMNS = [f.name for f in fields(ImportRow)]
SETTINGS = IMPORT_COLUMNS[1:11]  # what Settings saves
STATUS = IMPORT_COLUMNS[11:15]
BOOLS = {"tidy", "empty_after", "ask_first", "paused", "phone"}


@dataclass(frozen=True)
class Phone:
    id: int
    name: str
    login: str
    device: str
    import_id: int


def _import_row(r) -> ImportRow:
    return ImportRow(*(bool(v) if c in BOOLS else v for c, v in zip(IMPORT_COLUMNS, r, strict=True)))


COLUMNS = (
    "rel_path, kind, size, mtime, fingerprint, taken, taken_source, month, duration, width, height, "
    "movie_rel_path, error"
)


MOTION_MAX = 4.0  # seconds: a clip this short, at the same moment as a photo, is that photo's motion
MOTION_WINDOW = dt.timedelta(seconds=2)
READ_ERROR = "io:"  # errors that start so (the drive, not the file) are tried again on every pass


@dataclass(frozen=True)
class Known:
    size: int
    mtime: float
    fingerprint: str
    error: str | None


class Index:
    """The index, safe to use from the indexer thread and the server's request threads."""

    def __init__(self, path: Path):
        self.db = open_db(path)
        self.lock = threading.RLock()
        self._months: list[tuple[int, int]] | None = None
        self._vectors_changed = 0
        self._progress: tuple[int, int] | None = None  # reading_progress, kept up to date as photos are read
        self._nothing_unread = False  # every photo is read: the reader needn't look again until items change
        self._faces_changed = 0  # bumped whenever faces are added or change (recognizing looks again)
        self._faces_all_read: tuple | None = None  # the libraries found fully read for faces (until items change)
        self._dups_changed = 0  # bumped by anything that can change the groups of duplicates
        # (thumbnails, previews): set by the app, so a file whose details are written keeps its pictures
        self.media_dirs: tuple[Path, Path] | None = None

    @contextmanager
    def tx(self, *, items: bool = True) -> Iterator[sqlite3.Connection]:
        """One transaction: committed, or rolled back on any error, so the connection is never left open.
        items=False: it changes no item (search's readings, people, faces), so the months' counts stay."""
        with self.lock:
            self.db.execute("BEGIN")
            try:
                yield self.db
            except BaseException:
                self.db.execute("ROLLBACK")
                raise
            self.db.execute("COMMIT")
            if items:
                self._months = None
                self._progress = None
                self._nothing_unread = False
                self._faces_all_read = None
                self._dups_changed += 1

    def add_library(self, drive_id: str, rel_root: str, label: str) -> int:
        with self.tx() as db:
            cur = db.execute(
                "INSERT INTO libraries (drive_id, rel_root, label) VALUES (?, ?, ?)", (drive_id, rel_root, label)
            )
        return cur.lastrowid

    def remove_library(self, library_id: int) -> None:
        """Forget a library folder and its items (their rows go with it). No file is touched."""
        with self.tx() as db:
            db.execute("DELETE FROM libraries WHERE id = ?", (library_id,))
            # its id may be given to the next folder added: that one hasn't had the old app's folders yet
            db.execute("DELETE FROM kv WHERE key = ?", (f"oldapp-left-out:{library_id}",))
            db.execute("DELETE FROM kv WHERE key = ?", (f"oldapp-search:{library_id}",))
            db.execute("DELETE FROM kv WHERE key = ?", (f"portable-in:{library_id}",))

    def libraries(self) -> list[Library]:
        with self.lock:
            rows = self.db.execute("SELECT id, drive_id, rel_root, label FROM libraries ORDER BY id").fetchall()
        return [Library(*r) for r in rows]

    def known(self, library_id: int) -> dict[str, Known]:
        """What's indexed in a library, by path."""
        with self.lock:
            rows = self.db.execute(
                "SELECT rel_path, size, mtime, fingerprint, error FROM items WHERE library_id = ?", (library_id,)
            ).fetchall()
        return {r[0]: Known(*r[1:]) for r in rows}

    def upsert(self, library_id: int, rows: list[ItemRow]) -> None:
        if not rows:
            return
        values = [(library_id, *(getattr(r, c.strip()) for c in COLUMNS.split(","))) for r in rows]
        marks = ", ".join("?" * (len(values[0])))
        updates = ", ".join(f"{c.strip()} = excluded.{c.strip()}" for c in COLUMNS.split(",")[1:])
        with self.tx() as db:
            # a perceptual hash already worked out for the same content (a copy, a moved file read again)
            known: dict[str, int] = {}
            fps = list({r.fingerprint for r in rows if r.fingerprint})
            for i in range(0, len(fps), 500):
                part = fps[i : i + 500]
                known.update(
                    db.execute(
                        f"SELECT fingerprint, phash FROM items WHERE phash IS NOT NULL "
                        f"AND fingerprint IN ({', '.join('?' * len(part))})",
                        part,
                    )
                )
            db.executemany(
                f"INSERT INTO items (library_id, {COLUMNS}) VALUES ({marks}) "
                f"ON CONFLICT (library_id, rel_path) DO UPDATE SET {updates}, "
                # (read again: its content may differ, so the full hash is worked out again when needed)
                "sha256 = CASE WHEN items.size = excluded.size AND items.mtime = excluded.mtime "
                "AND items.fingerprint = excluded.fingerprint THEN items.sha256 END, "
                "phash = CASE WHEN items.fingerprint = excluded.fingerprint THEN items.phash END",
                values,
            )
            for r in rows:
                apply_left_out(db, library_id, r.rel_path)
                if r.fingerprint in known:
                    db.execute(
                        "UPDATE items SET phash = ? WHERE library_id = ? AND rel_path = ? AND phash IS NULL",
                        (known[r.fingerprint], library_id, r.rel_path),
                    )

    def remove(self, library_id: int, rel_paths: list[str]) -> None:
        if not rel_paths:
            return
        with self.tx() as db:
            db.executemany(
                "DELETE FROM items WHERE library_id = ? AND rel_path = ?", [(library_id, p) for p in rel_paths]
            )

    def months(self) -> list[tuple[int, int]]:
        with self.lock:
            if self._months is None:
                self._months = self.db.execute(
                    "SELECT month, COUNT(*) FROM items WHERE error IS NULL AND hidden = 0 AND month IS NOT NULL "
                    "GROUP BY month ORDER BY month DESC"
                ).fetchall()
            return list(self._months)

    def month_items(self, month: int) -> MonthItems:
        with self.lock:
            rows = self.db.execute(
                "SELECT id, kind, duration, fingerprint, width, height FROM items INDEXED BY items_timeline "
                "WHERE month = ? AND error IS NULL AND hidden = 0 ORDER BY month DESC, taken DESC, id DESC",
                (month,),
            ).fetchall()
        out = MonthItems()
        out.ids = [r[0] for r in rows]
        out.kinds = "".join(KIND_LETTER[r[1]] for r in rows)
        out.durations = {r[0]: r[2] for r in rows if r[1] == "video" and r[2] is not None}
        out.fingerprints = [r[3] for r in rows]
        out.shapes = [n for r in rows for n in (r[4] or 1, r[5] or 1)]
        return out

    def movies(self, library_id: int) -> set[str]:
        """The movies of a library's Live Photos (they aren't items of their own)."""
        with self.lock:
            rows = self.db.execute(
                "SELECT movie_rel_path FROM items WHERE library_id = ? AND movie_rel_path IS NOT NULL", (library_id,)
            ).fetchall()
        return {r[0] for r in rows}

    def link_motion(self, library_id: int) -> int:
        """Pair short clips with photos taken at the same moment, as the old homepix did: a clip of at most 4 s
        dated by its own clock, within 2 s of a photo's own (EXIF) time, is that photo's motion. The photo
        becomes a Live Photo; the clip's own item goes. Done over the whole library on every pass, so an
        interrupted index or an edited photo still pairs up. Returns how many were paired."""
        with self.lock:
            clips = self.db.execute(
                "SELECT rel_path, taken FROM items WHERE library_id = ? AND kind = 'video' AND error IS NULL "
                "AND hidden = 0 AND taken_source = 'video' AND duration IS NOT NULL AND duration <= ?",
                (library_id, MOTION_MAX),
            ).fetchall()
        pairs = []
        for clip, taken in clips:
            t = dt.datetime.fromisoformat(taken)
            low, high = (t - MOTION_WINDOW).isoformat(" "), (t + MOTION_WINDOW).isoformat(" ")
            months = {int(x.strftime("%Y%m")) for x in (t - MOTION_WINDOW, t + MOTION_WINDOW)}
            in_months = ",".join("?" * len(months))
            with self.lock:
                photo = self.db.execute(
                    "SELECT rel_path FROM items WHERE library_id = ? AND kind = 'photo' AND error IS NULL "
                    f"AND hidden = 0 AND taken_source = 'exif' AND movie_rel_path IS NULL AND month IN ({in_months}) "
                    "AND taken BETWEEN ? AND ? ORDER BY abs(julianday(taken) - julianday(?)) LIMIT 1",
                    (library_id, *months, low, high, taken),
                ).fetchone()
            if photo and all(photo[0] != p for p, _ in pairs):
                pairs.append((photo[0], clip))
        if pairs:
            with self.tx() as db:
                for photo, clip in pairs:
                    db.execute(
                        "UPDATE items SET kind = 'live', movie_rel_path = ? WHERE library_id = ? AND rel_path = ?",
                        (clip, library_id, photo),
                    )
                    db.execute("DELETE FROM items WHERE library_id = ? AND rel_path = ?", (library_id, clip))
        return len(pairs)

    def clear_movies(self, library_id: int, movies: list[str]) -> None:
        """A Live Photo whose movie is gone is a plain photo again."""
        if not movies:
            return
        with self.tx() as db:
            db.executemany(
                "UPDATE items SET kind = 'photo', movie_rel_path = NULL WHERE library_id = ? AND movie_rel_path = ?",
                [(library_id, m) for m in movies],
            )

    def item_at(self, library_id: int, rel_path: str) -> ItemRef | None:
        with self.lock:
            row = self.db.execute(
                "SELECT id FROM items WHERE library_id = ? AND rel_path = ?", (library_id, rel_path)
            ).fetchone()
        return self.item(row[0]) if row else None

    def item(self, item_id: int) -> ItemRef | None:
        with self.lock:
            r = self.db.execute(
                "SELECT id, library_id, rel_path, kind, size, fingerprint, taken, taken_source, duration, width, "
                "height, movie_rel_path FROM items WHERE id = ? AND error IS NULL AND hidden = 0",
                (item_id,),
            ).fetchone()
        return ItemRef(*r) if r else None

    def library(self, library_id: int) -> Library | None:
        with self.lock:
            r = self.db.execute(
                "SELECT id, drive_id, rel_root, label FROM libraries WHERE id = ?", (library_id,)
            ).fetchone()
        return Library(*r) if r else None

    def count(self, library_id: int) -> int:
        with self.lock:
            return self.db.execute(
                "SELECT COUNT(*) FROM items WHERE library_id = ? AND error IS NULL AND hidden = 0", (library_id,)
            ).fetchone()[0]

    def unreadable_count(self) -> int:
        with self.lock:
            return self.db.execute("SELECT COUNT(*) FROM items WHERE error IS NOT NULL AND hidden = 0").fetchone()[0]

    # --- left-out folders (Settings) ---------------------------------------------------------------------

    def left_out(self, library_id: int) -> list[str]:
        with self.lock:
            rows = self.db.execute(
                "SELECT rel_dir FROM left_out WHERE library_id = ? ORDER BY rel_dir", (library_id,)
            ).fetchall()
        return [r[0] for r in rows]

    def leave_out(self, library_id: int, rel_dir: str) -> str:
        """Leave a folder inside a library out: its items are hidden at once (not forgotten). "already" when it,
        or a folder it's in, is left out; left-out folders inside it are replaced by it."""
        rel_dir = rel_dir.strip("/")
        if not rel_dir:
            raise ValueError("A folder inside the library, not the library itself.")
        current = self.left_out(library_id)
        if any(rel_dir == d or rel_dir.startswith(d + "/") for d in current):
            return "already"
        with self.tx() as db:
            db.executemany(
                "DELETE FROM left_out WHERE library_id = ? AND rel_dir = ?",
                [(library_id, d) for d in current if d.startswith(rel_dir + "/")],
            )
            db.execute("INSERT INTO left_out (library_id, rel_dir) VALUES (?, ?)", (library_id, rel_dir))
            apply_left_out(db, library_id)
        return "left-out"

    def bring_back(self, library_id: int, rel_dir: str) -> bool:
        """Show a left-out folder's items again (no reading: they were kept). False when it wasn't left out."""
        with self.tx() as db:
            gone = db.execute(
                "DELETE FROM left_out WHERE library_id = ? AND rel_dir = ?", (library_id, rel_dir)
            ).rowcount
            if gone:
                apply_left_out(db, library_id)
        return bool(gone)

    def hidden_count(self, library_id: int, rel_dir: str) -> int:
        with self.lock:
            return self.db.execute(
                "SELECT COUNT(*) FROM items WHERE library_id = ? AND hidden = 1 AND error IS NULL "
                "AND substr(rel_path, 1, length(?) + 1) = ? || '/'",
                (library_id, rel_dir, rel_dir),
            ).fetchone()[0]

    def get_kv(self, key: str) -> str | None:
        with self.lock:
            r = self.db.execute("SELECT value FROM kv WHERE key = ?", (key,)).fetchone()
        return r[0] if r else None

    def set_kv(self, key: str, value: str) -> None:
        with self.tx() as db:
            db.execute("INSERT INTO kv (key, value) VALUES (?, ?) ON CONFLICT (key) DO UPDATE SET value = ?",
                       (key, value, value))  # fmt: skip

    # --- imports (Settings) --------------------------------------------------------------------------------

    def imports(self) -> list[ImportRow]:
        with self.lock:
            rows = self.db.execute(f"SELECT {', '.join(IMPORT_COLUMNS)} FROM imports ORDER BY id").fetchall()
        return [_import_row(r) for r in rows]

    def import_(self, import_id: int) -> ImportRow | None:
        with self.lock:
            r = self.db.execute(
                f"SELECT {', '.join(IMPORT_COLUMNS)} FROM imports WHERE id = ?", (import_id,)
            ).fetchone()
        return _import_row(r) if r else None

    def save_import(self, row: ImportRow) -> int:
        """A new import (id None) or its settings changed; returns its id. Its status is kept."""
        values = [int(v) if isinstance(v, bool) else v for v in (getattr(row, c) for c in SETTINGS)]
        with self.tx() as db:
            if row.id is None:
                cols = [*SETTINGS, "phone"]
                return db.execute(
                    f"INSERT INTO imports ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})",
                    (*values, int(row.phone)),
                ).lastrowid
            db.execute(f"UPDATE imports SET {', '.join(f'{c} = ?' for c in SETTINGS)} WHERE id = ?", (*values, row.id))
            return row.id

    def remove_import(self, import_id: int) -> None:
        with self.tx() as db:
            db.execute("DELETE FROM imports WHERE id = ?", (import_id,))

    def set_import_status(self, import_id: int, **status) -> None:
        bad = set(status) - set(STATUS)
        if bad:
            raise ValueError(f"not a status: {bad}")
        with self.tx() as db:
            db.execute(
                f"UPDATE imports SET {', '.join(f'{c} = ?' for c in status)} WHERE id = ?",
                (*status.values(), import_id),
            )

    # --- paired phones -------------------------------------------------------------------------------------

    def add_phone(self, name: str, login: str, device: str, token_sha256: str, import_id: int) -> int:
        with self.tx() as db:
            return db.execute(
                "INSERT INTO phones (name, login, device, token_sha256, import_id, paired) "
                "VALUES (?, ?, ?, ?, ?, datetime('now', 'localtime'))",
                (name, login, device, token_sha256, import_id),
            ).lastrowid

    def _phone(self, where: str, value) -> "Phone | None":
        with self.lock:
            r = self.db.execute(f"SELECT id, name, login, device, import_id FROM phones WHERE {where} = ?", (value,))
            r = r.fetchone()
        return Phone(*r) if r else None

    def phone_by_token(self, token_sha256: str) -> "Phone | None":
        return self._phone("token_sha256", token_sha256)

    def phone_of_import(self, import_id: int) -> "Phone | None":
        return self._phone("import_id", import_id)

    def newest_phone(self) -> "Phone | None":
        with self.lock:
            r = self.db.execute("SELECT id, name, login, device, import_id FROM phones ORDER BY id DESC LIMIT 1")
            r = r.fetchone()
        return Phone(*r) if r else None

    def item_sha256(self, item_id: int, compute: Callable[[], str]) -> str:
        """The item's full content hash: worked out (compute) the first time it's needed, then kept."""
        with self.lock:
            r = self.db.execute("SELECT sha256 FROM items WHERE id = ?", (item_id,)).fetchone()
        if r and r[0]:
            return r[0]
        sha = compute()
        with self.tx(items=False) as db:  # (nothing the timeline or the groups of duplicates show changes)
            db.execute("UPDATE items SET sha256 = ? WHERE id = ?", (sha, item_id))
        return sha

    # --- search --------------------------------------------------------------------------------------------

    def put_vectors(self, pairs: list[tuple[str, bytes]]) -> None:
        """Keep what photos look like to the search model (fingerprint, 512 float16 bytes); replaces. Each row
        written gets a new rowid, so search takes in only what's new (vectors_since)."""
        if not pairs:
            return
        fps = list(dict.fromkeys(fp for fp, _ in pairs))
        with self.tx(items=False) as db:
            new = 0  # photos read for the first time (counted in chunks: SQLite takes so many values at once)
            for i in range(0, len(fps), 500):
                chunk = fps[i : i + 500]
                marks = ", ".join("?" * len(chunk))
                new += db.execute(
                    "SELECT count(*) FROM items WHERE error IS NULL AND hidden = 0 "
                    f"AND fingerprint IN ({marks}) "
                    f"AND fingerprint NOT IN (SELECT fingerprint FROM search_vectors WHERE fingerprint IN ({marks}))",
                    chunk + chunk,
                ).fetchone()[0]
            db.executemany("INSERT OR REPLACE INTO search_vectors (fingerprint, vec) VALUES (?, ?)", pairs)
            if self._progress is not None:
                self._progress = (self._progress[0] + new, self._progress[1])
            self._vectors_changed += 1
            self._dups_changed += 1

    def vectors_changed(self) -> int:
        return self._vectors_changed

    def vectors_were_changed(self) -> None:
        """Readings were written straight into the table (in a transaction of the caller's)."""
        self._vectors_changed += 1
        self._progress = None

    def vectors(self) -> tuple[list[str], np.ndarray]:
        """Every reading kept: the fingerprints, and an (n, 512) float16 matrix in the same order."""
        fps, mat, _ = self.vectors_since(0)
        return fps, mat

    def vectors_since(self, rowid: int) -> tuple[list[str], np.ndarray, int]:
        """The readings written after `rowid` (0: all), and the last rowid, to ask from next time."""
        with self.lock:
            rows = self.db.execute(
                "SELECT rowid, fingerprint, vec FROM search_vectors WHERE rowid > ? ORDER BY rowid", (rowid,)
            ).fetchall()
        if not rows:
            return [], np.zeros((0, 512), np.float16), rowid
        mat = np.frombuffer(b"".join(r[2] for r in rows), np.float16).reshape(len(rows), 512)
        return [r[1] for r in rows], mat, rows[-1][0]

    def unread_fingerprints(self, limit: int) -> list[str]:
        """Photos not yet read for search (readable, not left out), newest first. (Walks the timeline's own
        index and stops at `limit`; once nothing is left it isn't asked again until items change.)"""
        with self.lock:
            if self._nothing_unread:
                return []
            rows = self.db.execute(
                "SELECT fingerprint FROM items INDEXED BY items_timeline WHERE error IS NULL AND hidden = 0 "
                "AND NOT EXISTS (SELECT 1 FROM search_vectors v WHERE v.fingerprint = items.fingerprint) "
                "ORDER BY month DESC, taken DESC, id DESC LIMIT ?",
                (limit,),
            ).fetchall()
            self._nothing_unread = not rows
        return list(dict.fromkeys(r[0] for r in rows))  # (a photo in two places is read once)

    def reading_progress(self) -> tuple[int, int]:
        """(photos read for search, all photos), counting readable ones not left out. Counted once, then kept
        up to date as photos are read (asked at every search)."""
        with self.lock:
            if self._progress is not None:
                return self._progress
            total = self.db.execute("SELECT count(*) FROM items WHERE error IS NULL AND hidden = 0").fetchone()[0]
            done = self.db.execute(
                "SELECT count(*) FROM items WHERE error IS NULL AND hidden = 0 "
                "AND fingerprint IN (SELECT fingerprint FROM search_vectors)"
            ).fetchone()[0]
            self._progress = (done, total)
        return done, total

    def person_id(self, name: str) -> int:
        with self.tx(items=False) as db:
            return add_person(db, name)

    def new_person_id(self) -> int:
        """An id no one has had (see next_person_id)."""
        with self.tx(items=False) as db:
            return next_person_id(db)

    def people(self) -> list[tuple[int, str]]:
        with self.lock:
            return [tuple(r) for r in self.db.execute("SELECT id, name FROM people ORDER BY name")]

    def add_faces(self, rows: list[FaceRow]) -> None:
        if not rows:
            return
        names = [f.name for f in fields(FaceRow)]
        with self.tx(items=False) as db:
            db.executemany(
                f"INSERT INTO faces ({', '.join(names)}) VALUES ({', '.join('?' * len(names))})",
                [tuple(getattr(r, n) for n in names) for r in rows],
            )
            self._faces_changed += 1

    def unread_for_faces(self, limit: int, libraries: list[int] | None = None) -> list[tuple[int, str]]:
        """Photos (and Live Photos) not yet read for faces, readable and not left out, newest first, once per
        fingerprint: (an item id to reach the file by, the fingerprint). Only in `libraries` if given (those
        plugged in). Once they're all read, not asked again until items change."""
        key = None if libraries is None else tuple(sorted(libraries))
        only = "" if libraries is None else f"AND library_id IN ({', '.join(str(int(i)) for i in libraries)}) "
        with self.lock:
            if self._faces_all_read is not None and self._faces_all_read == (key,):
                return []
            rows = self.db.execute(
                "SELECT id, fingerprint FROM items INDEXED BY items_timeline WHERE error IS NULL AND hidden = 0 "
                f"AND kind IN ('photo', 'live') {only}"
                "AND NOT EXISTS (SELECT 1 FROM faces_read r WHERE r.fingerprint = items.fingerprint) "
                "ORDER BY month DESC, taken DESC, id DESC LIMIT ?",
                (limit,),
            ).fetchall()
            if not rows:
                self._faces_all_read = (key,)
        out: dict[str, int] = {}
        for item_id, fp in rows:
            out.setdefault(fp, item_id)
        return [(item_id, fp) for fp, item_id in out.items()]

    def put_faces(self, fingerprint: str, faces: list[FaceRow]) -> None:
        """A photo's faces, found: added, and the photo marked read (even with none), in one transaction."""
        names = [f.name for f in fields(FaceRow)]
        with self.tx(items=False) as db:
            db.executemany(
                f"INSERT INTO faces ({', '.join(names)}) VALUES ({', '.join('?' * len(names))})",
                [tuple(getattr(r, n) for n in names) for r in faces],
            )
            db.execute("INSERT OR IGNORE INTO faces_read (fingerprint) VALUES (?)", (fingerprint,))
            if faces:
                self._faces_changed += 1

    def faces_changed(self) -> int:
        return self._faces_changed

    def faces_were_changed(self) -> None:
        """Faces were written straight into the table (in a transaction of the caller's)."""
        self._faces_changed += 1

    # --- duplicates ----------------------------------------------------------------------------------------

    def put_phashes(self, pairs: list[tuple[str, int]]) -> None:
        """Keep photos' perceptual hashes (fingerprint, hash): every item with the fingerprint gets it."""
        if not pairs:
            return
        with self.tx(items=False) as db:
            db.executemany("UPDATE items SET phash = ? WHERE fingerprint = ?", [(h, fp) for fp, h in pairs])
            self._dups_changed += 1

    _UNHASHED = "kind IN ('photo', 'live') AND error IS NULL AND hidden = 0 AND phash IS NULL"

    def unhashed_photos(self, limit: int) -> list[str]:
        """Fingerprints of photos with no perceptual hash yet (readable, not left out)."""
        with self.lock:
            rows = self.db.execute(
                f"SELECT DISTINCT fingerprint FROM items WHERE {self._UNHASHED} LIMIT ?", (limit,)
            ).fetchall()
        return [r[0] for r in rows]

    def unsized(self, limit: int) -> list[int]:
        """Photos whose width and height are still those of their thumbnails' decode (indexed before version 9)."""
        with self.lock:
            rows = self.db.execute(
                "SELECT id FROM items WHERE sized = 0 AND error IS NULL LIMIT ?", (limit,)
            ).fetchall()
        return [r[0] for r in rows]

    def put_sizes(self, sizes: list[tuple[int, int | None, int | None]]) -> None:
        """(item id, width, height): a photo's own size (None: unknown, left as it was), marked as read."""
        if not sizes:
            return
        with self.tx(items=False) as db:
            db.executemany(
                "UPDATE items SET width = coalesce(?, width), height = coalesce(?, height), sized = 1 WHERE id = ?",
                [(w, h, i) for i, w, h in sizes],
            )
            self._dups_changed += 1

    def unhashed_count(self) -> int:
        with self.lock:
            return self.db.execute(f"SELECT count(*) FROM items WHERE {self._UNHASHED}").fetchone()[0]

    def kept_fingerprints(self) -> set[str]:
        """Photos kept on Declutter (not listed again)."""
        with self.lock:
            return {r[0] for r in self.db.execute("SELECT fingerprint FROM declutter_kept")}

    def items_with_fingerprints(self, fps: list[str]) -> list[tuple[int, str]]:
        """(id, fingerprint) of readable items not left out with these fingerprints (copies with the same bytes:
        each)."""
        out = []
        with self.lock:
            for start in range(0, len(fps), 900):
                part = fps[start : start + 900]
                out += self.db.execute(
                    "SELECT id, fingerprint FROM items WHERE error IS NULL AND hidden = 0 "
                    f"AND fingerprint IN ({', '.join('?' * len(part))})",
                    part,
                ).fetchall()
        return out

    def named_fingerprints(self) -> set[str]:
        """Photos with someone named in them (a face not hidden): never on Declutter."""
        with self.lock:
            return {
                r[0]
                for r in self.db.execute(
                    "SELECT DISTINCT fingerprint FROM faces WHERE person_id IS NOT NULL AND hidden = 0"
                )
            }

    def apart_pairs(self) -> set[tuple[str, str]]:
        with self.lock:
            return {(a, b) for a, b in self.db.execute("SELECT a, b FROM dup_apart")}

    def choices(self) -> dict[str, tuple[int | None, bool]]:
        """{group key: (the copy to keep, or None for the one chosen for the owner; skipped for now)}."""
        with self.lock:
            return {k: (keep, bool(skipped)) for k, keep, skipped in self.db.execute("SELECT * FROM dup_choices")}

    def set_keep(self, key: str, item_id: int | None) -> None:
        with self.tx(items=False) as db:
            db.execute(
                "INSERT INTO dup_choices (key, keep) VALUES (?, ?) "
                "ON CONFLICT (key) DO UPDATE SET keep = excluded.keep",
                (key, item_id),
            )
            self._dups_changed += 1

    def set_skipped(self, key: str, skipped: bool) -> None:
        with self.tx(items=False) as db:
            db.execute(
                "INSERT INTO dup_choices (key, skipped) VALUES (?, ?) "
                "ON CONFLICT (key) DO UPDATE SET skipped = excluded.skipped",
                (key, int(skipped)),
            )
            self._dups_changed += 1

    def dups_changed(self) -> int:
        return self._dups_changed

    def dups_were_changed(self) -> None:
        """Something the groups depend on was written straight into the index (in a transaction of the
        caller's): they're worked out again."""
        self._dups_changed += 1

    def search_candidates(self, person_ids: list[int], where: str, args: list) -> list[Candidate]:
        """Readable items not left out, with every one of these people in them (a face not hidden), that
        meet `where` (a condition on items)."""
        # (each person's photos as a set: an EXISTS per item walked all of that person's faces for every photo,
        # minutes in a real library)
        people = "".join(
            " AND items.fingerprint IN (SELECT fingerprint FROM faces WHERE person_id = ? AND hidden = 0)"
            for _ in person_ids
        )
        with self.lock:
            rows = self.db.execute(
                "SELECT id, fingerprint, taken, taken_source, month FROM items "
                f"WHERE error IS NULL AND hidden = 0 AND ({where}){people} ORDER BY taken DESC, id DESC",
                [*args, *person_ids],
            ).fetchall()
        return [Candidate(*r) for r in rows]

    def items_in_order(self, ids: list[int]) -> MonthItems:
        """These items in the timeline's shape, in the order given."""
        by_id = {}
        with self.lock:
            for start in range(0, len(ids), 900):
                part = ids[start : start + 900]
                for r in self.db.execute(
                    "SELECT id, kind, duration, fingerprint, width, height FROM items "
                    f"WHERE id IN ({', '.join('?' * len(part))})",
                    part,
                ):
                    by_id[r[0]] = r
        rows = [by_id[i] for i in ids if i in by_id]
        out = MonthItems()
        out.ids = [r[0] for r in rows]
        out.kinds = "".join(KIND_LETTER[r[1]] for r in rows)
        out.durations = {r[0]: r[2] for r in rows if r[1] == "video" and r[2] is not None}
        out.fingerprints = [r[3] for r in rows]
        out.shapes = [n for r in rows for n in (r[4] or 1, r[5] or 1)]
        return out
