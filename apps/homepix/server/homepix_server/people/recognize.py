# SPDX-License-Identifier: AGPL-3.0-or-later
# Adapted from homepix's core/people.py (GPL-3.0, same author): recognizing, unchanged in its rules; faces are
# kept by fingerprint here, so "once per photo" is once per fingerprint.
"""Recognizing: unnamed faces that clearly match someone named become them. What's needed is read from the
index in one go, worked out without holding it, and written in one short transaction (only to faces still
unnamed and not locked, so a naming meanwhile wins)."""

import numpy as np

from ..db import Index
from .rules import (
    ASSIGN_MARGIN,
    ASSIGN_MIN_PX,
    ASSIGN_SIM,
    NOT_THEM_OTHERS,
    RECOGNIZE_K,
    SMALL_ASSIGN_MARGIN,
    SMALL_ASSIGN_SIM,
    unit_vectors,
)


class Stopped(Exception):
    """should_stop() said to stop partway."""


COLUMNS = ("id", "fingerprint", "x", "y", "w", "h", "score", "emb", "person_id", "locked", "not_person", "px")


def from_blob(b: bytes) -> np.ndarray:
    return np.frombuffer(b, dtype=np.float16).astype(np.float32)


def load_faces(db, where="1=1", params=(), should_stop=lambda: False):
    """(rows as dicts, their face prints as unit vectors). The caller holds the index's lock. Raises Stopped
    if should_stop() says to (checked every few thousand faces)."""
    cur = db.execute(f"SELECT {', '.join('f.' + c for c in COLUMNS)} FROM faces f WHERE {where}", params)
    rows = []
    while batch := cur.fetchmany(4000):
        if should_stop():
            raise Stopped
        rows += [dict(zip(COLUMNS, r, strict=True)) for r in batch]
    embs = np.stack([from_blob(r["emb"]) for r in rows]) if rows else np.zeros((0, 128), np.float32)
    return rows, unit_vectors(embs)


PAGE = 4000  # faces read at a time, letting go of the index between pages (the timeline stays quick)


def load_faces_paged(index: Index, where="1=1", params=(), should_stop=lambda: False):
    """load_faces, a page at a time, holding the index's lock only while each page is read."""
    rows, last = [], 0
    while True:
        if should_stop():
            raise Stopped
        with index.lock:
            page = index.db.execute(
                f"SELECT {', '.join('f.' + c for c in COLUMNS)} FROM faces f WHERE ({where}) AND f.id > ? "
                "ORDER BY f.id LIMIT ?",
                (*params, last, PAGE),
            ).fetchall()
        if not page:
            break
        rows += [dict(zip(COLUMNS, r, strict=True)) for r in page]
        last = page[-1][0]
    embs = np.stack([from_blob(r["emb"]) for r in rows]) if rows else np.zeros((0, 128), np.float32)
    return rows, unit_vectors(embs)


REFERENCES = "f.person_id IS NOT NULL AND f.locked = 1 AND f.hidden = 0"
UNNAMED = "f.person_id IS NULL AND f.locked = 0 AND f.hidden = 0"


def _over(row: dict, v) -> dict:
    """A face as a change (naming.py's [person, locked, hidden, (not person)]) would leave it."""
    out = {**row, "person_id": v[0], "locked": v[1], "hidden": v[2]}
    if len(v) > 3:
        out["not_person"] = v[3]
    return out


def _with_overlay(index: Index, where: str, keep, overlay, should_stop):
    """The faces meeting `where` once the change in `overlay` ({"faces": {id: [...]}}) is laid over them: read
    as they are (a page at a time), the overlaid ones read too, changed in memory and checked with keep. Nothing
    is written: a change is worked out without holding the index, and never with a rollback on its connection
    (other threads write through it)."""
    changed = {int(k): v for k, v in ((overlay or {}).get("faces") or {}).items()}
    rows, embs = load_faces_paged(index, where, (), should_stop)
    if not changed:
        return rows, embs
    extra_ids = sorted(set(changed) - {r["id"] for r in rows})
    extra, extra_embs = [], []
    for start in range(0, len(extra_ids), 500):
        part = extra_ids[start : start + 500]
        with index.lock:
            found = index.db.execute(
                f"SELECT {', '.join(COLUMNS)} FROM faces WHERE id IN ({', '.join('?' * len(part))})", part
            ).fetchall()
        extra += [dict(zip(COLUMNS, r, strict=True)) for r in found]
    if extra:
        extra_embs = unit_vectors(np.stack([from_blob(r["emb"]) for r in extra]))
    every = [_over(r, changed[r["id"]]) if r["id"] in changed else r for r in rows + extra]
    all_embs = np.vstack([embs, extra_embs]) if len(extra) else embs
    chosen = [i for i, r in enumerate(every) if keep(r)]
    return [every[i] for i in chosen], (all_embs[chosen] if chosen else np.zeros((0, 128), np.float32))


def _is_reference(r) -> bool:
    return r["person_id"] is not None and r["locked"] == 1 and not r.get("hidden")


def _is_unnamed(r) -> bool:
    return r["person_id"] is None and not r["locked"] and not r.get("hidden")


def reference_faces(db):
    """The faces someone named (not those recognized by themselves): what recognizing compares with, so a wrong
    match is never a reason for more. Their people ids and prints."""
    rows, embs = load_faces(db, REFERENCES)
    return np.array([r["person_id"] for r in rows], dtype=np.int64), embs


def likeness_to(embs, owners, refs, people, should_stop=lambda: False):
    """How alike each face is to each of people: on average, to the RECOGNIZE_K most like it of the faces they
    were named on. A faces × people array."""
    sims = np.empty((len(embs), len(people)), np.float32)
    order = np.argsort(owners, kind="stable")  # each person's named faces side by side: one slice each
    owners, refs = owners[order], refs[order]
    spans = [(np.searchsorted(owners, p, "left"), np.searchsorted(owners, p, "right")) for p in people]
    for start in range(0, len(embs), 2048):  # (a block at a time: faces × named faces can be big)
        if should_stop():
            raise Stopped
        block = embs[start : start + 2048] @ refs.T
        for j, (a, b) in enumerate(spans):
            k = min(RECOGNIZE_K, b - a)
            sims[start : start + 2048, j] = -np.partition(-block[:, a:b], k - 1, axis=1)[:, :k].mean(axis=1)
    return sims


def _train_classifier(pos, *negs, l2=1e-3, steps=15):
    """A line between face prints that are someone (pos) and ones that aren't (negs, sets that each weigh the
    same, and all of them as much as pos): logistic regression by Newton's method. (w, b): e @ w + b > 0 is pos."""
    negs = [n for n in negs if len(n)]
    neg = np.vstack(negs)
    x = np.hstack([np.vstack([pos, neg]), np.ones((len(pos) + len(neg), 1), np.float32)]).astype(np.float64)
    y = np.r_[np.ones(len(pos)), np.zeros(len(neg))]
    weight = np.r_[np.full(len(pos), 0.5 / len(pos)), *(np.full(len(n), 0.5 / len(negs) / len(n)) for n in negs)]
    ridge = l2 * np.eye(x.shape[1])
    ridge[-1, -1] = 0  # (not the bias)
    w = np.zeros(x.shape[1])
    for _ in range(steps):
        p = 1 / (1 + np.exp(-np.clip(x @ w, -30, 30)))
        grad = x.T @ (weight * (p - y)) + ridge @ w
        hess = (x * (weight * p * (1 - p))[:, None]).T @ x + ridge
        w -= np.linalg.solve(hess, grad)
    return w[:-1].astype(np.float32), np.float32(w[-1])


_models: dict = {}  # (index, person id) -> (what it learned from, model): learned again only when that changes


def not_them_model(key, pid, nots, owners, refs):
    """What someone's "Not them" marks taught (nots: those faces' prints): a line between the faces they were
    named on and the faces they aren't (those marks, and the other people's named faces most like them). None
    until there's a mark."""
    pos = refs[owners == pid]
    if not len(nots) or len(pos) < 2:
        return None
    others = refs[owners != pid]
    if len(others):
        likeness = others @ unit_vectors(pos.mean(axis=0))
        others = others[np.argsort(-likeness)[:NOT_THEM_OTHERS]]
    learned = (len(pos), pos.sum(axis=0).tobytes(), nots.sum(axis=0).tobytes(), len(nots), len(others))
    if (key, pid) not in _models or _models[(key, pid)][0] != learned:
        _models[(key, pid)] = (learned, _train_classifier(pos, nots, others))
    return _models[(key, pid)][1]


def _marks_and_taken(index: Index, overlay):
    """Every "Not them" mark (person, print), and every (fingerprint, person) named, with overlay laid over."""
    changed = {int(k): v for k, v in ((overlay or {}).get("faces") or {}).items()}
    with index.lock:
        marked = index.db.execute(
            "SELECT id, not_person, emb FROM faces WHERE not_person IS NOT NULL ORDER BY id"
        ).fetchall()
        named = index.db.execute("SELECT id, fingerprint, person_id FROM faces WHERE person_id IS NOT NULL").fetchall()
        ids = sorted(changed)
        more = []
        for start in range(0, len(ids), 500):
            part = ids[start : start + 500]
            more += index.db.execute(
                f"SELECT id, fingerprint, emb FROM faces WHERE id IN ({', '.join('?' * len(part))})", part
            ).fetchall()
    if not changed:
        return [(p, e) for _, p, e in marked], {(fp, p) for _, fp, p in named}
    marks_ = {i: (p, e) for i, p, e in marked}
    taken = {i: (fp, p) for i, fp, p in named}
    for i, fp, emb in more:
        v = changed[i]
        taken.pop(i, None)
        if v[0] is not None:
            taken[i] = (fp, v[0])
        if len(v) > 3:
            marks_.pop(i, None)
            if v[3] is not None:
                marks_[i] = (v[3], emb)
    return [marks_[i] for i in sorted(marks_)], set(taken.values())


def doubtful(index: Index, pid: int, overlay: dict | None = None) -> list[int]:
    """The faces recognized as someone (not named by hand) that their "Not them" marks say aren't them (with
    overlay, a change not made yet, laid over)."""
    named, refs = _with_overlay(index, REFERENCES, _is_reference, overlay, lambda: False)
    owners = np.array([r["person_id"] for r in named], dtype=np.int64)
    marked, _ = _marks_and_taken(index, overlay)
    mine = [from_blob(e) for p, e in marked if p == pid]
    nots = unit_vectors(np.stack(mine)) if mine else np.zeros((0, 128), np.float32)
    model = not_them_model(id(index), pid, nots, owners, refs)
    if model is None:
        return []
    rows, embs = _with_overlay(
        index,
        f"f.person_id = {int(pid)} AND f.locked = 0",
        lambda r: r["person_id"] == pid and not r["locked"],
        overlay,
        lambda: False,
    )
    return [r["id"] for r, s in zip(rows, embs @ model[0] + model[1], strict=True) if s < 0]


def marks(db, pid) -> np.ndarray:
    """The prints of the faces marked "Not them" for someone. The caller holds the index's lock."""
    rows = db.execute("SELECT emb FROM faces WHERE not_person = ? ORDER BY id", (pid,)).fetchall()
    return unit_vectors(np.stack([from_blob(r[0]) for r in rows])) if rows else np.zeros((0, 128), np.float32)


_assigned: dict = {}  # index -> faces_state() after auto_assign last ran on it (in this run of the app)


def forget_state() -> None:
    _assigned.clear()
    _models.clear()


def faces_state(index: Index) -> tuple:
    """Changes whenever a face is added or removed, or who it is, its lock, hidden or "not them" changes."""
    with index.lock:
        return tuple(
            index.db.execute(
                "SELECT COUNT(*), MAX(id), TOTAL(id * COALESCE(person_id, 0)), TOTAL(id * locked), "
                "TOTAL(id * hidden), TOTAL(id * COALESCE(not_person, 0)) FROM faces"
            ).fetchone()
        )


def auto_assign_if_changed(index: Index, should_stop=lambda: False) -> int:
    """auto_assign, skipped when no face or name changed since it last ran (it would give the same answer)."""
    key = id(index)
    if _assigned.get(key) == faces_state(index):
        return 0
    tagged = auto_assign(index, should_stop=should_stop)
    if not should_stop():  # (stopped partway: it runs again next time)
        _assigned[key] = faces_state(index)
    return tagged


def auto_assign(index: Index, write: bool = True, should_stop=lambda: False, overlay: dict | None = None):
    """Name unnamed faces that clearly match someone named: on average as alike as ASSIGN_SIM to the
    RECOGNIZE_K most alike of the faces they were named on, ASSIGN_MARGIN more than to anyone else (a face
    under ASSIGN_MIN_PX: SMALL_ASSIGN_SIM and SMALL_ASSIGN_MARGIN), not marked "Not them", and not on the wrong
    side of what those marks taught. How many; with write=False, the [(person id, face id)] it would name.
    overlay: a change not made yet, as if it were (see _with_overlay; write=False only)."""
    try:
        return _auto_assign(index, write, should_stop, overlay)
    except Stopped:
        return 0 if write else []


def _auto_assign(index, write, should_stop, overlay=None):
    named, refs = _with_overlay(index, REFERENCES, _is_reference, overlay, should_stop)
    owners = np.array([r["person_id"] for r in named], dtype=np.int64)
    people = sorted(set(owners.tolist()))
    if not people:
        return 0 if write else []
    rows, embs = _with_overlay(index, UNNAMED, _is_unnamed, overlay, should_stop)
    marked, taken = _marks_and_taken(index, overlay)
    if not rows:
        return 0 if write else []
    by_person: dict[int, list] = {}
    for pid, emb in marked:  # (all the marks in one read, not one scan per person)
        by_person.setdefault(pid, []).append(from_blob(emb))
    empty = np.zeros((0, 128), np.float32)
    nots = {pid: unit_vectors(np.stack(by_person[pid])) if pid in by_person else empty for pid in people}
    sims = likeness_to(embs, owners, refs, people, should_stop)
    order = np.argsort(-sims, axis=1)
    best = sims[np.arange(len(rows)), order[:, 0]]
    second = sims[np.arange(len(rows)), order[:, 1]] if len(people) > 1 else np.full(len(rows), -1.0)
    small = np.array([r["px"] is not None and r["px"] < ASSIGN_MIN_PX for r in rows])
    ok = np.where(
        small,
        (best >= SMALL_ASSIGN_SIM) & (best - second >= SMALL_ASSIGN_MARGIN),
        (best >= ASSIGN_SIM) & (best - second >= ASSIGN_MARGIN),
    )
    ok &= np.array([r["not_person"] != people[j] for r, j in zip(rows, order[:, 0], strict=True)])
    for j in set(order[ok, 0].tolist()):  # what "Not them" taught can still say no
        if should_stop():
            raise Stopped
        model = not_them_model(id(index), people[j], nots[people[j]], owners, refs)
        if model is not None:
            mine = np.flatnonzero(ok & (order[:, 0] == j))
            ok[mine[embs[mine] @ model[0] + model[1] < 0]] = False
    if should_stop():
        raise Stopped
    updates = []
    for i in sorted(range(len(rows)), key=lambda i: -best[i]):  # most confident first
        pid = people[order[i, 0]]
        key = (rows[i]["fingerprint"], pid)
        if ok[i] and key not in taken:
            taken.add(key)  # one person once per photo
            updates.append((pid, rows[i]["id"]))
    if not write:
        return updates
    with index.tx(items=False) as db:
        before = db.total_changes
        db.executemany(
            "UPDATE faces SET person_id = ? WHERE id = ? AND person_id IS NULL AND locked = 0 AND hidden = 0",
            updates,
        )
        done = db.total_changes - before
    if done:
        index.faces_were_changed()
    return done
