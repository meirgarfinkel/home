# SPDX-License-Identifier: AGPL-3.0-or-later
"""Changing files: move, copy, Trash and restore, with undo and redo, journaled so that a crash at any moment
loses nothing and leaves the index matching the disk (PIX-G3, PIX-G4). Ported from the old homepix.

How a file is never lost:
- Nothing is ever overwritten (safefs). A name that's taken gets _1, _2, ... like the library's.
- Every operation is written to the journal (ops, op_steps) before any file is touched, and each step's
  destination is recorded before the step happens. So after a crash, recover() can tell from where each file
  is what was done: a step whose file is at its destination is finished.
- Moves happen in two phases: first every file is renamed to a hidden name beside itself, then each goes to
  its destination. Chains and swaps (A -> B while B -> C) are then safe whatever the order.
- The index changes in the same transaction that marks a step finished, and while a move is under way its row
  is at the file's hidden name too, so the index always matches the disk. (Hidden names are never indexed.)
- A trashed photo's row is kept in its step (`before`), and put back when it's restored: undo brings it back
  to the timeline without reading the file again (its thumbnails and previews are kept by fingerprint).

Paths in steps are absolute, and each also has its folder by drive (src_ref, dst_ref): when a drive comes back
at another mount point, the steps are read at its new place (where_now). A path inside a library folder is that
library's item; one outside every library is a plain file (moved, but not indexed).

Steps (op_steps.action): move, copy, trash, restore; meta (details written into a file through ExifTool, the old
values kept to write back: ADR 0025; what the index keeps by fingerprint follows the file's new one); and, changing
only the index, people (who's who, see people/naming), apart ("not duplicates" pairs) and kept (Declutter's).
op_steps.done: 0 planned, 1 under way (a move's file is at its hidden name; a Trash name is reserved), 2 finished, 3
skipped (why: in `after`). An operation's state: running, done, interrupted (stopped or crashed partway: what finished
stays finished and can be undone), undone.
"""

import contextlib
import datetime as dt
import filecmp
import json
import os
import shutil
from pathlib import Path

from . import drives
from . import trash as trashcan
from .db import COLUMNS, Index, apply_left_out
from .duplicates import keyed
from .media import dates, metadata
from .media.fingerprint import quick_hash
from .people import naming
from .safefs import copy_file, free_name, move_file, path_key, rename_noreplace

PLANNED, UNDER_WAY, FINISHED, SKIPPED = 0, 1, 2, 3
STEP = "id, op_id, seq, action, src, dst, done, before, after, src_ref, dst_ref"
AWAY = "its drive isn't connected"
ROW = [c.strip() for c in COLUMNS.split(",")]


def _now() -> str:
    return dt.datetime.now().isoformat(sep=" ", timespec="seconds")


def _hidden(path: str, op_id: int, seq: int, what: str) -> str:
    """HomePix's own name for a file in transit, next to path (hidden, so indexing skips it)."""
    return os.path.join(os.path.dirname(path), f".homepix-{what}-{op_id}-{seq}")


def _steps(db, where: str, args) -> list[dict]:
    """The steps, their paths where their drives are now."""
    names = [c.strip() for c in STEP.split(",")]
    rows = [dict(zip(names, r, strict=True)) for r in db.execute(f"SELECT {STEP} FROM op_steps WHERE {where}", args)]
    found: dict = {}
    for r in rows:
        r["src"], src_away = _where_now(r["src"], r["src_ref"], found)
        r["dst"], dst_away = _where_now(r["dst"], r["dst_ref"], found)
        r["away"] = src_away or dst_away
    return rows


def finished_steps(index: Index, op_id: int) -> list[dict]:
    """An operation's finished steps, their paths where their drives are now."""
    with index.lock:
        return _steps(index.db, "op_id = ? AND done = ? ORDER BY seq", (op_id, FINISHED))


def where_now(path: str | None, ref: str | None, found: dict | None = None) -> str | None:
    """A step's path today: its folder found again by drive (the drive may be mounted elsewhere now); the path
    as written when there's no ref or the folder isn't found."""
    return _where_now(path, ref, {} if found is None else found)[0]


def _where_now(path: str | None, ref: str | None, found: dict) -> tuple[str | None, bool]:
    """(where_now, away): away when the step's drive isn't connected. Its folder may just be gone (an emptied
    year folder): then the path as written is still on that drive. But if what's at the written place now is
    another drive (another card in the same reader, or the empty mount point), the step must not touch it."""
    if path is None or ref is None:
        return path, False
    key = tuple(json.loads(ref))
    if key not in found:
        folder = drives.locate(*key)
        found[key] = (str(folder), False) if folder is not None else (None, _another_drive(path, key[0]))
    folder, away = found[key]
    return (os.path.join(folder, os.path.basename(path)) if folder is not None else path), away


def _another_drive(path: str, drive_id: str) -> bool:
    """Is the nearest folder that exists above path on a drive other than drive_id?"""
    here = Path(os.path.abspath(path)).parent
    while not here.is_dir() and here != here.parent:
        here = here.parent
    try:
        return drives.identify(here).drive_id != drive_id
    except OSError:
        return True


def _ref(path: str | None, known: dict) -> str | None:
    """A path's folder by drive (JSON), for where_now; None when it can't be told."""
    if path is None:
        return None
    folder = os.path.dirname(os.path.abspath(path))
    if folder not in known:
        try:
            r = drives.identify(Path(folder))
            known[folder] = json.dumps([r.drive_id, r.rel_root])
        except (OSError, ValueError):
            known[folder] = None
    return known[folder]


def _op(db, op_id) -> dict | None:
    r = db.execute("SELECT id, kind, summary, state, undoes FROM ops WHERE id = ?", (op_id,)).fetchone()
    return dict(zip(("id", "kind", "summary", "state", "undoes"), r, strict=True)) if r else None


# --- the index side ------------------------------------------------------------------------------------


class Places:
    """Which library a path is in, and where in it."""

    def __init__(self, index: Index):
        self.roots = []
        for lib in index.libraries():
            root = drives.locate(lib.drive_id, lib.rel_root)
            if root is not None:
                self.roots.append((lib.id, os.path.realpath(root)))

    def path_of(self, lib_id: int, rel_path: str) -> str | None:
        root = dict(self.roots).get(lib_id)
        return os.path.join(root, *rel_path.split("/")) if root else None

    def where(self, path) -> tuple[int, str] | None:
        if not path:
            return None
        p = os.path.join(os.path.realpath(os.path.dirname(os.path.abspath(path))), os.path.basename(path))
        for lib_id, root in self.roots:
            if p.startswith(root + os.sep):
                return lib_id, os.path.relpath(p, root).replace(os.sep, "/")
        return None


def _move_row(db, a, b) -> int:
    """The item at place a is now at place b (None: outside the library, so it leaves the index)."""
    if a is None:
        return 0
    if b is None:
        return db.execute("DELETE FROM items WHERE library_id = ? AND rel_path = ?", a).rowcount
    n = db.execute(
        "UPDATE items SET library_id = ?, rel_path = ? WHERE library_id = ? AND rel_path = ?", (*b, *a)
    ).rowcount
    apply_left_out(db, *b)  # into (or out of) a left-out folder
    if a[0] == b[0]:  # a Live Photo's movie that moved
        db.execute("UPDATE items SET movie_rel_path = ? WHERE library_id = ? AND movie_rel_path = ?", (b[1], *a))
    return n


def _clear(db, b):
    """A file has just arrived at place b, where there was none: a row still there is a file deleted outside
    HomePix that indexing hasn't caught up with. It goes, or it would hold the name (paths are unique)."""
    if b is not None:
        db.execute("DELETE FROM items WHERE library_id = ? AND rel_path = ?", b)


def _snapshot(db, a) -> dict | None:
    if a is None:
        return None
    r = db.execute(f"SELECT id, {COLUMNS}, phash FROM items WHERE library_id = ? AND rel_path = ?", a).fetchone()
    return dict(zip(["id", *ROW, "phash"], r, strict=True)) if r else None


def _put(db, b, snap: dict):
    if b is None or snap is None:
        return
    row = snap | {"rel_path": b[1]}
    # put back under its own id when that's free (a restored photo is the same item: links to it still work);
    # a copy, whose original still has it, gets a new one
    keep = row.get("id") is not None and db.execute("SELECT 1 FROM items WHERE id = ?", (row["id"],)).fetchone() is None
    cols = ["id", *ROW] if keep else ROW
    db.execute(
        f"INSERT INTO items (library_id, {', '.join(cols)}) VALUES (?, {', '.join('?' * len(cols))}) "
        f"ON CONFLICT (library_id, rel_path) DO UPDATE SET {', '.join(f'{c} = excluded.{c}' for c in ROW[1:])}",
        (b[0], *(row[c] for c in cols)),
    )
    apply_left_out(db, *b)
    if snap.get("phash") is not None:  # (its perceptual hash, for duplicates: not worked out again)
        db.execute("UPDATE items SET phash = ? WHERE library_id = ? AND rel_path = ?", (snap["phash"], *b))


def _update_index(db, places: Places, step) -> dict:
    """Bring the index in line with a finished step. Returns what to remember about it."""
    action, src, dst = step["action"], step["src"], step["dst"]
    a, b = places.where(src), places.where(dst)
    if action in ("move", "copy") and dst != src:
        _clear(db, b)
    if action == "move":
        # The row is at the file's hidden name once it's staged; at src only if a crash came first.
        temp = places.where(_hidden(src, step["op_id"], step["seq"], "moving"))
        if _move_row(db, temp, b) == 0:
            _move_row(db, a, b)
    elif action == "copy":
        _put(db, b, _snapshot(db, a))
    elif action == "trash":
        if a is not None:
            db.execute("DELETE FROM items WHERE library_id = ? AND rel_path = ?", a)
    elif action == "restore":
        snap = json.loads(step["before"] or "{}").get("snapshot")
        if snap and b is not None and _snapshot(db, b) is None:
            _put(db, b, snap)
    elif action == "people":  # only the index changes: committed with being marked finished
        change = json.loads(step["before"])
        naming.apply(db, change["new"], change["old"])
    elif action == "apart":
        _apart(db, json.loads(step["before"])["new"])
    elif action == "kept":
        _kept(db, json.loads(step["before"])["new"])
    elif action == "meta":
        before = step["before"]
        return _reread(db, a, src, json.loads(before) if isinstance(before, str) else before)
    else:
        raise ValueError(f"unknown step {action}")
    return {}


def _kept(db, state: dict) -> None:
    """Declutter's Keep (kept: true) or its undoing (false), by fingerprint."""
    fps = [(fp,) for fp in state["fps"]]
    if state["kept"]:
        db.executemany("INSERT OR IGNORE INTO declutter_kept (fingerprint) VALUES (?)", fps)
    else:
        db.executemany("DELETE FROM declutter_kept WHERE fingerprint = ?", fps)


def _apart(db, state: dict) -> None:
    """Set what a "not duplicates" change (or its undoing) leaves: pairs of fingerprints."""
    pairs = [tuple(sorted(p)) for p in state["pairs"]]
    if state["apart"]:
        db.executemany("INSERT OR IGNORE INTO dup_apart (a, b) VALUES (?, ?)", pairs)
    else:
        db.executemany("DELETE FROM dup_apart WHERE a = ? AND b = ?", pairs)


def _reread(db, a, path: str, before: dict | None = None) -> dict:
    """A file whose details were just written: its row read again (its size, time and fingerprint changed; its
    date may have), and what's known by its old fingerprint follows the new one. Returns {"fp": [old, new]}.
    A rotated photo (before["orientation"]: [old, new]) has its size swapped and its face boxes turned (those it
    brought with it, not ones its new fingerprint already had: a copy shown that way)."""
    if a is None:
        return {}
    r = db.execute("SELECT id, fingerprint, kind FROM items WHERE library_id = ? AND rel_path = ?", a).fetchone()
    if r is None:
        return {}
    item_id, old, kind = r
    st = os.stat(path)
    new = quick_hash(Path(path), st.st_size)
    taken, source, _ = dates.quick_file_date(path, "video" if kind == "video" else "photo", st.st_mtime)
    db.execute(
        "UPDATE items SET size = ?, mtime = ?, fingerprint = ?, taken = ?, taken_source = ?, month = ?, "
        "sha256 = NULL WHERE id = ?",
        (st.st_size, st.st_mtime, new, taken, source, int(taken[:4] + taken[5:7]), item_id),
    )
    turn = (before or {}).get("orientation")
    had_faces = turn and db.execute("SELECT 1 FROM faces WHERE fingerprint = ? LIMIT 1", (new,)).fetchone()
    keyed.follow(db, old, new)
    if turn and metadata.quarter_turns(*turn) % 2:
        db.execute("UPDATE items SET width = height, height = width WHERE id = ?", (item_id,))
    if turn and not had_faces and old != new:
        rows = db.execute("SELECT id, x, y, w, h FROM faces WHERE fingerprint = ?", (new,)).fetchall()
        for face_id, *box in rows:
            if None not in box:
                db.execute(
                    "UPDATE faces SET x = ?, y = ?, w = ?, h = ? WHERE id = ?",
                    (*metadata.move_box(box, *turn), face_id),
                )
    return {"fp": [old, new]}


def _mark_finished(db, places, step, dst=None):
    """The step's file is where it should be: update the index and mark it finished, together."""
    step = dict(step)
    if dst is not None:
        if step.get("dst_ref") is None or os.path.dirname(dst) != os.path.dirname(step["dst"] or ""):
            step["dst_ref"] = _ref(dst, {})
        step["dst"] = dst
    after = _update_index(db, places, step)
    db.execute(
        "UPDATE op_steps SET done = ?, dst = ?, after = ?, dst_ref = ? WHERE id = ?",
        (FINISHED, step["dst"], json.dumps(after), step.get("dst_ref"), step["id"]),
    )


def _mark_skipped(db, step, why: str):
    db.execute("UPDATE op_steps SET done = ?, after = ? WHERE id = ?", (SKIPPED, json.dumps({"why": why}), step["id"]))


def _update_step(db, step, **fields):
    if fields.get("dst") is not None and "dst_ref" not in fields:  # (a Trash name, a free name: by drive too)
        fields["dst_ref"] = _ref(fields["dst"], {})
    db.execute(
        f"UPDATE op_steps SET {', '.join(f'{k} = ?' for k in fields)} WHERE id = ?", (*fields.values(), step["id"])
    )
    step.update(fields)


# --- planning ------------------------------------------------------------------------------------------


def plan_moves(pairs, freed=()) -> list[dict]:
    """[(src, wanted dst)] -> move steps. A wanted name that's taken (and not being vacated by another file in
    the same operation, or going to the Trash first: freed) gets _1, _2, ...; files already where they're wanted
    are left out."""
    srcs = {path_key(os.path.abspath(s)) for s, d in pairs if os.path.abspath(s) != os.path.abspath(d)}
    srcs |= {path_key(os.path.abspath(p)) for p in freed}
    planned, steps = set(), []
    for src, dst in pairs:
        src, dst = os.path.abspath(src), os.path.abspath(dst)
        if src == dst:
            continue
        folder, name = os.path.split(dst)
        stem, ext = os.path.splitext(name)
        n, candidate = 0, dst
        while (key := path_key(candidate)) in planned or (os.path.lexists(candidate) and key not in srcs):
            n += 1
            candidate = os.path.join(folder, f"{stem}_{n}{ext}")
        planned.add(key)
        steps.append({"action": "move", "src": src, "dst": candidate})
    return steps


def plan_into(paths, folder, action: str) -> list[dict]:
    """Move or copy files into folder, keeping their names (made free if taken)."""
    folder = os.path.abspath(folder)
    if action == "move":
        return with_sidecars(plan_moves([(p, os.path.join(folder, os.path.basename(p))) for p in paths]))
    taken, steps = set(), []
    for p in paths:
        name = free_name(folder, os.path.basename(p), taken)
        taken.add(name)
        steps.append({"action": "copy", "src": os.path.abspath(p), "dst": os.path.join(folder, name)})
    return with_sidecars(steps)


def plan_rotate(index: Index, path) -> list[dict]:
    """Turn a photo a quarter turn clockwise (only its orientation is written). Raises metadata.CantChange with
    the reason, or metadata.MetadataError when ExifTool can't read it."""
    path = os.path.abspath(path)
    d = metadata.read([path]).get(path)
    if d is None:
        raise metadata.MetadataError("ExifTool couldn't read it")
    new = metadata.rotate_changes(path, d)
    before = {
        "old": metadata.values_before(d, new),
        "new": new,
        "orientation": [d.orientation, metadata.turned(d.orientation)],
    }
    return [{"action": "meta", "src": path, "dst": path, "before": before}]


def plan_trash(paths) -> list[dict]:
    """To the Trash, with their sidecars."""
    return with_sidecars([{"action": "trash", "src": os.path.abspath(p), "dst": None} for p in paths])


def with_companions(index: Index, paths) -> list[str]:
    """paths, each followed by its Live Photo's movie (the index knows which): a photo and its movie are one
    item, and go wherever it goes. (Sidecars are added by the plans themselves.)"""
    places = Places(index)
    out, seen = [], set()
    for p in paths:
        p = os.path.abspath(p)
        for q in [p, *_movie_of(index, places, p)]:
            if path_key(q) not in seen:
                seen.add(path_key(q))
                out.append(q)
    return out


def _movie_of(index, places, path) -> list[str]:
    a = places.where(path)
    if a is None:
        return []
    with index.lock:
        r = index.db.execute("SELECT movie_rel_path FROM items WHERE library_id = ? AND rel_path = ?", a).fetchone()
    if not r or not r[0]:
        return []
    movie = places.path_of(a[0], r[0])
    return [movie] if movie and os.path.lexists(movie) else []


# --- sidecars: the small files beside a photo that belong to it (from the old homepix) --------------------


SIDECAR_EXTS = (".aae", ".xmp", ".json")


def sidecars(paths) -> dict[str, list[tuple[str, bool]]]:
    """{file: [(sidecar, named by its whole name)]} for those of paths that have any: IMG_1.JPG.xmp
    (by its whole name), or IMG_1.xmp (by its stem). One named by the stem is left out when another
    file there, not among paths, has that stem (a RAW and its JPEG share one)."""
    paths = [os.path.abspath(p) for p in paths]
    asked = {path_key(p) for p in paths}
    folders, used, out = {}, set(), {}
    for p in paths:
        folder, name = os.path.split(p)
        if folder not in folders:
            try:
                names = os.listdir(folder)
            except OSError:
                names = []
            side, stems = {}, {}
            for n in names:
                stem, ext = os.path.splitext(n)
                if ext.lower() in SIDECAR_EXTS:
                    side[n.lower()] = n
                else:
                    stems.setdefault(stem.lower(), []).append(path_key(os.path.join(folder, n)))
            folders[folder] = side, stems
        side, stems = folders[folder]
        stem = os.path.splitext(name)[0]
        found = []
        for ext in SIDECAR_EXTS:
            for base, whole in ((name, True), (stem, False)):
                n = side.get((base + ext).lower())
                if n is None or os.path.join(folder, n) in used:
                    continue
                if not whole and any(k not in asked for k in stems.get(stem.lower(), ())):
                    continue
                used.add(os.path.join(folder, n))
                found.append((os.path.join(folder, n), whole))
        if found:
            out[p] = found
    return out


def with_sidecars(steps) -> list[dict]:
    """steps, plus the same for the sidecars of the files they move, copy or trash: named after where
    their file ends up (IMG_1_1.jpg's is IMG_1_1.jpg.xmp), so the two still match."""
    files = [s for s in steps if s["action"] in ("move", "copy", "trash")]
    sides = sidecars([s["src"] for s in files])
    if not sides:
        return steps
    leaving = {path_key(s["src"]) for s in files if s["action"] != "copy"}
    leaving |= {path_key(side) for s in files if s["action"] != "copy" for side, _ in sides.get(s["src"], ())}
    taken = {path_key(s["dst"]) for s in steps if s.get("dst")}
    extra = []
    for s in files:
        for side, whole in sides.get(s["src"], ()):
            if s["action"] == "trash":
                extra.append({"action": "trash", "src": side, "dst": None})
                continue
            folder, name = os.path.split(s["dst"])
            stem = name if whole else os.path.splitext(name)[0]  # IMG_1.jpg(.xmp) or IMG_1(.xmp)
            ext = os.path.splitext(side)[1]
            n, candidate = 0, os.path.join(folder, stem + ext)
            while (key := path_key(candidate)) in taken or (os.path.lexists(candidate) and key not in leaving):
                n += 1
                candidate = os.path.join(folder, f"{stem}_{n}{ext}")
            taken.add(key)
            if candidate != side:
                extra.append({"action": s["action"], "src": side, "dst": candidate})
    return steps + extra


# --- running -------------------------------------------------------------------------------------------


class Result:
    def __init__(self, op_id, finished=0, skipped=None, stopped=False):
        self.op_id, self.finished, self.skipped, self.stopped = op_id, finished, skipped or [], stopped

    def __repr__(self):
        return f"Result(op={self.op_id}, finished={self.finished}, skipped={self.skipped}, stopped={self.stopped})"


def run(index: Index, kind: str, summary: str, steps: list[dict], progress=None, should_stop=None, undoes=None):
    """Do an operation. Its steps are journaled first; then moves (in two phases), copies, Trash and restores.
    progress(done, total) is called as it goes; should_stop() is checked between files (a move already under
    way always finishes). Returns a Result; nothing raises for a single file that can't be done: it's skipped,
    and the reason is in Result.skipped as (path, reason)."""
    places = Places(index)
    op = _Op(index, places, _journal(index, places, kind, summary, steps, undoes), progress, should_stop)
    trashing: dict = {}
    try:
        early = op.trash_in_the_way()
        op.move()
        trashing = op.reserve_trash(early)
        op.do_the_rest(trashing)
    except BaseException:
        op.close(trashing)  # never left "running" with its Trash names held
        raise
    return op.close(trashing)


def _journal(index, places, kind, summary, steps, undoes) -> int:
    """The whole plan, on disk before any file is touched. Returns the operation's id."""
    with index.tx() as db:
        op_id = db.execute(
            "INSERT INTO ops (kind, summary, started, state, undoes) VALUES (?, ?, ?, 'running', ?)",
            (kind, summary, _now(), undoes),
        ).lastrowid
        known: dict = {}
        for seq, s in enumerate(steps):
            before = s.get("before")
            if s["action"] == "trash" and "snapshot" not in (before or {}):
                before = {**(before or {}), "snapshot": _snapshot(db, places.where(s["src"]))}
            db.execute(
                "INSERT INTO op_steps (op_id, seq, action, src, dst, before, src_ref, dst_ref) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    op_id,
                    seq,
                    s["action"],
                    s["src"],
                    s["dst"],
                    json.dumps(before) if before else None,
                    _ref(s["src"], known),
                    _ref(s["dst"], known),
                ),  # fmt: skip
            )
    return op_id


class _Op:
    """An operation being done: its steps, in phases, and how far it has got."""

    def __init__(self, index, places, op_id, progress, should_stop):
        self.index, self.places, self.op_id = index, places, op_id
        self.report = progress or (lambda done, total: None)
        self.should_stop = should_stop or (lambda: False)
        with index.lock:
            rows = _steps(index.db, "op_id = ? ORDER BY seq", (op_id,))
        self.result = Result(op_id)
        self.done = 0
        self.rows = [r for r in rows if not r["away"]]
        for r in rows:
            if r["away"]:
                self.skipped(r, AWAY)

    def stopping(self) -> bool:
        if self.result.stopped or self.should_stop():
            self.result.stopped = True
        return self.result.stopped

    def skipped(self, step, why):
        with self.index.tx() as db:
            _mark_skipped(db, step, why)
        self.result.skipped.append((step["src"], why))

    def finished(self, step, dst) -> bool:
        """The step's file is where it should be: index and journal follow. False (and skipped, with why) if
        the index couldn't be brought up to date."""
        try:
            with self.index.tx() as db:
                _mark_finished(db, self.places, step, dst)
        except Exception as e:
            self.skipped(step, f"done, but the library couldn't be brought up to date: {e}")
            return False
        if step["action"] == "people":
            self.index.faces_were_changed()  # (recognizing looks again)
        if step["action"] in ("meta", "apart"):
            self.index.dups_were_changed()
        if step["action"] == "meta":
            _media_follow(self.index, self.op_id, step["seq"])
        self.result.finished += 1
        self.done += 1
        self.report(self.done, len(self.rows))
        return True

    def _hidden(self, r, path, what):
        return _hidden(path, self.op_id, r["seq"], what)

    def _reserve(self, r) -> str | None:
        """A name in the Trash for this step's file, recorded as under way. None: skipped."""
        if not os.path.lexists(r["src"]):
            self.skipped(r, "it isn't there any more")
            return None
        try:
            dst = trashcan.reserve(r["src"])
        except OSError as e:
            self.skipped(r, e.strerror or str(e))
            return None
        with self.index.tx() as db:
            _update_step(db, r, dst=dst, done=UNDER_WAY)
        return dst

    def trash_in_the_way(self) -> set:
        """Trash that makes room for a move goes first. Returns those steps' ids."""
        room = {path_key(r["dst"]) for r in self.rows if r["action"] == "move" and r["dst"]}
        early = set()
        for r in self.rows:
            if r["action"] != "trash" or path_key(r["src"]) not in room:
                continue
            early.add(r["id"])
            dst = self._reserve(r)
            if dst is None:
                continue
            try:
                dst = trashcan.send(r["src"], dst)
            except OSError as e:
                trashcan.unreserve(dst)
                self.skipped(r, e.strerror or str(e))
                continue
            self.finished(r, dst)
        return early

    def move(self) -> dict:
        """The moves, in two phases. Returns {source: where it went}."""
        where = self.places.where
        staged = []
        for r in self.rows:  # phase 1: each file to its hidden name beside itself
            if r["action"] != "move":
                continue
            if self.stopping():
                break
            temp = self._hidden(r, r["src"], "moving")
            try:
                rename_noreplace(r["src"], temp)
            except FileNotFoundError:
                self.skipped(r, "it isn't there any more")
                continue
            except OSError as e:
                self.skipped(r, e.strerror or str(e))
                continue
            with self.index.tx() as db:  # the row follows (it can't go straight to a name being vacated)
                _move_row(db, where(r["src"]), where(temp))
                _update_step(db, r, done=UNDER_WAY)
            staged.append(r)
        moved_to = {}
        for r in staged:  # phase 2: each staged file to its destination (always finished once started)
            temp = self._hidden(r, r["src"], "moving")
            try:
                with self.index.tx() as db:
                    dst = _free_destination(db, r, r["dst"])
                move_file(temp, dst, self._hidden(r, dst, "partial"))
            except OSError as e:
                why = e.strerror or str(e)
                try:
                    rename_noreplace(temp, r["src"])  # put it back where it was
                except OSError:
                    # its name was taken meanwhile (by another file in this operation): beside it, under a free
                    # name, never left hidden
                    folder = os.path.dirname(r["src"])
                    try:
                        alt = os.path.join(folder, free_name(folder, os.path.basename(r["src"])))
                        rename_noreplace(temp, alt)
                    except OSError:
                        continue  # left under way: close() leaves the operation for recover()
                    with self.index.tx() as db:
                        _update_step(db, r, dst=alt)
                    if self.finished(r, alt):
                        self.result.skipped.append((r["src"], f"{why}; it's at {os.path.basename(alt)} instead"))
                    continue
                with self.index.tx() as db:
                    _move_row(db, where(temp), where(r["src"]))
                self.skipped(r, why)
                continue
            if self.finished(r, dst):
                moved_to[r["src"]] = dst
        return moved_to

    def reserve_trash(self, early) -> dict:
        """Trash: every name in it is chosen (and reserved) first. Returns {step id: step, with its dst}."""
        trashing = {}
        for r in self.rows:
            if r["action"] != "trash" or self.result.stopped or r["id"] in early:
                continue
            dst = self._reserve(r)
            if dst is not None:
                trashing[r["id"]] = dict(r) | {"dst": dst}
        return trashing

    def do_the_rest(self, trashing: dict):
        """Copies, Trash and restores. Trash done is taken out of trashing."""
        for r in self.rows:
            if r["action"] == "move" or (r["action"] == "trash" and r["id"] not in trashing):
                continue
            if self.stopping():
                break
            try:
                if r["action"] == "meta" and not os.path.lexists(r["src"]):
                    r = self._follow_rename(r)  # (renamed just now, by this change)
                dst = self._do_step(r, trashing)
            except FileNotFoundError:
                self.skipped(r, "it isn't there any more")
                continue
            except OSError as e:
                self.skipped(r, e.strerror or str(e))
                continue
            except Exception as e:  # this step only, not the whole operation
                self.skipped(r, str(e) or type(e).__name__)
                continue
            self.finished(r, dst)

    def _follow_rename(self, r):
        """A details step whose file this change has just moved: it goes to the new name."""
        with self.index.tx() as db:
            to = _renamed_to(db, self.op_id, r["src"])
            if to is None:
                return r
            r = dict(r)
            _update_step(db, r, src=to, dst=to)
        return r

    def _do_step(self, r, trashing):
        """Do one step. Returns where its file went."""
        action = r["action"]
        if action == "copy":
            with self.index.tx() as db:
                dst = _free_destination(db, r, r["dst"])
            copy_file(r["src"], dst, self._hidden(r, dst, "partial"))
        elif action == "trash":
            dst = trashing.pop(r["id"])["dst"]
            try:
                dst = trashcan.send(r["src"], dst)
            except BaseException:
                trashcan.unreserve(dst)
                raise
        elif action == "restore":
            with self.index.tx() as db:
                dst = _free_destination(db, r, r["dst"])
            trashcan.restore(r["src"], dst)
        elif action in ("people", "apart", "kept"):  # (done in the index, as it's marked finished)
            dst = None
        elif action == "meta":
            if not os.path.lexists(r["src"]):
                raise FileNotFoundError
            metadata.write(r["src"], json.loads(r["before"])["new"])
            dst = r["src"]
        else:
            raise ValueError(f"unknown step {action}")
        return dst

    def close(self, trashing: dict) -> Result:
        """What wasn't done is marked so (a reserved Trash name is let go), and the operation ends."""
        with self.index.tx() as db:
            for r in trashing.values():  # stopped before they went
                trashcan.unreserve(r["dst"])
                _mark_skipped(db, r, "stopped before it was done")
            for r in _steps(db, "op_id = ? AND done = ?", (self.op_id, PLANNED)):
                _mark_skipped(db, r, "stopped before it was done")
            state = "interrupted" if self.result.stopped else "done"
            if db.execute("SELECT 1 FROM op_steps WHERE op_id = ? AND done = ?", (self.op_id, UNDER_WAY)).fetchone():
                state = "running"  # a file still at its hidden name: recover() finishes it at the next start
            db.execute("UPDATE ops SET state = ?, finished = ? WHERE id = ?", (state, _now(), self.op_id))
        return self.result


def _free_destination(db, step, dst: str) -> str:
    """dst, or a free name beside it if something has taken it since the plan (recorded first). The folder is
    made if it's gone (undo after the folder was removed)."""
    folder = os.path.dirname(dst)
    os.makedirs(folder, exist_ok=True)
    if os.path.lexists(dst):
        dst = os.path.join(folder, free_name(folder, os.path.basename(dst)))
        _update_step(db, step, dst=dst)
    return dst


# --- after a crash -------------------------------------------------------------------------------------


def recover(index: Index) -> list[str]:
    """Finish what a crash interrupted: every step whose file reached its destination is marked finished (and
    the index updated); every move caught at its hidden name is completed; leftover partial copies are removed.
    Returns a line for each operation looked at."""
    places = Places(index)
    notes = []
    with index.lock:
        ops = [r[0] for r in index.db.execute("SELECT id FROM ops WHERE state = 'running' ORDER BY id")]
    for op_id in ops:
        with index.lock:
            op = _op(index.db, op_id)
            rows = _steps(index.db, "op_id = ? AND done IN (?, ?) ORDER BY seq", (op_id, PLANNED, UNDER_WAY))
        away = [r for r in rows if _absent(r)]
        if away:  # its drive isn't there (HomePix starts before it's mounted): left to finish when it is
            notes.append(f"{op['summary']}: waiting for {os.path.dirname(away[0]['src'])} to be there")
            continue
        try:
            fixed, started = 0, _second_phase_started(index, places, op_id)
        except Exception as e:  # one damaged change never stops the server from starting
            notes.append(f"{op['summary']}: couldn't be recovered: {e}")
            continue
        for r in rows:
            try:
                with index.tx() as db:
                    done = _recover_step(db, places, op_id, r, started)
                fixed += done
                if done and r["action"] in ("meta", "apart"):
                    index.dups_were_changed()
                if done and r["action"] == "meta":
                    _media_follow(index, op_id, r["seq"])
            except Exception as e:  # one file that can't be finished doesn't stop the rest, nor the next start
                with index.tx() as db:
                    _mark_skipped(db, r, f"couldn't be finished after the interruption: {e}")
        with index.tx() as db:
            db.execute("UPDATE ops SET state = 'interrupted', finished = ? WHERE id = ?", (_now(), op_id))
        notes.append(f"{op['summary']}: interrupted; {fixed} file(s) finished on recovery")
    return notes


def _absent(r) -> bool:
    """The step's file is somewhere that isn't there now (an unplugged drive, or another one in its place)."""
    src_folder = os.path.dirname(r["src"] or "")
    return r["away"] or (bool(src_folder) and not os.path.isdir(src_folder))


def _recover_step(db, places, op_id, r, started: bool) -> int:
    """One unfinished step of an interrupted operation, finished or marked skipped. 1 if finished."""
    src, dst, action = r["src"], r["dst"], r["action"]
    if dst:
        Path(_hidden(dst, op_id, r["seq"], "partial")).unlink(missing_ok=True)
    if action == "move":
        return _recover_move(db, places, op_id, r, started)
    if action == "copy":
        if os.path.lexists(dst) and os.path.lexists(src) and os.path.getsize(dst) == os.path.getsize(src):
            _mark_finished(db, places, r)
            return 1
    elif action == "trash":
        if dst and os.path.lexists(dst) and not os.path.lexists(src):
            _mark_finished(db, places, r)
            return 1
        if dst:
            trashcan.unreserve(dst)
    elif action == "restore" and os.path.lexists(dst) and not os.path.lexists(src):
        trashcan.unreserve(src)
        _mark_finished(db, places, r)
        return 1
    elif action == "meta":  # ExifTool replaces a file in one step: it holds either all or none
        if not os.path.lexists(src) and (to := _renamed_to(db, op_id, src)):
            _update_step(db, r, src=to, dst=to)
            src = to
        Path(metadata.exiftool_temp_file(src)).unlink(missing_ok=True)
        if os.path.lexists(src) and metadata.holds_values(src, json.loads(r["before"])["new"]):
            _mark_finished(db, places, r)
            return 1
    _mark_skipped(db, r, "interrupted before it was done")
    return 0


def _renamed_to(db, op_id: int, src: str) -> str | None:
    """Where this change moved a file, if it did."""
    r = db.execute(
        "SELECT dst FROM op_steps WHERE op_id = ? AND action = 'move' AND src = ? AND done = ?", (op_id, src, FINISHED)
    ).fetchone()
    return r[0] if r else None


def _media_follow(index: Index, op_id: int, seq: int) -> None:
    """A file with new details has a new fingerprint: its thumbnails and previews are the same pictures, so
    they're linked to its new name (else they'd be made again; a failure here only means that). A rotated
    photo's are turned copies."""
    dirs = getattr(index, "media_dirs", None)
    with index.lock:
        r = index.db.execute("SELECT after, before FROM op_steps WHERE op_id = ? AND seq = ?", (op_id, seq)).fetchone()
    fp = json.loads(r[0] or "{}").get("fp") if r else None
    turn = json.loads(r[1] or "{}").get("orientation") if r else None
    turns = metadata.quarter_turns(*turn) if turn else 0
    if not dirs or not fp:
        return
    from . import thumbs, views  # (views loads image decoders)

    thumbs_dir, views_dir = dirs
    pairs = [(thumbs.path(thumbs_dir, fp[0], s), thumbs.path(thumbs_dir, fp[1], s)) for s in thumbs.SIZES]
    pairs += [(views.screen_path(views_dir, fp[0], s), views.screen_path(views_dir, fp[1], s)) for s in views.SIZES]
    for old, new in pairs:
        if old.is_file() and not new.exists() and turns:
            with contextlib.suppress(OSError):
                _turned_copy(old, new, turns)
        elif old.is_file() and not new.exists():
            try:
                new.parent.mkdir(parents=True, exist_ok=True)
                os.link(old, new)
            except OSError:
                with contextlib.suppress(OSError):
                    shutil.copyfile(old, new)


def _turned_copy(old: Path, new: Path, turns: int) -> None:
    """A thumbnail or preview, turned clockwise a number of quarter turns, saved under the new name."""
    from PIL import Image

    with Image.open(old) as im:
        fmt = im.format
        out = im.rotate(-90 * turns, expand=True)
    new.parent.mkdir(parents=True, exist_ok=True)
    tmp = new.with_name(new.name + ".tmp")
    out.save(tmp, format=fmt, quality=90)
    os.replace(tmp, new)


def _second_phase_started(index, places, op_id) -> bool:
    """Had any of the operation's moved files reached its destination? (Then every file was already at its
    hidden name, and the moves are finished; if not, they're taken back, since files not yet moved may still hold
    the names wanted.) Also puts each staged file's row at its hidden name, for a crash that came between the
    two."""
    started = False
    with index.tx() as db:
        for r in _steps(db, "op_id = ? AND action = 'move'", (op_id,)):
            temp = _hidden(r["src"], op_id, r["seq"], "moving")
            if r["done"] == FINISHED or (r["done"] == UNDER_WAY and not os.path.lexists(temp)):
                started = True
            elif r["done"] == PLANNED and os.path.lexists(temp):
                _move_row(db, places.where(r["src"]), places.where(temp))
                _update_step(db, r, done=UNDER_WAY)
    return started


def _recover_move(db, places, op_id, r, started: bool) -> int:
    """Finish (or take back) one move a crash interrupted. Returns 1 if it ends up done."""
    src, dst = r["src"], r["dst"]
    temp = _hidden(src, op_id, r["seq"], "moving")
    if not os.path.lexists(temp):
        if r["done"] == UNDER_WAY and os.path.lexists(dst):  # it arrived; only the bookkeeping was left
            _mark_finished(db, places, r)
            return 1
        _move_row(db, places.where(temp), places.where(src))  # it was put back
        _mark_skipped(db, r, "interrupted before it started")
        return 0
    if os.path.lexists(dst) and filecmp.cmp(temp, dst, shallow=False):  # copied across drives, not yet removed
        os.unlink(temp)
        _mark_finished(db, places, r)
        return 1
    if not started and not os.path.lexists(src):  # no move had reached phase 2: put it back
        rename_noreplace(temp, src)
        _move_row(db, places.where(temp), places.where(src))
        _mark_skipped(db, r, "interrupted before it started")
        return 0
    dst = _free_destination(db, r, dst)
    move_file(temp, dst, _hidden(dst, op_id, r["seq"], "partial"))
    _mark_finished(db, places, r, dst)
    return 1


# --- undo and redo -------------------------------------------------------------------------------------


def inverse(index: Index, op_id: int) -> list[dict]:
    """The steps that take an operation's finished steps back, last first."""
    out = []
    with index.lock:
        rows = _steps(index.db, "op_id = ? AND done = ? ORDER BY seq DESC", (op_id, FINISHED))
    for r in rows:
        if r["away"]:  # (left as it is: said in the result, see _undo)
            continue
        if r["action"] == "move":
            out.append(("move", r["dst"], r["src"], None))
        elif r["action"] in ("copy", "restore"):
            out.append(("trash", r["dst"], None, None))
        elif r["action"] == "trash":
            before = json.loads(r["before"] or "{}")
            out.append(("restore", r["dst"], r["src"], {"snapshot": before.get("snapshot")}))
        elif r["action"] in ("people", "apart", "kept"):
            before = json.loads(r["before"])
            out.append((r["action"], None, None, {"old": before["new"], "new": before["old"]}))
        elif r["action"] == "meta":
            before = json.loads(r["before"])
            back = {"old": before["new"], "new": before["old"]}
            if "orientation" in before:
                back["orientation"] = before["orientation"][::-1]
            out.append(("meta", r["src"], r["src"], back))
    moves = plan_moves(
        [(s, d) for a, s, d, _ in out if a == "move"],  # (trash making room goes first)
        freed=[s for a, s, _, _ in out if a == "trash"],
    )
    # a place a move empties first (restores come after moves) is free for a restore
    vacated = {path_key(m["src"]) for m in moves} - {path_key(m["dst"]) for m in moves}
    others, taken = [], {}
    for a, s, d, before in out:
        if a in ("people", "apart", "kept"):
            others.append({"action": a, "src": None, "dst": None, "before": before})
        elif a == "meta":
            others.append({"action": "meta", "src": s, "dst": d, "before": before})
        elif a == "trash":
            others.append({"action": "trash", "src": s, "dst": None})
        elif a == "restore":
            folder = os.path.dirname(d)
            mine = taken.setdefault(folder, set())
            free = path_key(d) in vacated and os.path.basename(d) not in mine
            name = os.path.basename(d) if free else free_name(folder, os.path.basename(d), mine)
            taken[folder].add(name)
            others.append({"action": "restore", "src": s, "dst": os.path.join(folder, name), "before": before})
    return moves + others


# (one a crash stopped before it changed anything has nothing to take back)
_DID_SOMETHING = f"EXISTS (SELECT 1 FROM op_steps s WHERE s.op_id = ops.id AND s.done = {FINISHED})"


def can_undo(index: Index) -> dict | None:
    """The operation Undo would take back, or None."""
    with index.lock:
        r = index.db.execute(
            "SELECT id FROM ops WHERE state IN ('done', 'interrupted') AND kind != 'undo' "
            f"AND {_DID_SOMETHING} ORDER BY id DESC LIMIT 1"
        ).fetchone()
        return _op(index.db, r[0]) if r else None


def can_redo(index: Index) -> dict | None:
    """The undo that Redo would take back, or None. Doing anything new clears it."""
    with index.lock:
        newest = index.db.execute("SELECT MAX(id) FROM ops WHERE kind NOT IN ('undo', 'redo')").fetchone()[0] or 0
        r = index.db.execute(
            "SELECT id FROM ops WHERE kind = 'undo' AND state IN ('done', 'interrupted') AND id > ? "
            f"AND {_DID_SOMETHING} ORDER BY id DESC LIMIT 1",
            (newest,),
        ).fetchone()
        return _op(index.db, r[0]) if r else None


def _away(index: Index, op_id: int) -> list[tuple[str, str]]:
    """The finished steps Undo or Redo left as they are, their drive not connected."""
    with index.lock:
        rows = _steps(index.db, "op_id = ? AND done = ? ORDER BY seq", (op_id, FINISHED))
    return [(r["dst"] or r["src"], AWAY) for r in rows if r["away"]]


def undo(index: Index, progress=None) -> Result | None:
    op = can_undo(index)
    if op is None:
        return None
    result = run(index, "undo", f"Undo: {op['summary']}", inverse(index, op["id"]), progress, undoes=op["id"])
    result.skipped += _away(index, op["id"])
    with index.tx() as db:
        db.execute("UPDATE ops SET state = 'undone' WHERE id = ?", (op["id"],))
    return result


def redo(index: Index, progress=None) -> Result | None:
    u = can_redo(index)
    if u is None:
        return None
    with index.lock:
        original = _op(index.db, u["undoes"])
    summary = original["summary"] if original else "Redo"
    result = run(index, "redo", summary, inverse(index, u["id"]), progress, undoes=u["id"])
    result.skipped += _away(index, u["id"])
    with index.tx() as db:
        db.execute("UPDATE ops SET state = 'undone' WHERE id = ?", (u["id"],))
    return result
