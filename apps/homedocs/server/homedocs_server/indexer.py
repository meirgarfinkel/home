# SPDX-License-Identifier: AGPL-3.0-or-later
"""Keeping the index in step with the folders: finding new, changed, moved and removed files, reading them
into passages, and saving those. One pass at a time, on a background thread.

A pass, for each folder given:
1. Scan: walk the folder (skipping hidden files and folders, links to folders, what's left out, and the
   kinds of file that aren't read) and compare what's there with the files table. A folder that can't be
   reached, or that has emptied completely (an unplugged drive's mount point looks just like that), marks its files
   offline and keeps them.
2. New files are added as pending; changed ones (other size or modified time) become pending.
3. Read every pending file, newest first: each is read, split and saved in one transaction, so stopping
   anywhere leaves every file either fully old or fully new. A file whose contents match one that
   vanished in this pass was moved or renamed: it takes over that file's passages instead of being read
   again. One whose contents didn't change (only touched) is just marked as seen.
4. Files that vanished and weren't found elsewhere are removed with their passages.

Files from folders no longer given, or left out, are removed first. Nothing on disk is ever changed.

Only one homedocs indexes a library at a time: a pass first takes a lock file in the data folder, and if another
holds it, this one leaves the indexing to it.
"""

import hashlib
import os
import stat
import sys
import time
from pathlib import Path

from . import parsers, passages, store
from .config import EMBED_BATCH, FETCH, FILE_TYPES, MAX_FILE_MB
from .db import Library


def folder_prefix(folder) -> str:
    """folder with a separator after it: what the paths inside it start with."""
    return str(folder).rstrip("/\\") + os.sep


def inside(path: str, prefixes) -> bool:
    """Is path inside one of the folders these folder_prefix()es are of?"""
    return any(path.startswith(p) for p in prefixes)


def within(path: str, places) -> bool:
    """Is path one of places, or inside one of them (folders)?"""
    return any(path == p or path.startswith(folder_prefix(p)) for p in places)


class Stopped(Exception):
    """The pass was asked to stop: it carries on from here next time."""


def _hidden(path: str, name: str) -> bool:
    if name.startswith((".", "~$")):  # (~$: the lock files Word leaves beside open documents)
        return True
    if os.name == "nt":
        try:
            return bool(os.stat(path, follow_symlinks=False).st_file_attributes & stat.FILE_ATTRIBUTE_HIDDEN)
        except OSError:
            return True
    return False


def scan(root: str, should_stop=lambda: False, left=(), skip: Path | None = None) -> dict | None:
    """Every readable kind of file under root, apart from what's left out (left: paths):
    path -> (size, modified time). None if root can't be reached. Raises Stopped if should_stop() says so
    (checked in every folder). skip: a folder never entered (the data folder)."""
    left = set(left)
    try:
        if not os.path.isdir(root):
            return None
        os.listdir(root)
    except OSError:
        return None
    skip = os.path.normcase(str(skip.resolve())) if skip else None
    found = {}
    for dirpath, dirnames, filenames in os.walk(root):  # (doesn't follow links to folders)
        if should_stop():
            raise Stopped
        dirnames[:] = [
            d
            for d in dirnames
            if not _hidden(os.path.join(dirpath, d), d)
            and os.path.normcase(os.path.join(dirpath, d)) != skip
            and not os.path.islink(os.path.join(dirpath, d))
            and os.path.join(dirpath, d) not in left
        ]
        for name in filenames:
            if os.path.splitext(name)[1].lower() not in FILE_TYPES:
                continue
            p = os.path.join(dirpath, name)
            if p in left or _hidden(p, name):
                continue
            try:
                st = os.stat(p)
            except OSError:
                continue  # gone already, or a broken link
            if stat.S_ISREG(st.st_mode):
                found[p] = (st.st_size, st.st_mtime)
    return found


def file_hash(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def index_pass(
    lib: Library, folders: list[str], left_out: list[str], should_stop=lambda: False, report=lambda **info: None
) -> dict:
    """One pass over folders (see the top of this file), apart from left_out (folders and files).
    report(phase=, done=, todo=, file=) tells how it's going. Returns counts: read, failed, moved, removed,
    offline; or {"elsewhere": True} if another pass holds the library. Raises Stopped."""
    lock = IndexLock(lib.data_dir)
    if not lock.acquire():
        return {"elsewhere": True}
    try:
        return _index_pass(lib, folders, should_stop, report, left_out)
    finally:
        lock.release()


def _index_pass(lib, roots, should_stop, report, left=()) -> dict:
    db = lib.db
    info = {"read": 0, "failed": 0, "moved": 0, "removed": 0, "offline": 0}
    report(phase="scanning", done=0, todo=0, file=None)
    prefixes = [folder_prefix(r) for r in roots]
    known = {r["path"]: r for r in db.execute("SELECT id, path, size, mtime, status, hash FROM files")}
    with db:  # files from folders that were removed, or left out
        for path, row in list(known.items()):
            if not inside(path, prefixes) or within(path, left):
                store.drop_file(db, row["id"])
                del known[path]
                info["removed"] += 1

    vanished = {}  # id -> row: gone from a folder that could be looked through (maybe moved)
    for root, prefix in zip(roots, prefixes, strict=True):
        found = scan(root, should_stop, left, skip=lib.data_dir)
        mine = {p: r for p, r in known.items() if p.startswith(prefix)}
        if found is None or (not found and mine):
            with db:
                db.executemany("UPDATE files SET offline = 1 WHERE id = ?", [(r["id"],) for r in mine.values()])
            info["offline"] += len(mine)
            continue
        with db:
            db.executemany(
                "UPDATE files SET offline = 0 WHERE id = ? AND offline = 1", [(r["id"],) for r in mine.values()]
            )
            for path, (size, mtime) in found.items():
                row = mine.get(path)
                too_big = size > MAX_FILE_MB * 1024 * 1024
                if row is not None and row["size"] == size and row["mtime"] == mtime:
                    continue
                if row is None:
                    db.execute(
                        "INSERT INTO files (path, name, size, mtime, status, error) VALUES (?, ?, ?, ?, ?, ?)",
                        (path, os.path.basename(path), size, mtime, *_status(too_big)),
                    )
                elif too_big:
                    db.execute(
                        "UPDATE files SET size = ?, mtime = ?, status = ?, error = ? WHERE id = ?",
                        (size, mtime, *_status(True), row["id"]),
                    )
                else:  # changed: read again (its passages, and why it failed if it did, stay until then)
                    db.execute(
                        "UPDATE files SET size = ?, mtime = ?, status = 'pending' WHERE id = ?",
                        (size, mtime, row["id"]),
                    )
        vanished.update({r["id"]: r for p, r in mine.items() if p not in found})

    todo = db.execute(
        "SELECT id, path, size, mtime, hash FROM files WHERE status = 'pending' AND offline = 0 ORDER BY mtime DESC"
    ).fetchall()
    by_hash = {r["hash"]: r for r in vanished.values() if r["hash"]}
    for done, row in enumerate(todo):
        if should_stop():
            raise Stopped
        report(phase="reading", done=done, todo=len(todo), file=row["path"])
        _read_one(db, row, by_hash, vanished, info)
    report(phase="reading", done=len(todo), todo=len(todo), file=None)

    with db:
        for row in vanished.values():
            store.drop_file(db, row["id"])
            info["removed"] += 1
    return info


def dense_pass(lib: Library, embedder, should_stop=lambda: False, report=lambda **info: None) -> int:
    """Give every passage without a vector from embedder one. A passage whose text (file name, headings and
    words) the model has read already reuses that vector. Returns how many passages got one; raises Stopped."""
    return _model_pass(
        lib,
        "dense",
        "vec",
        embedder.key,
        lambda texts: [v.tobytes() for v in embedder.embed(texts, EMBED_BATCH)],
        should_stop,
        report,
        "embedding",
    )


def sparse_pass(lib: Library, encoder, should_stop=lambda: False, report=lambda **info: None) -> int:
    """Give every passage without expanded words from encoder its own (copies reuse them, as dense_pass)."""
    return _model_pass(
        lib,
        "sparse_terms",
        "terms",
        encoder.key,
        lambda texts: [store.pack_terms(t) for t in encoder.encode(texts, EMBED_BATCH)],
        should_stop,
        report,
        "expanding",
    )


def _model_pass(lib, table, column, model, make, should_stop, report, phase) -> int:
    db = lib.db
    done = 0
    while True:
        if should_stop():
            raise Stopped
        fetched = store.without(db, table, model, FETCH)
        if not fetched:
            return done
        for at in range(0, len(fetched), EMBED_BATCH * 4):  # (saved as it goes; stopping waits for one batch)
            if should_stop():
                raise Stopped
            rows = fetched[at : at + EMBED_BATCH * 4]
            report(phase=phase, done=done, todo=None, file=None)
            texts = [store.model_text(r["name"], r["heading"], r["text"]) for r in rows]
            digests = [store.digest(t) for t in texts]
            blobs = store.known(db, table, column, model, digests)
            new = {d: t for d, t in zip(digests, texts, strict=True) if d not in blobs}  # (once each)
            if new:
                blobs.update(zip(new, make(list(new.values())), strict=True))
            store.save_rows(
                db, table, column, model, [(r["id"], d, blobs[d]) for r, d in zip(rows, digests, strict=True)]
            )
            done += len(rows)


def _status(too_big: bool) -> tuple[str, str | None]:
    """A file's status and error when it's found new or changed."""
    if too_big:
        return "skipped", f"Larger than {MAX_FILE_MB} MB, so it wasn't read."
    return "pending", None


# What a file read before is once found unchanged (or moved): as it was, failed or not
_AS_BEFORE = "status = CASE WHEN error IS NULL THEN 'indexed' ELSE 'failed' END"


def _read_one(db, row, by_hash, vanished, info):
    path = row["path"]
    try:
        digest = file_hash(path)
    except OSError:
        return  # gone or locked since the scan: the next pass sees what became of it
    with db:
        if digest == row["hash"]:  # only touched: the passages are still right
            db.execute(f"UPDATE files SET {_AS_BEFORE} WHERE id = ?", (row["id"],))
            return
        old = by_hash.pop(digest, None)
        if old is not None and old["id"] in vanished:  # moved or renamed: it keeps its passages
            del vanished[old["id"]]
            store.drop_file(db, row["id"])  # (its own passages first: a file moved over another one)
            store.rename_file(db, old["id"], path, os.path.basename(path))
            db.execute(
                f"UPDATE files SET size = ?, mtime = ?, {_AS_BEFORE} WHERE id = ?",
                (row["size"], row["mtime"], old["id"]),
            )
            info["moved"] += 1
            return
    try:
        doc = parsers.read(path)
        parts = passages.split(doc)
    except parsers.ReadError as e:
        _failed(db, row["id"], digest, str(e))
        info["failed"] += 1
        return
    except Exception as e:  # a file no reader expected: say so, and carry on with the rest
        print(f"couldn't read {path}: {e!r}", file=sys.stderr)
        _failed(db, row["id"], digest, f"Couldn't read this file ({type(e).__name__}).")
        info["failed"] += 1
        return
    with db:
        store.save_passages(db, row["id"], parts)
        db.execute(
            "UPDATE files SET status = 'indexed', error = NULL, hash = ?, indexed_at = ? WHERE id = ?",
            (digest, time.time(), row["id"]),
        )
    info["read"] += 1


def _failed(db, file_id, digest, why):
    with db:  # its old passages (if it had any) no longer match the file
        store.drop_passages(db, file_id)
        db.execute(
            "UPDATE files SET status = 'failed', error = ?, hash = ?, indexed_at = ? WHERE id = ?",
            (why, digest, time.time(), file_id),
        )


# --- one pass at a time -----------------------------------------------------------------------------


class IndexLock:
    """An exclusive lock on a file in the data folder, held across processes; released if the process dies."""

    def __init__(self, data_dir: Path):
        self.path = Path(data_dir) / "indexing.lock"
        self.f = None

    def acquire(self) -> bool:
        f = open(self.path, "a+b")  # noqa: SIM115 (held open while indexing: it's the lock)
        try:
            if os.name == "nt":
                import msvcrt

                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            f.close()
            return False
        self.f = f
        return True

    def release(self):
        if self.f is not None:
            if os.name == "nt":  # Windows wants it unlocked before closing; elsewhere closing is enough
                import msvcrt

                try:
                    self.f.seek(0)
                    msvcrt.locking(self.f.fileno(), msvcrt.LK_UNLCK, 1)
                except OSError:
                    pass
            self.f.close()
            self.f = None
