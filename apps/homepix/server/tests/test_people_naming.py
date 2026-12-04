# SPDX-License-Identifier: AGPL-3.0-or-later
"""Naming people (the old homepix's changes): each one an operation in the journal, undone and redone like a
change to files."""

import threading

import numpy as np
from faces_helpers import name, names, put

from homepix_server import fileops
from homepix_server.db import FaceRow, Index
from homepix_server.people import naming, recognize

E = np.eye(128, dtype=np.float32)


def index_at(tmp_path) -> Index:
    recognize.forget_state()
    return Index(tmp_path / "index.db")


def state(index: Index):
    with index.lock:
        faces = index.db.execute("SELECT id, person_id, locked, hidden, not_person FROM faces ORDER BY id").fetchall()
        people = index.db.execute("SELECT id, name FROM people ORDER BY id").fetchall()
    return [tuple(r) for r in faces], [tuple(r) for r in people]


def do(index: Index, step, summary="a people change"):
    assert step is not None
    return fileops.run(index, "people", summary, [step])


def ann_like(index: Index, n=3, tag="a"):
    """n faces that look like one person (Ann's direction), each in its own photo."""
    return [put(index, E[1] + 0.05 * E[10 + k], f"{tag}{k}", px=120) for k in range(n)]


def test_naming_faces_names_them_and_what_it_makes_recognizable(tmp_path):
    index = index_at(tmp_path)
    a, b, c = ann_like(index)
    stranger = put(index, E[2], "s", px=120)
    do(index, naming.plan_name(index, [a, b], "Ann"))
    got = names(index)
    assert got[a] == got[b] == got[c] == "Ann" and got[stranger] is None
    rows = dict(index.db.execute("SELECT id, locked FROM faces"))
    assert rows[a] == rows[b] == 1 and rows[c] == 0  # named by hand; recognized


def test_undo_and_redo_of_a_naming_put_everything_back(tmp_path):
    index = index_at(tmp_path)
    a, b, _c = ann_like(index)
    before = state(index)
    do(index, naming.plan_name(index, [a, b], "Ann"), "Named 2 faces Ann")
    after = state(index)
    assert after != before
    fileops.undo(index)
    assert state(index) == before
    fileops.redo(index)
    assert state(index) == after


def test_not_them_unnames_remembers_and_unnames_the_doubtful(tmp_path):
    index = index_at(tmp_path)
    named = ann_like(index, 4)
    pid = name(index, named, "Ann")
    # recognized as Ann (not by hand), on Bob's side of her
    wrong = put(index, E[1] + 0.6 * E[3], "w1", px=120)
    also = put(index, E[1] + 0.62 * E[3] + 0.05 * E[4], "w2", px=120)
    with index.tx(items=False) as db:
        db.executemany("UPDATE faces SET person_id = ? WHERE id = ?", [(pid, wrong), (pid, also)])
    do(index, naming.plan_not(index, [wrong]))
    row = index.db.execute("SELECT person_id, locked, not_person FROM faces WHERE id = ?", (wrong,)).fetchone()
    assert tuple(row) == (None, 1, pid)
    assert names(index)[also] is None  # what the mark taught says it isn't her either
    assert all(names(index)[f] == "Ann" for f in named)


def test_confirm_names_the_yes_and_marks_the_no(tmp_path):
    index = index_at(tmp_path)
    named = ann_like(index)
    pid = name(index, named, "Ann")
    yes = put(index, E[1] + 0.9 * E[5], "y", px=120)
    no = put(index, E[1] + 0.9 * E[6], "n", px=120)
    do(index, naming.plan_confirm(index, [yes], [no], "Ann"))
    rows = {r[0]: tuple(r[1:]) for r in index.db.execute("SELECT id, person_id, locked, not_person FROM faces")}
    assert rows[yes][:2] == (pid, 1)
    assert rows[no] == (None, 0, pid)


def test_rename_to_someone_elses_name_merges(tmp_path):
    index = index_at(tmp_path)
    ann = name(index, ann_like(index, tag="a"), "Ann")
    anna = name(index, [put(index, E[1] + 0.05 * E[20], "x", px=120)], "Anna")
    do(index, naming.plan_rename(index, ann, "Anna"))
    assert set(names(index).values()) == {"Anna"}
    assert [r[0] for r in index.db.execute("SELECT id FROM people")] == [anna]


def test_rename_gives_a_new_name(tmp_path):
    index = index_at(tmp_path)
    ann = name(index, ann_like(index), "Ann")
    do(index, naming.plan_rename(index, ann, "Annie"))
    assert set(names(index).values()) == {"Annie"}


def test_merge_then_undo_brings_ann_back_with_her_marks(tmp_path):
    index = index_at(tmp_path)
    ann = name(index, ann_like(index, tag="a"), "Ann")
    anna = name(index, [put(index, E[1] + 0.05 * E[20], "x", px=120)], "Anna")
    marked = put(index, E[7], "m", px=120)
    with index.tx(items=False) as db:
        db.execute("UPDATE faces SET not_person = ?, locked = 1 WHERE id = ?", (ann, marked))
    before = state(index)
    do(index, naming.plan_merge(index, [ann], anna))
    assert set(names(index).values()) == {"Anna", None}
    assert index.db.execute("SELECT not_person FROM faces WHERE id = ?", (marked,)).fetchone()[0] == anna
    fileops.undo(index)
    assert state(index) == before


def test_forget_unnames_their_faces_and_undo_brings_them_back(tmp_path):
    index = index_at(tmp_path)
    faces = ann_like(index)
    name(index, faces, "Ann")
    before = state(index)
    do(index, naming.plan_forget(index, index.person_id("Ann")))
    assert all(names(index)[f] is None for f in faces)
    assert index.db.execute("SELECT COUNT(*) FROM people").fetchone()[0] == 0
    fileops.undo(index)
    assert state(index) == before


def test_a_name_with_spaces_is_the_same_person(tmp_path):
    index = index_at(tmp_path)
    a, b, c = ann_like(index)
    name(index, [a], "Ann")
    do(index, naming.plan_name(index, [b], "  Ann "))
    assert index.db.execute("SELECT COUNT(*) FROM people").fetchone()[0] == 1
    assert names(index)[b] == "Ann"


def test_nothing_to_change_is_no_step(tmp_path):
    index = index_at(tmp_path)
    faces = ann_like(index)
    name(index, faces, "Ann")
    assert naming.plan_name(index, faces[:1], "Ann") is None


def test_planning_never_rolls_back_another_threads_write(tmp_path, monkeypatch):
    index = index_at(tmp_path)
    a, b, _c = ann_like(index)
    real = recognize.likeness_to

    def meanwhile(*args, **kw):  # the face reader adds a photo's faces while the naming is worked out
        t = threading.Thread(
            target=lambda: index.put_faces("new", [FaceRow("new", 0.1, 0.1, 0.2, 0.2, 0.99, None, None, 0, 0, None)])
        )
        t.start()
        t.join(5)
        assert not t.is_alive(), "the index was held while recognizing was worked out"
        return real(*args, **kw)

    monkeypatch.setattr(recognize, "likeness_to", meanwhile)
    do(index, naming.plan_name(index, [a, b], "Ann"))
    assert index.db.execute("SELECT COUNT(*) FROM faces WHERE fingerprint = 'new'").fetchone()[0] == 1


def test_the_reader_never_overwrites_a_naming(tmp_path, monkeypatch):
    index = index_at(tmp_path)
    named = ann_like(index)
    name(index, named, "Ann")
    face = put(index, E[1] + 0.05 * E[30], "f", px=120)
    bob = index.person_id("Bob")
    real = recognize.likeness_to

    def named_meanwhile(*args, **kw):
        with index.tx(items=False) as db:
            db.execute("UPDATE faces SET person_id = ?, locked = 1 WHERE id = ?", (bob, face))
        return real(*args, **kw)

    monkeypatch.setattr(recognize, "likeness_to", named_meanwhile)
    recognize.auto_assign(index)
    assert names(index)[face] == "Bob"


def test_a_forgotten_persons_id_is_never_given_again(tmp_path):
    index = index_at(tmp_path)
    faces = ann_like(index)
    do(index, naming.plan_name(index, faces, "Bob"))
    bob = naming.person_id(index, "Bob")
    do(index, naming.plan_forget(index, bob))
    dan = index.person_id("Dan")  # (a person brought in from an old library meanwhile)
    assert dan != bob
    fileops.undo(index)
    assert dict(index.db.execute("SELECT id, name FROM people")) == {bob: "Bob", dan: "Dan"}


def test_undo_never_renames_someone_else(tmp_path):
    index = index_at(tmp_path)
    faces = ann_like(index)
    do(index, naming.plan_name(index, faces, "Bob"))
    bob = naming.person_id(index, "Bob")
    do(index, naming.plan_forget(index, bob))
    with index.tx(items=False) as db:  # someone else at Bob's old id, however it came about
        db.execute("INSERT INTO people (id, name) VALUES (?, 'Dan')", (bob,))
    fileops.undo(index)
    assert dict(index.db.execute("SELECT id, name FROM people")) == {bob: "Dan"}
    assert all(names(index)[f] is None for f in faces)
