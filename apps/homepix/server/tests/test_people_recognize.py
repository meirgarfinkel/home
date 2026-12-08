# SPDX-License-Identifier: AGPL-3.0-or-later
"""Recognizing (the old homepix's rules): unnamed faces that clearly match someone named become them."""

import os
import threading
import time

import numpy as np
from faces_helpers import look, name, names, put, unit

from homepix_server.db import Index
from homepix_server.people import recognize


def index_at(tmp_path) -> Index:
    recognize.forget_state()
    return Index(tmp_path / "index.db")


def test_recognizing_compares_with_named_faces_only_and_small_ones_only_when_clear(tmp_path):
    index = index_at(tmp_path)
    e = np.eye(128, dtype=np.float32)
    named = [put(index, e[1] + 0.05 * e[k], f"r{k}") for k in (3, 4, 5)]
    near = put(index, e[1] + 1.2 * e[2], "near", px=120)  # like the named ones (0.64): recognized
    further = put(index, e[2] + 0.5 * e[1], "further", px=120)  # like `near`, not like the named ones
    small_unsure = put(index, e[1] + 1.2 * e[2], "s1", px=40)  # as alike as `near`, but a blur
    small_clear = put(index, e[1], "s2", px=40)  # a blur, but just like them
    name(index, named, "Ann")
    recognize.auto_assign(index)
    got = names(index)
    assert got[near] == "Ann" and got[further] is None
    assert got[small_unsure] is None and got[small_clear] == "Ann"


def test_one_person_once_per_photo(tmp_path):
    index = index_at(tmp_path)
    e = np.eye(128, dtype=np.float32)
    named = [put(index, e[1] + 0.05 * e[k], f"r{k}") for k in (3, 4, 5)]
    name(index, named, "Ann")
    closer = put(index, e[1] + 0.1 * e[6], "group", px=120)
    other = put(index, e[1] + 0.4 * e[7], "group", px=120)
    assert recognize.auto_assign(index) == 1
    got = names(index)
    assert got[closer] == "Ann" and got[other] is None


def test_not_them_marks_keep_a_face_from_being_recognized(tmp_path):
    index = index_at(tmp_path)
    e = np.eye(128, dtype=np.float32)
    named = [put(index, e[1] + 0.05 * e[k], f"r{k}") for k in (3, 4, 5)]
    ann = name(index, named, "Ann")
    marked = put(index, e[1], "m", px=120)
    with index.tx(items=False) as db:
        db.execute("UPDATE faces SET not_person = ? WHERE id = ?", (ann, marked))
    assert recognize.auto_assign(index) == 0 and names(index)[marked] is None


def test_recognizing_again_only_when_faces_or_names_changed(tmp_path, monkeypatch):
    index = index_at(tmp_path)
    ran = []
    real = recognize.auto_assign
    monkeypatch.setattr(recognize, "auto_assign", lambda i, write=True, **k: (ran.append(1), real(i, write, **k))[1])
    rng = np.random.default_rng(1)
    a = [put(index, look(1, rng), f"q{i}", px=120) for i in range(3)]
    name(index, a[:2], "Ann")
    recognize.auto_assign_if_changed(index)  # the first time, it always looks
    assert len(ran) == 1 and names(index)[a[2]] == "Ann"
    recognize.auto_assign_if_changed(index)  # nothing changed: skipped
    assert len(ran) == 1
    new = put(index, look(1, rng), "q9", px=120)  # a new photo of Ann
    assert recognize.auto_assign_if_changed(index) == 1 and len(ran) == 2
    assert names(index)[new] == "Ann"


def test_recognizing_stopped_partway_tags_nothing_and_runs_again(tmp_path):
    index = index_at(tmp_path)
    rng = np.random.default_rng(1)
    a = [put(index, look(1, rng), f"q{i}", px=120) for i in range(3)]
    name(index, a[:2], "Ann")
    assert recognize.auto_assign_if_changed(index, should_stop=lambda: True) == 0
    assert names(index)[a[2]] is None
    assert recognize.auto_assign_if_changed(index) == 1 and names(index)[a[2]] == "Ann"


def test_a_naming_meanwhile_wins(tmp_path, monkeypatch):
    """Faces are recognized from what was read; one named by hand before the result is written keeps its name."""
    index = index_at(tmp_path)
    rng = np.random.default_rng(1)
    a = [put(index, look(1, rng), f"q{i}", px=120) for i in range(3)]
    name(index, a[:2], "Ann")
    real = recognize.likeness_to

    def slow(*args, **kw):
        out = real(*args, **kw)
        name(index, [a[2]], "Bo")  # the owner names it meanwhile
        return out

    monkeypatch.setattr(recognize, "likeness_to", slow)
    recognize.auto_assign(index)
    assert names(index)[a[2]] == "Bo"


def test_forty_thousand_faces_recognized_quickly(tmp_path):
    index = index_at(tmp_path)
    rng = np.random.default_rng(7)
    who = rng.integers(0, 120, 42_000)
    from homepix_server.db import FaceRow

    index.add_faces([
        FaceRow(f"q{i}", 0.1, 0.1, 0.2, 0.2, 0.99, np.asarray(look(int(n), rng), np.float16).tobytes(),
                None, 0, 0, None, 120.0)
        for i, n in enumerate(who)
    ])  # fmt: skip
    ids = [r[0] for r in index.db.execute("SELECT id FROM faces ORDER BY id")]
    for n in range(100):
        mine = [f for f, w in zip(ids, who, strict=True) if w == n][:200]
        name(index, mine, f"Person {n}")
    waits, done = [], threading.Event()

    def timeline():
        while not done.is_set():
            t = time.perf_counter()
            with index.lock:
                pass
            waits.append(time.perf_counter() - t)
            time.sleep(0.005)

    watcher = threading.Thread(target=timeline)
    watcher.start()
    start = time.perf_counter()
    tagged = recognize.auto_assign(index)
    took = time.perf_counter() - start
    done.set()
    watcher.join()
    assert tagged > 10_000 and took < 10
    # (GitHub's shared runners are slower: the timeline's wait measured 0.36-0.73 s there; its Windows ones swing
    # from 1.2 to 1.9 s, too erratic to judge by, so there only the total above is checked)
    if not (os.name == "nt" and os.environ.get("CI")):
        assert max(waits) < 0.3 * (3 if os.environ.get("CI") else 1), max(waits)


def test_unit_helper():
    assert abs(np.linalg.norm(unit([3, 4])) - 1) < 1e-6
