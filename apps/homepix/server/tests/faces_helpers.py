# SPDX-License-Identifier: AGPL-3.0-or-later
"""Synthetic faces for tests: face prints made from directions, never real photos."""

import numpy as np

from homepix_server.db import FaceRow, Index


def unit(v):
    v = np.asarray(v, np.float32)
    return v / np.linalg.norm(v)


def blob(v) -> bytes:
    return np.asarray(unit(v), np.float16).tobytes()


def look(n: int, rng, spread=0.25):
    """A face's print: someone's own direction (n) plus a little noise."""
    base = np.zeros(128, np.float32)
    base[n] = 1
    return unit(base + rng.normal(0, spread / np.sqrt(128), 128))


def put(index: Index, v, fp: str, px=None, w=0.2, x=0.1) -> int:
    """One face (in photo fp); its id."""
    index.add_faces([FaceRow(fp, x, 0.1, w, w, 0.99, blob(v), None, 0, 0, None, px)])
    return index.db.execute("SELECT max(id) FROM faces").fetchone()[0]


def name(index: Index, face_ids, who: str) -> int:
    """Named by hand (as the owner would): the person, made if new; their id."""
    pid = index.person_id(who)
    with index.tx(items=False) as db:
        db.executemany("UPDATE faces SET person_id = ?, locked = 1 WHERE id = ?", [(pid, f) for f in face_ids])
    index.faces_were_changed()
    return pid


def names(index: Index) -> dict:
    return dict(index.db.execute("SELECT f.id, pe.name FROM faces f LEFT JOIN people pe ON pe.id = f.person_id"))
