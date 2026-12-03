# SPDX-License-Identifier: AGPL-3.0-or-later
"""What's new in an import's Comes from folder, and what to do with it (PIX-9.4–9.7). Ported from the old
homepix's autoimport.py; nothing here changes a file: check() only plans the steps, which importer.py hands to
fileops as one change.

- A file is taken once it has been still for SETTLE seconds (half-copied ones wait); hidden files and sync apps'
  part-files are never taken.
- What each import has dealt with is remembered (import_seen): by its place in Comes from, so it isn't read again
  while it stays there, and by content, so it isn't imported again (not after it's deleted from the library, and
  not when an undone import's files are still there: those weren't wanted).
- Content already in the library isn't imported again: the quick fingerprint finds candidates, the full SHA-256
  (kept with the item once worked out) confirms. With "Empty that folder after importing" it goes to the Trash.
- A file that comes back changed to the place an imported photo came from is a new version of that photo only
  when it's the same picture (turned) or has the same date taken (edited); otherwise it's a new photo.
- Names never overwrite (_1, _2); a Live Photo's photo and movie keep one stem; sidecars travel along.
"""

import datetime as dt
import fnmatch
import hashlib
import os
import time
from dataclasses import dataclass, field, replace
from pathlib import Path

from PIL import Image

from . import fileops, imports
from .db import ImportRow, Index
from .media import dates
from .media.fingerprint import quick_hash
from .media.scan import MEDIA_EXTS
from .media.video import VIDEO_EXTS, video_meta
from .safefs import path_key

SETTLE = 120  # seconds a file must have been still before it's taken
PART_FILES = ("*.part", "*.partial", "*.tmp", "*.crdownload", "~$*")  # sync apps' files still arriving
UNSORTED = "Unsorted"  # tidy: where a file with no real date goes
OLD_UNDONE = -1  # import_seen.op_id of what the old homepix imported and then undone (not wanted)
_CLOUD_ONLY = 0x1000 | 0x40000 | 0x400000  # Windows: offline, recall on open, recall on data access


# --- finding what's ready --------------------------------------------------------------------------------


def _arriving(name: str) -> bool:
    return name.startswith(".") or any(fnmatch.fnmatch(name.lower(), p) for p in PART_FILES)


def settled(
    folder: Path, now: float, should_stop=lambda: False, settle: float | None = None
) -> list[tuple[Path, os.stat_result]]:
    """The photos and videos in a Comes from folder (and its folders) ready to be taken: not hidden, not still
    arriving, not a cloud-only placeholder, and still for SETTLE seconds (settle: 0 for a phone's folder, where a
    file only appears once it's whole). Only lists; no file is read."""
    settle = SETTLE if settle is None else settle
    out = []
    for dirpath, dirnames, filenames in os.walk(folder):
        if should_stop():
            break
        dirnames[:] = sorted(d for d in dirnames if not d.startswith("."))
        for name in sorted(filenames):
            if _arriving(name) or os.path.splitext(name)[1].lower() not in MEDIA_EXTS:
                continue
            p = Path(dirpath) / name
            try:
                st = p.stat()
            except OSError:
                continue
            # (a sync app gives a file its old time when it's done; its change time says when that was. A time
            # later than now, from a camera with its clock wrong, is left out: it would hold the file back)
            last = max((t for t in (st.st_mtime, st.st_ctime) if t <= now), default=now)
            if getattr(st, "st_file_attributes", 0) & _CLOUD_ONLY or now - last < settle:
                continue
            out.append((p, st))
    return out


def _settle(row: ImportRow) -> float | None:
    return 0 if row.phone else None


def looks(rows: list[ImportRow], now: float) -> tuple:
    """What a check would find, in short (each ready file by name, size and time): when it's the same as last
    time, there's nothing new. Only lists the folders."""
    out = []
    for r in rows:
        folder = imports.comes_from(r)
        if folder is not None:
            out += [(r.id, str(p), st.st_size, st.st_mtime) for p, st in settled(folder, now, settle=_settle(r))]
    return tuple(out)


_hashes: dict[tuple, str] = {}  # (path, size, time) -> its SHA-256: files waiting for review aren't read again


def sha256_of(path, st=None) -> str:
    key = (str(path), st.st_size, st.st_mtime) if st is not None else None
    if key in _hashes:
        return _hashes[key]
    d = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(1 << 20):
            d.update(chunk)
    if key is not None:
        if len(_hashes) > 50_000:
            _hashes.clear()
        _hashes[key] = d.hexdigest()
    return d.hexdigest()


# --- the plan ----------------------------------------------------------------------------------------------


@dataclass
class Incoming:
    path: Path
    rel: str  # its place in Comes from ('/' separators)
    size: int
    mtime: float
    sha256: str
    op_id: int | None = None  # one left alone: the undone import it was part of


@dataclass
class Batch:
    """What checking an import found, and the steps to deal with it."""

    row: ImportRow
    imports: list[tuple[Incoming, str]] = field(default_factory=list)  # (file, where it goes)
    updates: list[tuple[Incoming, str]] = field(default_factory=list)  # (new version, the photo it replaces)
    already: list[Incoming] = field(default_factory=list)  # content already in the library
    unwanted: list[Incoming] = field(default_factory=list)  # part of an undone import: left alone
    cant: list[tuple[str, str]] = field(default_factory=list)  # (path, why) couldn't be read
    steps: list[dict] = field(default_factory=list)

    def counts(self) -> tuple[int, int]:
        """(photos, videos) to import."""
        videos = sum(1 for f, _ in self.imports if f.path.suffix.lower() in VIDEO_EXTS)
        return len(self.imports) - videos, videos

    def as_found(self) -> "Batch":
        """The same, leaving out files changed (or gone) since they were found: they're looked at again next
        time, so what's remembered is always what was imported."""
        b = replace(
            self,
            imports=[(f, d) for f, d in self.imports if _unchanged(f)],
            updates=[(f, d) for f, d in self.updates if _unchanged(f)],
            already=[f for f in self.already if _unchanged(f)],
        )
        b.steps = _steps(b)
        return b

    def without(self, paths) -> "Batch":
        """The same, leaving out some files to import (unticked in Review): left where they are, offered again."""
        out = {path_key(p) for p in paths}
        b = replace(self, imports=[(f, d) for f, d in self.imports if path_key(f.path) not in out])
        b.steps = _steps(b)
        return b


def _history(index: Index, sha: str):
    """This content's past: None (never seen), "dealt" (imported, cleared or left before), or ("unwanted",
    op_id) when every import of it was undone."""
    with index.lock:
        rows = index.db.execute(
            "SELECT s.op_id, o.state FROM import_seen s LEFT JOIN ops o ON o.id = s.op_id WHERE s.sha256 = ?", (sha,)
        ).fetchall()
    if not rows:
        return None
    undone = [op for op, state in rows if state == "undone" or op == OLD_UNDONE]
    return ("unwanted", undone[0]) if len(undone) == len(rows) else "dealt"


def _in_library(index: Index, places: fileops.Places, fingerprint: str, size: int, sha: str) -> bool:
    """Is this content in the library already (a visible item, not counting left-out folders, where an import's
    own Comes from may be)?"""
    with index.lock:
        rows = index.db.execute(
            "SELECT id, library_id, rel_path FROM items WHERE fingerprint = ? AND size = ? AND error IS NULL "
            "AND hidden = 0",
            (fingerprint, size),
        ).fetchall()
    for item_id, lib_id, rel in rows:
        where = places.path_of(lib_id, rel)
        if where is None:
            continue
        try:
            if index.item_sha256(item_id, lambda w=where: sha256_of(w)) == sha:
                return True
        except OSError:
            continue
    return False


def _came_in_as(index: Index, places, row: ImportRow, rel: str) -> str | None:
    """Where the photo that came in from this place in Comes from is now, if it's still in the library."""
    with index.lock:
        r = index.db.execute(
            "SELECT item_id FROM import_seen WHERE import_id = ? AND rel_path = ? AND item_id IS NOT NULL",
            (row.id, rel),
        ).fetchone()
    item = index.item(r[0]) if r else None
    where = places.path_of(item.library_id, item.rel_path) if item else None
    return where if where and os.path.isfile(where) else None


def check(index: Index, row: ImportRow, now: float | None = None, should_stop=lambda: False) -> Batch:
    """What's new in an import's Comes from folder, and what to do with it (nothing is done here)."""
    batch, shas = Batch(row), set()
    folder = imports.comes_from(row)
    if folder is None:
        return batch
    places = fileops.Places(index)
    with index.lock:
        seen = {
            r[0]: (r[1], r[2])
            for r in index.db.execute("SELECT rel_path, size, mtime FROM import_seen WHERE import_id = ?", (row.id,))
        }
    for path, st in settled(folder, time.time() if now is None else now, should_stop, _settle(row)):
        if should_stop():
            break
        rel = path.relative_to(folder).as_posix()
        if rel in seen and seen[rel][0] == st.st_size and abs((seen[rel][1] or 0) - st.st_mtime) < 1e-3:
            continue  # this very file was dealt with before
        try:
            sha = sha256_of(path, st)
        except OSError as e:
            batch.cant.append((str(path), e.strerror or str(e)))
            continue
        f = Incoming(path, rel, st.st_size, st.st_mtime, sha)
        past = _history(index, sha)
        if isinstance(past, tuple):
            f.op_id = past[1]
            batch.unwanted.append(f)
        elif (
            past == "dealt" or sha in shas or _in_library(index, places, quick_hash(path, st.st_size), st.st_size, sha)
        ):
            batch.already.append(f)
        elif rel in seen and (prev := _came_in_as(index, places, row, rel)) and _same_photo(path, Path(prev)):
            shas.add(sha)
            batch.updates.append((f, prev))
        else:
            shas.add(sha)
            batch.imports.append((f, ""))
    batch.imports = _destinations(index, row, [f for f, _ in batch.imports])
    batch.steps = _steps(batch)
    return batch


def _taken(path: Path, mtime: float) -> dt.datetime | None:
    """When it was taken, or None when there's no real date (only when the file last changed)."""
    kind = "video" if path.suffix.lower() in VIDEO_EXTS else "photo"
    try:
        taken, source, _ = dates.quick_file_date(path, kind, mtime)
    except Exception:  # noqa: BLE001  (a file that can't be read has no date)
        return None
    return None if source in ("file-modified", "placeholder") else dt.datetime.fromisoformat(taken)


def _numbered_base(stem: str) -> str:
    """The date part of an organized name (its _1 dropped), so another number goes after the date."""
    return stem[:19] if dates.ORGANIZED.match(stem) else stem


def _destinations(index: Index, row: ImportRow, files: list[Incoming]) -> list[tuple[Incoming, str]]:
    """Where each file goes. A photo and a video with the same name in the same folder (a Live Photo) go
    together under one name; a name that's taken gets _1, _2 ... for both."""
    root = imports.goes_into(index, row)
    if root is None:
        return []
    groups: dict[tuple, list[Incoming]] = {}
    for f in files:
        stem, ext = f.path.stem, f.path.suffix
        n = 0  # IMG_1.jpg beside img_1.JPG: each its own group
        while any(
            m.path.suffix.lower() == ext.lower() for m in groups.get((path_key(f.path.parent), stem.lower(), n), [])
        ):
            n += 1
        groups.setdefault((path_key(f.path.parent), stem.lower(), n), []).append(f)
    planned, out = set(), []
    for members in groups.values():
        members.sort(key=lambda f: f.path.suffix.lower() in VIDEO_EXTS)  # the photo leads
        lead = members[0]
        if row.tidy:
            taken = _taken(lead.path, lead.mtime)
            folder = root / (str(taken.year) if taken else UNSORTED)
            base = taken.strftime(dates.FORMAT) if taken else lead.path.stem
            exts = [f.path.suffix.lower() for f in members]
        else:
            folder, base, exts = root, lead.path.stem, [f.path.suffix for f in members]
        n = 0
        while True:
            stem = base if n == 0 else f"{_numbered_base(base)}_{n}"
            targets = [str(folder / (stem + e)) for e in exts]
            keys = [path_key(t) for t in targets]
            if len(set(keys)) == len(keys) and all(
                k not in planned and not os.path.lexists(t) for k, t in zip(keys, targets, strict=True)
            ):
                break
            n += 1
        planned.update(keys)
        out += list(zip(members, targets, strict=True))
    return out


def _steps(batch: Batch) -> list[dict]:
    """The batch's steps. Each one for a file from Comes from carries what's remembered of it once it's done
    (`before.seen`), so what finished is remembered from the journal, even after a crash."""
    action = "move" if batch.row.empty_after else "copy"

    def step(act, f, dst):
        seen = {"import": batch.row.id, "rel": f.rel, "size": f.size, "mtime": f.mtime, "sha256": f.sha256}
        return {"action": act, "src": str(f.path), "dst": dst, "before": {"seen": seen}}

    steps = []
    for f, prev in batch.updates:  # the old version goes to the Trash first, making room
        steps += [{"action": "trash", "src": prev, "dst": None}, step(action, f, prev)]
    steps += [step(action, f, dst) for f, dst in batch.imports]
    if batch.row.empty_after:
        steps += [step("trash", f, None) for f in batch.already]
    return fileops.with_sidecars(steps)


def _unchanged(f: Incoming) -> bool:
    try:
        st = os.stat(f.path)
    except OSError:
        return False
    return st.st_size == f.size and abs(st.st_mtime - f.mtime) < 1e-3


def summary(batches: list[Batch]) -> str:
    """What the ☰ status and Undo call a check's imports: "Imported 37 photos from Meir's phone", "Imported 40
    photos and 2 videos from A and B"."""
    photos = videos = already = updated = 0
    names = []
    for b in batches:
        p, v = b.counts()
        photos, videos, already, updated = photos + p, videos + v, already + len(b.already), updated + len(b.updates)
        if p or v or b.updates or (b.already and b.row.empty_after):
            names.append(b.row.name)
    what = " and ".join(f"{n:,} {w}{'s' if n != 1 else ''}" for n, w in ((photos, "photo"), (videos, "video")) if n)
    where = " and ".join(names) if len(names) < 3 else f"{len(names)} imports"
    if what and updated:
        return f"Imported {what} and updated {updated:,} from {where}"
    if updated:
        return f"Updated {updated:,} {'photo' if updated == 1 else 'photos'} from {where}"
    if not what:
        return f"Cleared {already:,} already imported from {where}"
    return f"Imported {what} from {where}"


# --- is it the same photo? ---------------------------------------------------------------------------------


def _picture(path: Path):
    """A photo's orientation and a digest of its pixels as stored (before turning); None if it can't be read."""
    try:
        with Image.open(path) as im:
            return im.getexif().get(0x0112, 1), hashlib.sha256(im.tobytes()).hexdigest()
    except Exception:  # noqa: BLE001
        return None


def _shot_at(path: Path):
    """When a photo or video says it was taken (EXIF, or a video's own clock), or None."""
    if path.suffix.lower() in VIDEO_EXTS:
        try:
            return video_meta(path)["clock"]
        except Exception:  # noqa: BLE001
            return None
    real = [d for d, _ in dates._photo_found(path) if d is not None and not dates.is_placeholder(d)]
    return real[0] if real else None


def _same_photo(new: Path, old: Path) -> bool:
    """Is new a changed version of old (turned: the same pixels; edited: the same date taken)? Otherwise it's
    another photo that came to a reused name (a camera's counter after its card was formatted)."""
    a, b = _picture(new), _picture(old)
    if a is not None and b is not None and a[1] == b[1]:
        return True
    when = _shot_at(new)
    return when is not None and when == _shot_at(old)
