# SPDX-License-Identifier: AGPL-3.0-or-later
# Adapted from homepix's core/people.py (GPL-3.0, same author): who to ask about, the follow-up, portraits and
# someone's faces, unchanged in their rules; faces are kept by fingerprint here (a photo is a fingerprint).
"""What the People pages show. Only faces in photos that can be shown count (an item with their fingerprint,
readable and not left out). A face, to the page: {"id", "item", "x", "y", "w", "h", "person", "name"}, item being
an item id to open its photo by."""

import numpy as np

from ..db import Index
from .recognize import from_blob, likeness_to, load_faces_paged, reference_faces
from .rules import (
    ASSIGN_MIN_PX,
    ASSIGN_SIM,
    BACKGROUND_SHARE,
    CLUSTER_SIM,
    FOLLOW_UP_FACES,
    FOLLOW_UP_UNSURE,
    MAYBE_SIM,
    unit_vectors,
)

SHOWN = "EXISTS (SELECT 1 FROM items i WHERE i.fingerprint = f.fingerprint AND i.error IS NULL AND i.hidden = 0)"
# worth asking about: read big enough, and not in the background of its photo (a third of its biggest face)
FOREGROUND = (
    f"(COALESCE(f.px, {ASSIGN_MIN_PX}) >= {ASSIGN_MIN_PX} AND MAX(f.w, f.h) >= {BACKGROUND_SHARE!r} * "
    "(SELECT MAX(MAX(g.w, g.h)) FROM faces g WHERE g.fingerprint = f.fingerprint AND g.hidden = 0))"
)
NEW, MAYBE, KNOWN = "new", "maybe", "known"  # how much a group looks like someone named

_groups: dict = {}  # index -> (what they were worked out from, the groups)
_portraits: dict = {}  # (index, person id) -> (their face count, chosen face)


def forget_state() -> None:
    _groups.clear()
    _portraits.clear()


def _items_for(index: Index, fps) -> dict[str, int]:
    """An item to show each fingerprint by (readable, not left out)."""
    fps = sorted(set(fps))
    out = {}
    with index.lock:
        for start in range(0, len(fps), 500):
            part = fps[start : start + 500]
            out.update(
                index.db.execute(
                    "SELECT fingerprint, MIN(id) FROM items WHERE error IS NULL AND hidden = 0 "
                    f"AND fingerprint IN ({', '.join('?' * len(part))}) GROUP BY fingerprint",
                    part,
                ).fetchall()
            )
    return out


def _names(index: Index) -> dict[int, str]:
    with index.lock:
        return dict(index.db.execute("SELECT id, name FROM people").fetchall())


def _shown(index: Index, rows: list[dict]) -> list[dict]:
    """Rows as faces for the page (those with no photo to show are left out)."""
    items, names = _items_for(index, [r["fingerprint"] for r in rows]), _names(index)
    return [
        {
            "id": r["id"],
            "item": items[r["fingerprint"]],
            "x": r["x"],
            "y": r["y"],
            "w": r["w"],
            "h": r["h"],
            "person": r["person_id"],
            "name": names.get(r["person_id"]),
        }  # fmt: skip
        for r in rows
        if r["fingerprint"] in items
    ]


def item_faces(index: Index, item_id: int) -> list[dict] | None:
    """The faces in one photo, left to right, for the viewer (those marked No one I know left out, as the old
    app's viewer); None when there's no such item."""
    with index.lock:
        r = index.db.execute("SELECT fingerprint FROM items WHERE id = ?", (item_id,)).fetchone()
        if r is None:
            return None
        rows = index.db.execute(
            "SELECT id, x, y, w, h, person_id FROM faces WHERE fingerprint = ? AND hidden = 0 ORDER BY x, id", (r[0],)
        ).fetchall()
    names = _names(index) if any(row[5] is not None for row in rows) else {}
    return [
        {"id": i, "item": item_id, "x": x, "y": y, "w": w, "h": h, "person": p, "name": names.get(p)}
        for i, x, y, w, h, p in rows
    ]


def cluster_unnamed(index: Index):
    """Group the unnamed faces worth asking about that look like the same person, biggest group first: (groups of
    row indexes, rows, prints)."""
    rows, embs = load_faces_paged(index, f"f.person_id IS NULL AND f.hidden = 0 AND {FOREGROUND} AND {SHOWN}")
    if not rows:
        return [], rows, embs
    quality = np.array([r["score"] * min(r["w"], r["h"]) for r in rows])
    cents = np.empty_like(embs)  # each group's centroid (there are never more groups than faces)
    sums = np.empty_like(embs)  # running sum of each group's faces: unit_vectors(sum) == unit_vectors(mean)
    members: list[list[int]] = []
    groups_in: dict[str, list[int]] = {}  # photo -> groups that already have a face from it
    for i in np.argsort(-quality):  # clearest faces first, so groups start from good examples
        e, photo, n = embs[i], rows[i]["fingerprint"], len(members)
        if n:
            sims = cents[:n] @ e
            sims[groups_in.get(photo, [])] = -1  # one person can't appear twice in the same photo
            j = int(np.argmax(sims))
            if sims[j] >= CLUSTER_SIM:
                members[j].append(int(i))
                groups_in.setdefault(photo, []).append(j)
                sums[j] += e
                cents[j] = unit_vectors(sums[j])
                continue
        cents[n] = sums[n] = e
        members.append([int(i)])
        groups_in.setdefault(photo, []).append(n)
    members.sort(key=len, reverse=True)
    return members, rows, embs


def _state(index: Index) -> tuple:
    """What the groups are worked out from: the faces, the names, the photos that can be shown."""
    from .recognize import faces_state

    with index.lock:
        shown = index.db.execute("SELECT COUNT(*), MAX(id) FROM items WHERE error IS NULL AND hidden = 0").fetchone()
        people = index.db.execute("SELECT id, name FROM people ORDER BY id").fetchall()
    return faces_state(index), tuple(shown), tuple(map(tuple, people))


def who_groups(index: Index, min_faces: int = 2) -> list[dict]:
    """Unnamed faces worth asking about in groups of look-alikes: the biggest groups first (the people in the most
    photos: naming them names the most), the clearest first among groups as big. Each {"tier": new, maybe (it
    might be someone named) or known (it looks like them), "like": that name or None, "faces"}, its clearest face
    in the order sure_first gives. Kept until faces, names or photos change."""
    key = (_state(index), min_faces)
    hit = _groups.get(id(index))
    if hit and hit[0] == key:
        return hit[1]
    members, rows, embs = cluster_unnamed(index)
    members = [g for g in members if len(g) >= min_faces]
    owners, refs = _references(index)
    people = sorted(set(owners.tolist()))
    names = _names(index)
    every = ends = None
    if people and members:  # (all at once: quicker than group by group)
        every = likeness_to(np.vstack([embs[g] for g in members]), owners, refs, people)
        ends = np.cumsum([len(g) for g in members])
    out = []
    for n, g in enumerate(members):
        quality = np.array([rows[i]["score"] * min(rows[i]["w"], rows[i]["h"]) for i in g])
        tier, like = NEW, None
        if every is not None:
            alike = every[ends[n] - len(g) : ends[n]].mean(axis=0)  # the group, to each person
            j = int(np.argmax(alike))
            if alike[j] >= MAYBE_SIM:
                tier, like = (KNOWN if alike[j] >= ASSIGN_SIM else MAYBE), names.get(people[j])
        ordered = [rows[g[k]] for k in group_order(embs[g])]
        out.append((-len(g), -float(quality.mean()), {"tier": tier, "like": like, "faces": _shown(index, ordered)}))
    out.sort(key=lambda t: t[:2])
    groups = [g for *_, g in out]
    _groups[id(index)] = (key, groups)
    return groups


def unnamed_left(index: Index) -> bool:
    """Are there unnamed faces worth asking about?"""
    with index.lock:
        return bool(
            index.db.execute(
                f"SELECT EXISTS (SELECT 1 FROM faces f WHERE f.person_id IS NULL AND f.hidden = 0 AND {FOREGROUND} "
                f"AND {SHOWN})"
            ).fetchone()[0]
        )


def _references(index: Index):
    with index.lock:
        return reference_faces(index.db)


def follow_up(index: Index, name: str, limit: int = FOLLOW_UP_FACES, unsure: int = FOLLOW_UP_UNSURE) -> list[dict]:
    """Right after naming someone, the faces worth asking about to check: first the unnamed ones that might be
    them (at least MAYBE_SIM alike, not yet enough to be recognized), the limit most alike, most alike first (none
    is sure: sure_first's order); then the faces just recognized as them that are least like them, least first
    (where wrong matches are). None that were said not to be them."""
    with index.lock:
        r = index.db.execute("SELECT id FROM people WHERE name = ?", (name.strip(),)).fetchone()
    owners, refs = _references(index)
    if r is None or not (owners == r[0]).any():
        return []
    pid = int(r[0])

    def faces(where, pick):
        rows, embs = load_faces_paged(index, f"{where} AND f.hidden = 0 AND {FOREGROUND} AND {SHOWN}")
        if not rows:
            return []
        chosen = pick(likeness_to(embs, owners, refs, [pid])[:, 0], rows, embs)
        return _shown(index, [rows[i] for i in chosen])

    def likely(alike, rows, embs):
        return [int(i) for i in np.argsort(-alike, kind="stable")[:limit] if alike[i] >= MAYBE_SIM]

    return faces(f"f.person_id IS NULL AND (f.not_person IS NULL OR f.not_person != {pid})", likely) + faces(
        f"f.person_id = {pid} AND f.locked = 0", lambda alike, *_: np.argsort(alike, kind="stable")[:unsure]
    )


STEP = 3  # the sure faces are shown 1st, 4th, 7th… by likeness, then 2nd, 5th, 8th…: each row shows how they vary


def sure_first(sims, step: int = STEP) -> list[int]:
    """An order for a group's faces, from how like each is to the group's typical face: first the sure ones (at
    least ASSIGN_SIM, as alike as recognizing asks), stepping through them from the most alike so the first rows
    show the range of how the person looks without reaching the group's edge, where other people are; then the
    unsure ones, most alike first. (The owner: naming varied faces teaches recognizing the most, but the old most
    different first order filled the top rows with other people.)"""
    by_likeness = [int(i) for i in np.argsort(-np.asarray(sims), kind="stable")]
    sure = [i for i in by_likeness if sims[i] >= ASSIGN_SIM]
    unsure = [i for i in by_likeness if sims[i] < ASSIGN_SIM]
    return [sure[k] for start in range(step) for k in range(start, len(sure), step)] + unsure


def group_order(embs) -> list[int]:
    """sure_first for a group of faces, by likeness to its typical face (the mean of them)."""
    return sure_first(embs @ unit_vectors(embs.mean(axis=0)))


def _prints(index: Index, face_ids) -> dict[int, np.ndarray]:
    ids = [int(f) for f in face_ids]
    out = {}
    with index.lock:
        for start in range(0, len(ids), 500):
            part = ids[start : start + 500]
            for fid, emb in index.db.execute(
                f"SELECT id, emb FROM faces WHERE id IN ({', '.join('?' * len(part))})", part
            ):
                out[fid] = unit_vectors(from_blob(emb))
    return out


def by_likeness(index: Index, face_ids: list[int], to: list[int]) -> list[int]:
    """face_ids reordered: those in `to` first, as they were, then the rest most like them first ("Most like
    ticked")."""
    chosen = set(to)
    if not chosen:
        return list(face_ids)
    prints = _prints(index, face_ids)
    cent = unit_vectors(np.mean([prints[f] for f in face_ids if f in chosen and f in prints], axis=0))
    rest = sorted(
        (f for f in face_ids if f not in chosen), key=lambda f: -float(prints[f] @ cent) if f in prints else 0
    )
    return [f for f in face_ids if f in chosen] + rest


def portrait(index: Index, pid: int, n_faces: int) -> dict | None:
    """The face that best shows someone: of their faces at a usual size, the one most like all of them (an
    average face of theirs, rather than an odd angle or a screen-filling video call)."""
    key = (id(index), pid)
    hit = _portraits.get(key)
    if hit and hit[0] == n_faces:
        return hit[1]
    rows, embs = load_faces_paged(index, f"f.person_id = {int(pid)} AND f.hidden = 0 AND {SHOWN}")
    if not rows:
        return None
    sims = embs @ unit_vectors(embs.mean(axis=0))
    usual = np.array([0.06 <= r["w"] <= 0.4 and r["score"] >= 0.9 for r in rows])
    if usual.any():
        sims = np.where(usual, sims, -2.0)
    face = _shown(index, [rows[int(np.argmax(sims))]])
    _portraits[key] = (n_faces, face[0] if face else None)
    return _portraits[key][1]


def named_people(index: Index) -> list[dict]:
    """Everyone named, most photographed first: {"id", "name", "photos", "face"} (their portrait, or None)."""
    with index.lock:
        rows = index.db.execute(
            "SELECT pe.id, pe.name, COUNT(DISTINCT f.fingerprint), COUNT(f.id) FROM people pe "
            f"JOIN faces f ON f.person_id = pe.id WHERE f.hidden = 0 AND {SHOWN} "
            "GROUP BY pe.id ORDER BY 3 DESC, pe.name"
        ).fetchall()
    return [{"id": i, "name": n, "photos": p, "face": portrait(index, i, k)} for i, n, p, k in rows]


def person_faces(index: Index, pid: int) -> list[dict]:
    """Someone's faces, least like the rest of theirs first: where wrong matches are."""
    rows, embs = load_faces_paged(index, f"f.person_id = {int(pid)} AND f.hidden = 0 AND {SHOWN}")
    if not rows:
        return []
    sims = embs @ unit_vectors(embs.mean(axis=0))
    return _shown(index, [rows[int(i)] for i in np.argsort(sims, kind="stable")])


def person_items(index: Index, pid: int) -> list[int]:
    """Someone's photos, newest first, one item per photo (readable, not left out)."""
    with index.lock:
        rows = index.db.execute(
            "SELECT id, fingerprint FROM items INDEXED BY items_timeline WHERE error IS NULL AND hidden = 0 "
            "AND fingerprint IN (SELECT fingerprint FROM faces WHERE person_id = ? AND hidden = 0) "
            "ORDER BY month DESC, taken DESC, id DESC",
            (pid,),
        ).fetchall()
    seen, out = set(), []
    for i, fp in rows:
        if fp not in seen:
            seen.add(fp)
            out.append(i)
    return out
