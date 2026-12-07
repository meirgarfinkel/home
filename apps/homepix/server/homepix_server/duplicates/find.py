# SPDX-License-Identifier: AGPL-3.0-or-later
"""Finding duplicates, with the old homepix's rules and numbers (core/duplicates.py there), unchanged but for the
keeper (the owner: "keep original if better or equal quality").

- Exact: the same fingerprint (size, start and end), confirmed by a hash of the whole file; photos and videos.
- Near: photos whose perceptual hash differs in at most NEAR_BITS of 64 bits and that the search model sees as
  nearly the same picture (NEAR_LOOK), unless they're two shots: both have a real date and they're up to
  BURST_WINDOW apart, or they're the same size in pixels with file sizes less than 1.5x apart. A raw file (DNG)
  is only ever an exact copy: the JPEG beside it is the same shot, kept on purpose.
- The keeper: the most pixels; then the camera's own format (RAW, then HEIC, then JPEG, then the rest); then the
  bigger file; then a name already organized; then the shorter path. The owner can choose another (remembered
  until the group changes), skip a group for now, or say it isn't one (dup_apart, by fingerprint).
- No chains: each file is a copy of the best-ranked file it matches (the same bytes first, then the closest look),
  so two shots of a burst that each match the other's smaller copy stay apart.

Nothing is changed here; plan.py works out what Move all does."""

import datetime as dt
import hashlib
import os
import threading
from dataclasses import dataclass

import numpy as np

from .. import drives
from ..db import Index, group_key
from ..media import dates

NEAR_BITS = 4
NEAR_LOOK = 0.95
BURST_WINDOW = 3600  # seconds
RAW = (".dng",)
FORMAT_RANK = {".dng": 0, ".heic": 1, ".heif": 1, ".jpg": 2, ".jpeg": 2}  # the rest: 3
BLOCK = 1024  # hashes compared at a time
NOT_REAL = (None, "file-modified", "placeholder")  # dates that can't tell two shots apart


@dataclass
class Copy:
    id: int
    library_id: int
    fingerprint: str
    rel_path: str
    path: str  # where the file is now
    kind: str
    size: int
    width: int | None
    height: int | None
    taken: str | None
    taken_source: str | None

    @property
    def pixels(self) -> int:
        return (self.width or 0) * (self.height or 0)

    @property
    def real_date(self) -> dt.datetime | None:
        if self.taken is None or self.taken_source in NOT_REAL:
            return None
        return dt.datetime.fromisoformat(self.taken)


@dataclass
class Group:
    key: str
    how: str  # "exact" (the same bytes) or "near" (looks the same)
    copies: list[Copy]  # the keeper first
    skipped: bool = False

    @property
    def keeper(self) -> Copy:
        return self.copies[0]

    @property
    def extras(self) -> list[Copy]:
        return self.copies[1:]


def keeper_order(c: Copy) -> tuple:
    ext = os.path.splitext(c.rel_path)[1].lower()
    organized = bool(dates.ORGANIZED.match(os.path.splitext(os.path.basename(c.rel_path))[0]))
    return (-c.pixels, FORMAT_RANK.get(ext, 3), -(c.size or 0), not organized, len(c.rel_path), c.rel_path)


def two_shots(a: Copy, b: Copy) -> bool:
    """Two different shots (a burst, a series), however alike they look."""
    ta, tb = a.real_date, b.real_date
    if ta is not None and tb is not None and 0 < abs((ta - tb).total_seconds()) <= BURST_WINDOW:
        return True
    same_size = a.width and (a.width, a.height) == (b.width, b.height)
    sizes = sorted([a.size or 1, b.size or 1])
    return bool(same_size) and sizes[1] / sizes[0] < 1.5


def _is_raw(c: Copy) -> bool:
    return os.path.splitext(c.rel_path)[1].lower() in RAW


def _candidates(index: Index) -> tuple[list[Copy], dict[int, int]]:
    """Readable items not left out, in libraries whose drives are here; and {item id: perceptual hash}."""
    roots = {}
    for lib in index.libraries():
        root = drives.locate(lib.drive_id, lib.rel_root)
        if root is not None:
            roots[lib.id] = root
    with index.lock:
        rows = index.db.execute(
            "SELECT id, library_id, fingerprint, rel_path, kind, size, width, height, taken, taken_source, phash "
            "FROM items WHERE error IS NULL AND hidden = 0"
        ).fetchall()
    copies, hashes = [], {}
    for i, lib, fp, rel, kind, size, w, h, taken, source, ph in rows:
        if lib not in roots:
            continue
        copies.append(Copy(i, lib, fp, rel, str(roots[lib].joinpath(*rel.split("/"))), kind, size, w, h, taken, source))
        if ph is not None:
            hashes[i] = ph
    return copies, hashes


def _sha256(index: Index, c: Copy) -> str | None:
    def compute() -> str:
        d = hashlib.sha256()
        with open(c.path, "rb") as f:
            while chunk := f.read(1 << 20):
                d.update(chunk)
        return d.hexdigest()

    try:
        return index.item_sha256(c.id, compute)
    except OSError:
        return None


def _exact_pairs(index: Index, copies: list[Copy]) -> list[tuple[int, int]]:
    by_fp: dict[str, list[Copy]] = {}
    for c in copies:
        by_fp.setdefault(c.fingerprint, []).append(c)
    pairs = []
    for same in by_fp.values():
        if len(same) < 2:
            continue
        by_sha: dict[str, list[int]] = {}
        for c in same:
            sha = _sha256(index, c)
            if sha is not None:
                by_sha.setdefault(sha, []).append(c.id)
        for ids in by_sha.values():
            pairs += [(ids[0], i) for i in ids[1:]]
    return pairs


# Two 64-bit hashes at most NEAR_BITS apart agree exactly on at least one of NEAR_BITS + 1 chunks of their bits
# (pigeonhole): only hashes sharing a chunk are compared, which finds exactly the pairs comparing all would.
CHUNKS = [(s, 13) for s in range(0, 52, 13)] + [(52, 12)]


def _close_hashes(h: np.ndarray) -> np.ndarray:
    """(k, 3) of [i, j, bits apart], i < j, for every pair of hashes at most NEAR_BITS apart."""
    found = []
    for shift, width in CHUNKS:
        part = (h >> np.uint64(shift)) & np.uint64((1 << width) - 1)
        order = np.argsort(part, kind="stable")
        bounds = np.flatnonzero(np.diff(part[order])) + 1
        for bucket in np.split(order, bounds):
            if len(bucket) < 2:
                continue
            for i in range(0, len(bucket), BLOCK):  # (a huge bucket in blocks)
                rows = bucket[i : i + BLOCK]
                d = np.bitwise_count(h[rows, None] ^ h[None, bucket])
                a, b = np.nonzero(d <= NEAR_BITS)
                x, y = rows[a], bucket[b]
                keep = x < y
                found.append(np.stack([x[keep], y[keep], d[a, b][keep].astype(np.int64)], axis=1))
    if not found:
        return np.zeros((0, 3), np.int64)
    return np.unique(np.concatenate(found), axis=0)


def _near_pairs(index: Index, copies: list[Copy], hashes: dict[int, int]) -> list[tuple[int, int, int, float]]:
    """[(id, id, bits apart, how alike to the search model)] of photos that look the same."""
    fps, mat = index.vectors()
    row_of = {fp: n for n, fp in enumerate(fps)}
    photos = [
        c
        for c in copies
        if c.kind in ("photo", "live") and c.id in hashes and c.fingerprint in row_of and not _is_raw(c)
    ]
    if len(photos) < 2:
        return []
    h = np.array([hashes[c.id] for c in photos], np.int64).view(np.uint64)
    close = _close_hashes(h)
    if not len(close):
        return []
    look = mat[[row_of[c.fingerprint] for c in photos]].astype(np.float32)
    a, b, bits = close[:, 0], close[:, 1], close[:, 2]
    alike = np.einsum("ij,ij->i", look[a], look[b])
    ok = alike >= NEAR_LOOK
    return [
        (photos[x].id, photos[y].id, int(dist), float(sim))
        for x, y, dist, sim in zip(a[ok], b[ok], bits[ok], alike[ok], strict=True)
        if not two_shots(photos[x], photos[y])
    ]


def find(index: Index) -> list[Group]:
    """The groups of duplicates, newest first (by the keeper chosen for the owner), skipped ones last."""
    copies, hashes = _candidates(index)
    by_id = {c.id: c for c in copies}
    apart = index.apart_pairs()

    def kept_apart(a: int, b: int) -> bool:
        return tuple(sorted((by_id[a].fingerprint, by_id[b].fingerprint))) in apart

    exact = [(a, b, -1, 1.0) for a, b in _exact_pairs(index, copies) if not kept_apart(a, b)]
    near = [p for p in _near_pairs(index, copies, hashes) if not kept_apart(p[0], p[1])]
    ranked = sorted({x for p in exact + near for x in p[:2]}, key=lambda i: keeper_order(by_id[i]))
    rank = {i: n for n, i in enumerate(ranked)}
    best: dict[int, tuple] = {}
    for a, b, dist, sim in exact + near:
        lo, hi = (a, b) if rank[a] > rank[b] else (b, a)  # lo is the copy: ranked below hi
        key = (dist, -sim, rank[hi])
        if lo not in best or key < best[lo][0]:
            best[lo] = (key, hi)
    keeper_of: dict[int, int] = {}
    for i in ranked:  # best first, so a file's keeper is settled before it
        if i in best:
            up = best[i][1]
            keeper_of[i] = keeper_of.get(up, up)
    members: dict[int, list[int]] = {}
    for i, k in keeper_of.items():
        members.setdefault(k, [k]).append(i)
    choices = index.choices()
    groups = []
    for ids in members.values():
        group = [by_id[i] for i in ids]
        how = "exact" if all(best[i][0][0] == -1 for i in ids[1:]) else "near"
        key = group_key([c.fingerprint for c in group])
        keep, skipped = choices.get(key, (None, False))
        if keep is not None and keep in ids:
            group.sort(key=lambda c: c.id != keep)
        groups.append((by_id[ids[0]].taken or "", Group(key, how, group, skipped)))
    groups.sort(key=lambda g: g[0], reverse=True)
    groups.sort(key=lambda g: g[1].skipped)  # (stable: newest first within each)
    return [g for _, g in groups]


class Finder:
    """The groups, worked out again only when something they depend on has changed."""

    def __init__(self, index: Index):
        self.index = index
        self._groups: list[Group] | None = None
        self._version = -1
        self._lock = threading.Lock()  # (asked from requests and from the changes' thread)

    def groups(self) -> list[Group]:
        with self._lock:
            version = self.index.dups_changed()
            if self._groups is None or version != self._version:
                self._groups = find(self.index)
                self._version = version
            return self._groups

    def unchecked(self) -> int:
        return self.index.unhashed_count()
