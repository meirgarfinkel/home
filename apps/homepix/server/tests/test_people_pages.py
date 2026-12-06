# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the People pages show (the old homepix's rules): who to ask about, the follow-up, everyone named, someone's
faces, and face pictures. Synthetic face prints and drawn photos only."""

import shutil

import numpy as np
from faces_helpers import name, put
from PIL import Image
from test_db import row

from homepix_server.db import Index
from homepix_server.people import pages, pictures, recognize

E = np.eye(128, dtype=np.float32)


def with_photos(tmp_path, *fps) -> Index:
    """An index whose library has a readable photo for each fingerprint (no files: none are opened here)."""
    recognize.forget_state()
    pages.forget_state()
    index = Index(tmp_path / "index.db")
    (tmp_path / "Pictures").mkdir(exist_ok=True)
    lib = index.add_library(f"mount:{tmp_path}", "Pictures", "Pictures")
    index.upsert(lib, [row(f"{fp}.jpg", f"2026-03-{i % 28 + 1:02d} 10:00:00", fp=fp) for i, fp in enumerate(fps)])
    return index


def like(n, k, amount=0.05):
    return E[n] + amount * E[40 + k]


def test_groups_are_look_alikes_biggest_first_never_two_from_one_photo(tmp_path):
    index = with_photos(tmp_path, "a0", "a1", "a2", "b0", "b1")
    a = [put(index, like(1, k), f"a{k}", px=120) for k in range(3)]
    twin = put(index, like(1, 9), "a0", px=120)  # another A-like face in a0's photo
    b = [put(index, like(2, k), f"b{k}", px=120) for k in range(2)]
    groups = pages.who_groups(index)
    ids = [{f["id"] for f in g["faces"]} for g in groups]
    assert ids[0] == set(a) and ids[1] == set(b)
    assert twin not in ids[0]
    assert all(g["tier"] == "new" and g["like"] is None for g in groups)


def test_a_group_like_someone_named_says_so(tmp_path):
    index = with_photos(tmp_path, *[f"n{k}" for k in range(3)], "k0", "k1", "m0", "m1")
    name(index, [put(index, like(1, k), f"n{k}", px=120) for k in range(3)], "Ann")
    for k in range(2):  # (leaning different ways from her, so the two groups stay apart)
        put(index, E[1] + 0.9 * E[4] + 0.05 * E[10 + k], f"k{k}", px=120)  # 0.74 like her: known
        put(index, E[1] + 1.8 * E[3] + 0.05 * E[20 + k], f"m{k}", px=120)  # 0.49: maybe
    tiers = {g["tier"]: g["like"] for g in pages.who_groups(index)}
    assert tiers == {"known": "Ann", "maybe": "Ann"}


def test_background_faces_arent_asked_about(tmp_path):
    index = with_photos(tmp_path, "p0", "p1", "q0", "q1")
    for k in range(2):
        put(index, like(1, k), f"p{k}", px=120, w=0.3)
        put(index, like(2, k), f"p{k}", px=120, w=0.05)  # under a third of the biggest face in its photo
        put(index, like(3, k), f"q{k}", px=60)  # read too small
    groups = pages.who_groups(index)
    assert len(groups) == 1 and len(groups[0]["faces"]) == 2


def test_faces_in_photos_left_out_or_unreadable_arent_asked_about(tmp_path):
    index = with_photos(tmp_path)
    put(index, like(1, 0), "nowhere", px=120)
    put(index, like(1, 1), "nowhere2", px=120)
    assert pages.who_groups(index) == []
    assert pages.unnamed_left(index) is False


def test_follow_up_offers_maybes_then_the_least_sure(tmp_path):
    fps = [f"n{k}" for k in range(3)] + [f"u{k}" for k in range(14)] + [f"r{k}" for k in range(7)]
    index = with_photos(tmp_path, *fps)
    pid = name(index, [put(index, like(1, k), f"n{k}", px=120) for k in range(3)], "Ann")
    maybes = [put(index, E[1] + 1.4 * E[3] + 0.1 * E[50 + k], f"u{k}", px=120) for k in range(14)]
    recognized = [put(index, like(1, 20 + k, 0.2 + 0.1 * k), f"r{k}", px=120) for k in range(7)]
    with index.tx(items=False) as db:
        db.executemany("UPDATE faces SET person_id = ? WHERE id = ?", [(pid, f) for f in recognized])
    got = [f["id"] for f in pages.follow_up(index, "Ann")]
    assert len(got) == 15
    assert set(got[:10]) <= set(maybes)
    assert got[10:] == list(reversed(recognized))[:5]  # least like her first


def test_people_most_photographed_first_with_a_usual_size_portrait(tmp_path):
    index = with_photos(tmp_path, "a0", "a1", "a2", "b0")
    big = put(index, like(1, 0), "a0", px=120, w=0.6)  # a screen-filling face: not the portrait
    usual = [put(index, like(1, k), f"a{k}", px=120) for k in (1, 2)]
    name(index, [big, *usual], "Ann")
    name(index, [put(index, like(2, 0), "b0", px=120)], "Bob")
    people = pages.named_people(index)
    assert [(p["name"], p["photos"]) for p in people] == [("Ann", 3), ("Bob", 1)]
    assert people[0]["face"]["id"] in usual
    assert people[0]["face"]["item"] is not None


def test_someones_faces_least_like_them_first(tmp_path):
    index = with_photos(tmp_path, "a0", "a1", "a2", "odd")
    faces = [put(index, like(1, k), f"a{k}", px=120) for k in range(3)]
    odd = put(index, E[1] + 0.8 * E[5], "odd", px=120)
    pid = name(index, [*faces, odd], "Ann")
    assert pages.person_faces(index, pid)[0]["id"] == odd


def test_most_like_ticked_orders_by_likeness(tmp_path):
    index = with_photos(tmp_path, "x0", "x1", "x2", "x3")
    a0, b0, a1, b1 = (put(index, v, f"x{k}") for k, v in enumerate([like(1, 0), like(2, 0), like(1, 1), like(2, 1)]))
    assert pages.by_likeness(index, [a0, b0, a1, b1], [b0]) == [b0, b1, a0, a1]


def test_someones_photos_newest_first_once_each(tmp_path):
    index = with_photos(tmp_path, "a0", "a1")
    pid = name(index, [put(index, like(1, 0), "a0"), put(index, like(1, 1), "a1")], "Ann")
    got = pages.person_items(index, pid)
    assert [index.item(i).rel_path for i in got] == ["a1.jpg", "a0.jpg"]


def drawn(tmp_path, fp="f1"):
    index = with_photos(tmp_path, fp)
    Image.new("RGB", (1200, 900), (200, 150, 100)).save(tmp_path / "Pictures" / f"{fp}.jpg")
    return index, put(index, like(1, 0), fp, px=120, w=0.2)


def test_a_face_picture_is_cut_once_and_kept(tmp_path, monkeypatch):
    index, face = drawn(tmp_path)
    out = pictures.face_picture(index, tmp_path / "thumbs", face)
    assert out is not None and out.is_file()
    with Image.open(out) as im:
        assert im.size == (160, 160)
    monkeypatch.setattr(pictures, "load_photo", lambda *a: (_ for _ in ()).throw(AssertionError("opened again")))
    assert pictures.face_picture(index, tmp_path / "thumbs", face) == out


def test_a_face_picture_of_an_unplugged_photo_is_none(tmp_path):
    index, face = drawn(tmp_path)
    shutil.move(tmp_path / "Pictures", tmp_path / "away")
    assert pictures.face_picture(index, tmp_path / "thumbs", face) is None
    assert pictures.face_picture(index, tmp_path / "thumbs", 9999) is None


def test_sure_faces_first_stepping_through_them_then_the_unsure_most_alike_first():
    # sims to the group's typical face: sure ones (at least ASSIGN_SIM, 0.55) by likeness are 0.95, 0.9, 0.85, 0.8,
    # 0.75, 0.7, 0.6; unsure 0.5, 0.3
    sims = np.array([0.3, 0.8, 0.95, 0.5, 0.6, 0.9, 0.7, 0.85, 0.75])
    order = pages.sure_first(sims, step=3)
    assert [float(sims[i]) for i in order] == [0.95, 0.8, 0.6, 0.9, 0.75, 0.85, 0.7, 0.5, 0.3]


def test_no_sure_faces_most_alike_first():
    sims = np.array([0.4, 0.5, 0.45])
    assert pages.sure_first(sims) == [1, 2, 0]


def test_a_groups_faces_start_from_the_most_typical_and_leave_the_odd_one_last(tmp_path):
    index = with_photos(tmp_path, *[f"a{k}" for k in range(9)])
    faces = [put(index, like(1, k, 0.3), f"a{k}", px=120) for k in range(8)]
    odd = put(index, E[1] + 2 * E[6], "a8", px=120, w=0.4)  # the clearest, but at the group's edge (0.54 like it)
    shown = [f["id"] for f in pages.who_groups(index)[0]["faces"]]
    assert set(shown[:8]) == set(faces) and shown[-1] == odd


def test_a_photos_faces_left_to_right_named_or_not_hidden_ones_left_out(tmp_path):
    index = with_photos(tmp_path, "p0", "p1")
    right = put(index, like(1, 0), "p0", px=120, x=0.6)
    left = put(index, like(2, 0), "p0", px=120, x=0.1)
    hidden = put(index, like(3, 0), "p0", px=120, x=0.3)
    put(index, like(1, 1), "p1", px=120)  # another photo's
    name(index, [right], "Ann")
    with index.tx(items=False) as db:
        db.execute("UPDATE faces SET hidden = 1 WHERE id = ?", (hidden,))
    item = index.item_at(index.libraries()[0].id, "p0.jpg").id
    got = pages.item_faces(index, item)
    assert [(f["id"], f["name"], f["item"]) for f in got] == [(left, None, item), (right, "Ann", item)]
    assert pages.item_faces(index, 9999) is None
