# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the old homepix knew about a library folder, brought in once (the search design): its people, every face
it found (named or not) and what each photo looked like to its search model. The old app kept these in the
library folder itself, `<library>/.homepix/library.db`; that file is only ever read.

Photos are matched by content: the old app's `qhash` is the same fingerprint this index keeps
(media/fingerprint.py), so a photo moved or renamed since still matches. Old photos this index doesn't have are
skipped and counted."""

import logging
import sqlite3
from dataclasses import dataclass

from .. import drives
from ..db import Index, add_person

log = logging.getLogger(__name__)

OLD_DB = (".homepix", "library.db")


@dataclass(frozen=True)
class ImportCount:
    readings: int
    people: int
    faces: int
    unmatched: int  # old photos not in this index


def bring_in(index: Index) -> dict[int, ImportCount]:
    """For each library folder not done yet: bring in its old database, if it has one, and mark it done. Called
    after each indexing pass (so its photos are in the index); a folder whose drive is unplugged is left for
    the next pass."""
    out = {}
    for lib in index.libraries():
        key = f"oldapp-search:{lib.id}"
        if index.get_kv(key) is not None:
            continue
        root = drives.locate(lib.drive_id, lib.rel_root)
        if root is None:
            continue
        old = root.joinpath(*OLD_DB)
        if old.is_file():
            try:
                out[lib.id] = _bring_in_one(index, old, key)
                continue
            except sqlite3.Error as e:  # (tried again at the next start)
                log.warning("couldn't read the old homepix's %s: %s", old, e)
                continue
        index.set_kv(key, "done")
    return out


def _bring_in_one(index: Index, path, key: str) -> ImportCount:
    old = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        photos = old.execute("SELECT id, qhash, clip FROM photos").fetchall()
        people = old.execute("SELECT id, name FROM people WHERE name IS NOT NULL AND name <> ''").fetchall()
        faces = old.execute(
            "SELECT photo_id, x, y, w, h, score, emb, person_id, locked, hidden, not_person FROM faces"
        ).fetchall()
    finally:
        old.close()
    with index.tx(items=False) as db:
        known = {r[0] for r in db.execute("SELECT DISTINCT fingerprint FROM items")}
        fingerprint = {pid: q for pid, q, _ in photos if q in known}
        readings = [(q, c) for pid, q, c in photos if q in known and c is not None]
        db.executemany(
            "INSERT INTO search_vectors (fingerprint, vec) VALUES (?, ?) "
            "ON CONFLICT (fingerprint) DO UPDATE SET vec = excluded.vec",
            readings,
        )
        person = {}
        for old_id, name in people:
            person[old_id] = add_person(db, name)
        rows = [
            (fingerprint[f[0]], *f[1:7], person.get(f[7]), f[8] or 0, f[9] or 0, person.get(f[10]))
            for f in faces
            if f[0] in fingerprint
        ]
        db.executemany(
            "INSERT INTO faces (fingerprint, x, y, w, h, score, emb, person_id, locked, hidden, not_person) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            rows,
        )
        # done, in the same transaction: a crash can't bring the faces in twice
        db.execute("INSERT INTO kv (key, value) VALUES (?, 'done') ON CONFLICT (key) DO UPDATE SET value = 'done'",
                   (key,))  # fmt: skip
    index.vectors_were_changed()
    count = ImportCount(len(readings), len(people), len(rows), len(photos) - len(fingerprint))
    log.info(
        "brought in from the old homepix: %d readings, %d people, %d faces (%d photos not in the library)",
        count.readings, count.people, count.faces, count.unmatched,
    )  # fmt: skip
    return count


def bring_in_face_marks(index: Index) -> dict[int, int]:
    """For each library folder not done yet: which of its photos the old homepix already read for faces (so
    they aren't read again), and each face's size where it was read (the recognizing rules use it). Once per
    folder, after bring_in; an unplugged folder is left for later. Library id -> photos marked read."""
    out: dict[int, int] = {}
    for lib in index.libraries():
        key = f"oldapp-faces:{lib.id}"
        if index.get_kv(key) == "done" or index.get_kv(f"oldapp-search:{lib.id}") != "done":
            continue
        root = drives.locate(lib.drive_id, lib.rel_root)
        if root is None:
            continue
        old = root / ".homepix" / "library.db"
        try:
            if old.is_file():
                out[lib.id] = _face_marks(index, old, key)
                continue
        except sqlite3.Error as e:
            log.warning("couldn't read the old homepix's face marks in %s: %s", old, e)
            continue
        index.set_kv(key, "done")
    return out


def _face_marks(index: Index, path, key: str) -> int:
    old = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        read = [r[0] for r in old.execute("SELECT qhash FROM photos WHERE faces_done = 1 AND qhash IS NOT NULL")]
        sizes = old.execute(
            "SELECT p.qhash, f.x, f.y, f.w, f.h, f.px FROM faces f JOIN photos p ON p.id = f.photo_id "
            "WHERE f.px IS NOT NULL"
        ).fetchall()
    finally:
        old.close()
    with index.tx(items=False) as db:
        known = {r[0] for r in db.execute("SELECT DISTINCT fingerprint FROM items")}
        marks = [(q,) for q in read if q in known]
        db.executemany("INSERT OR IGNORE INTO faces_read (fingerprint) VALUES (?)", marks)
        db.executemany(
            "UPDATE faces SET px = ? WHERE fingerprint = ? AND x = ? AND y = ? AND w = ? AND h = ?",
            [(float(px), q, x, y, w, h) for q, x, y, w, h, px in sizes if q in known],
        )
        db.execute("INSERT INTO kv (key, value) VALUES (?, 'done') ON CONFLICT (key) DO UPDATE SET value = 'done'",
                   (key,))  # fmt: skip
    log.info("the old homepix had read %d of these photos for faces", len(marks))
    return len(marks)


def bring_in_duplicates(index: Index) -> dict[int, int]:
    """For each library folder not done yet: the groups the owner told the old homepix weren't duplicates, as pairs
    of fingerprints (never offered again). Once per folder, after bring_in; an unplugged folder is left for
    later. (Its perceptual hashes aren't brought in: they were taken another way, see duplicates/phash.) Library
    id -> pairs brought in."""
    out: dict[int, int] = {}
    for lib in index.libraries():
        key = f"oldapp-dups:{lib.id}"
        if index.get_kv(key) == "done" or index.get_kv(f"oldapp-search:{lib.id}") != "done":
            continue
        root = drives.locate(lib.drive_id, lib.rel_root)
        if root is None:
            continue
        old = root.joinpath(*OLD_DB)
        try:
            out[lib.id] = _apart_pairs(index, old) if old.is_file() else 0
        except sqlite3.Error as e:
            log.warning("couldn't read the old homepix's duplicates in %s: %s", old, e)
            continue
        index.set_kv(key, "done")
    return out


def _apart_pairs(index: Index, path) -> int:
    old = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        if not old.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'apart'").fetchone():
            return 0
        pairs = old.execute(
            "SELECT pa.qhash, pb.qhash FROM apart JOIN photos pa ON pa.id = apart.a JOIN photos pb ON pb.id = apart.b "
            "WHERE pa.qhash IS NOT NULL AND pb.qhash IS NOT NULL"
        ).fetchall()
    finally:
        old.close()
    with index.tx(items=False) as db:
        known = {r[0] for r in db.execute("SELECT DISTINCT fingerprint FROM items")}
        rows = sorted({tuple(sorted(p)) for p in pairs if p[0] in known and p[1] in known})
        db.executemany("INSERT OR IGNORE INTO dup_apart (a, b) VALUES (?, ?)", rows)
    index.dups_were_changed()
    log.info("the old homepix had %d pairs of photos that aren't duplicates", len(rows))
    return len(rows)
