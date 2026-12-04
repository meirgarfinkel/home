# SPDX-License-Identifier: AGPL-3.0-or-later
# Adapted from homepix's core/people.py (GPL-3.0, same author): its changes to who's who, unchanged in what they
# do; worked out over the index without a rollback on its connection (recognize.py's overlay).
"""Naming people and fixing wrong matches. Each change is one step in the journal (action "people"), as a move
is: its `before` holds the faces and people before and after ({"old": state, "new": state}), so applying `new`
does it and applying `old` undoes it (fileops).

A state: {"faces": {face id: [person id, locked, hidden, (not person)]}, "people": {person id: name or None}}.
The fourth value of a face is left out to keep it as it is; a person set to None goes, once no face is theirs.
"""

from ..db import Index
from . import recognize


def _faces_now(index: Index, face_ids) -> dict:
    ids = [int(f) for f in face_ids]
    out = {}
    with index.lock:
        for start in range(0, len(ids), 500):
            part = ids[start : start + 500]
            for r in index.db.execute(
                "SELECT id, person_id, locked, hidden, not_person FROM faces "
                f"WHERE id IN ({', '.join('?' * len(part))})",
                part,
            ):
                out[str(r[0])] = [r[1], r[2] or 0, r[3], r[4]]
    return out


def _plan_change(
    index: Index, faces: dict, people: dict | None = None, recognize_: bool = False, learn: bool = False, teach=()
) -> dict | None:
    """The step that sets these faces and people; recognize_: and names the faces the naming makes recognizable;
    learn: a face taken from someone is remembered as not them, and the faces recognized as them that it then says
    aren't are unnamed. None if it changes nothing."""
    people = {str(k): v for k, v in (people or {}).items()}
    faces = {str(k): list(v) for k, v in faces.items()}
    taught = set(teach)  # people that faces were just marked as not being
    if learn and faces:
        taught |= _remember_who_it_isnt(index, faces)
    if recognize_ or taught:
        _add_knock_on_changes(index, faces, people, taught, recognize_)
    return _as_step(index, faces, people)


def _remember_who_it_isnt(index: Index, faces: dict) -> set:
    """Faces taken from someone are remembered as not them (added to faces). Returns who they were."""
    taught = set()
    for k, (was, *_rest) in _faces_now(index, faces).items():
        v = faces[k]
        if len(v) == 3 and was is not None and was != v[0]:
            v.append(was)
            taught.add(was)
    return taught


def _add_knock_on_changes(index: Index, faces: dict, people: dict, taught, recognize_: bool):
    """Add to faces what follows from the change: faces recognized as the taught people that may not be them are
    unnamed; recognize_: faces the naming makes recognizable are named. Worked out with the change laid over the
    faces as they are (the old app made it and took it back)."""
    overlay = {"faces": {k: list(v) for k, v in faces.items()}, "people": dict(people)}
    for pid in taught:
        faces.update({str(fid): [None, 0, 0] for fid in recognize.doubtful(index, pid, overlay)})
    if recognize_:
        faces.update({str(fid): [pid, 0, 0] for pid, fid in recognize.auto_assign(index, write=False, overlay=overlay)})


def _as_step(index: Index, faces: dict, people: dict) -> dict | None:
    """The step for what actually changes, with what it was before (to undo it). None if nothing does."""
    old_faces = _faces_now(index, faces) if faces else {}
    for k, v in faces.items():
        if len(v) == 3 and k in old_faces:
            v.append(old_faces[k][3])
    faces = {k: v for k, v in faces.items() if k in old_faces and old_faces[k] != v}
    with index.lock:
        old_people = {
            k: (r[0] if (r := index.db.execute("SELECT name FROM people WHERE id = ?", (int(k),)).fetchone()) else None)
            for k in people
        }
    people = {k: v for k, v in people.items() if old_people[k] != v}
    if not faces and not people:
        return None
    old = {"faces": {k: old_faces[k] for k in faces}, "people": {k: old_people[k] for k in people}}
    return {
        "action": "people",
        "src": None,
        "dst": None,
        "before": {"old": old, "new": {"faces": faces, "people": people}},
    }


def apply(db, state: dict, before: dict | None = None) -> None:
    """Set the values a change (or its undoing) leaves, in the caller's transaction: people first, so faces can
    point at them, and those that go last, once no face does. before: the state it expects to find; someone else
    where a person is to come back (at an id that was free) stops it, rather than renaming them."""
    was = (before or {}).get("people", {})
    for pid, name in state.get("people", {}).items():
        if name is not None and pid in was and was[pid] is None:
            there = db.execute("SELECT name FROM people WHERE id = ?", (int(pid),)).fetchone()
            if there is not None and there[0] != name:
                raise ValueError(f"{there[0]} has {name}'s place now")
        if name is not None:
            db.execute(
                "INSERT INTO people (id, name) VALUES (?, ?) ON CONFLICT(id) DO UPDATE SET name = excluded.name",
                (int(pid), name),
            )
    faces = state.get("faces", {}).items()
    db.executemany(
        "UPDATE faces SET person_id = ?, locked = ?, hidden = ? WHERE id = ?",
        [(v[0], v[1], v[2], int(fid)) for fid, v in faces],
    )
    db.executemany("UPDATE faces SET not_person = ? WHERE id = ?", [(v[3], int(fid)) for fid, v in faces if len(v) > 3])
    for pid, name in state.get("people", {}).items():
        if name is None:
            db.execute("DELETE FROM people WHERE id = ?", (int(pid),))


def person_id(index: Index, name: str) -> int | None:
    with index.lock:
        r = index.db.execute("SELECT id FROM people WHERE name = ?", (name.strip(),)).fetchone()
    return r[0] if r else None


def _new_person(index: Index, name: str) -> tuple[int, dict]:
    """(their id, the people part of a change): an existing person's, or one made for this name."""
    pid = person_id(index, name)
    if pid is not None:
        return pid, {}
    pid = index.new_person_id()  # (never a forgotten person's: Undo may bring them back at theirs)
    return pid, {pid: name.strip()}


def plan_name(index: Index, face_ids, name: str) -> dict | None:
    """These faces are name (someone known, or someone new). Faces it then recognizes are named too."""
    pid, people = _new_person(index, name)
    return _plan_change(index, {f: [pid, 1, 0] for f in face_ids}, people, recognize_=True, learn=True)


def plan_not(index: Index, face_ids) -> dict | None:
    """ "That isn't them": unnamed, never recognized again (it can still be named), and remembered as not them, so
    faces like it are less likely to be recognized as them."""
    return _plan_change(index, {f: [None, 1, 0] for f in face_ids}, learn=True)


def plan_confirm(index: Index, yes, no, name: str) -> dict | None:
    """After naming someone, of the faces that might be them: yes are them, no aren't (unnamed if they were
    recognized as them, free to be anyone else, and remembered as not them). One change."""
    pid, people = _new_person(index, name)
    now = _faces_now(index, no) if no else {}
    faces = {
        **{f: [None, 0, 0, pid] if now[str(f)][0] == pid else [*now[str(f)][:3], pid] for f in no if str(f) in now},
        **{f: [pid, 1, 0] for f in yes},
    }
    return _plan_change(index, faces, people, recognize_=True, learn=True, teach={pid} if no else ())


def plan_hide(index: Index, face_ids) -> dict | None:
    """Not a face, or no one to name: never asked about or recognized again."""
    return _plan_change(index, {f: [None, 1, 1] for f in face_ids})


def plan_rename(index: Index, pid: int, name: str) -> dict | None:
    """A new name; the name of someone else merges the two."""
    other = person_id(index, name)
    if other is not None and other != pid:
        return plan_merge(index, [pid], other)
    return _plan_change(index, {}, {pid: name.strip()})


def plan_merge(index: Index, pids, into: int) -> dict | None:
    """Everyone in pids is the person into."""
    pids = [p for p in pids if p != into]
    if not pids:
        return None
    marks = ", ".join("?" * len(pids))
    with index.lock:
        theirs = index.db.execute(f"SELECT id, locked FROM faces WHERE person_id IN ({marks})", pids).fetchall()
        marked = index.db.execute(
            f"SELECT id, person_id, locked, hidden FROM faces WHERE not_person IN ({marks})", pids
        ).fetchall()
    faces = {r[0]: [into, r[1] or 0, 0] for r in theirs}
    for r in marked:
        person, locked, hidden = faces.get(r[0], [r[1], r[2] or 0, r[3]])[:3]
        faces[r[0]] = [person, locked, hidden, None if person == into else into]  # not them: not into either
    return _plan_change(index, faces, dict.fromkeys(pids), recognize_=True)


def plan_forget(index: Index, pid: int) -> dict | None:
    """No such person: their faces are unnamed again (and may be recognized as someone else)."""
    with index.lock:
        theirs = index.db.execute("SELECT id FROM faces WHERE person_id = ?", (pid,)).fetchall()
        marked = index.db.execute(
            "SELECT id, person_id, locked, hidden FROM faces WHERE not_person = ?", (pid,)
        ).fetchall()
    faces = {r[0]: [None, 0, 0] for r in theirs}
    for r in marked:
        faces[r[0]] = [*faces.get(r[0], [r[1], r[2] or 0, r[3]])[:3], None]  # (so Undo brings the marks back)
    return _plan_change(index, faces, {pid: None})
