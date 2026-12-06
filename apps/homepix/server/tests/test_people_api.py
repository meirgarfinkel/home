# SPDX-License-Identifier: AGPL-3.0-or-later
"""The people API: the pages' data, face pictures, and each change through the journal (Undo takes it back)."""

import datetime as dt
import random

import numpy as np
import pytest
from faces_helpers import name, names, put
from starlette.testclient import TestClient
from synthetic import write_photo
from test_changes_api import OWNER, TAILNET

from home_core.helper import HelperStatus
from home_core.launch import LaunchContext
from home_core.places import Places
from homepix_server.app import create_app
from homepix_server.db import Index
from homepix_server.indexer import Indexer
from homepix_server.people import pages, recognize

E = np.eye(128, dtype=np.float32)
OUTSIDER = {"Host": "localhost:47250", "Origin": "http://evil.example"}


@pytest.fixture
def server(tmp_path, monkeypatch):
    """Four drawn photos; Ann named in the first two; two unnamed look-alikes of someone new in the others."""
    recognize.forget_state()
    pages.forget_state()
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))
    monkeypatch.setenv("HOME_DATA_DIR", str(tmp_path / "data"))
    lib = tmp_path / "Pictures"
    for k in range(4):
        write_photo(lib / f"2024/IMG_{k}.jpg", dt.datetime(2024, 5, 1 + k, 10), random.Random(k), size=(640, 480))
    index = Index(tmp_path / "data" / "index.db")
    indexer = Indexer(index, tmp_path / "data" / "thumbs")
    indexer.add_folder(lib)
    indexer.run_pass()
    lib_id = index.libraries()[0].id
    fp = [index.item_at(lib_id, f"2024/IMG_{k}.jpg").fingerprint for k in range(4)]
    ann = [put(index, E[1] + 0.05 * E[10 + k], fp[k], px=120) for k in range(2)]
    name(index, ann, "Ann")
    new = [put(index, E[2] + 0.05 * E[20 + k], fp[2 + k], px=120) for k in range(2)]
    ctx = LaunchContext(
        places=Places("homepix"), helper=type("H", (), {"status": HelperStatus("off")})(), secret="s",
        port=47250, tailnet_host=lambda: TAILNET,
    )  # fmt: skip
    app = create_app(ctx, None, index=index, indexer=indexer, thumbs_dir=indexer.thumbs_dir)
    with TestClient(app, client=("127.0.0.1", 50000)) as client:
        yield client, index, ann, new


def test_the_people_page_lists_everyone_and_who_to_ask_about(server):
    client, *_ = server
    got = client.get("/api/people", headers=OWNER).json()
    assert got["who"] == 1
    assert [(p["name"], p["photos"]) for p in got["people"]] == [("Ann", 2)]
    assert got["people"][0]["face"]["item"] is not None


def test_who_is_this_gives_the_groups_and_the_names(server):
    client, _, _, new = server
    got = client.get("/api/people/who", headers=OWNER).json()
    assert [{f["id"] for f in g["faces"]} for g in got["groups"]] == [set(new)]
    assert got["names"] == ["Ann"]


def test_naming_goes_through_the_journal_and_undo_takes_it_back(server):
    client, index, _, new = server
    r = client.post("/api/people/name", json={"faces": new, "name": "Bob"}, headers=OWNER)
    assert r.status_code == 200 and r.json()["done"] is True
    assert {names(index)[f] for f in new} == {"Bob"}
    assert client.get("/api/changes/last", headers=OWNER).json()["summary"] == "Named 2 faces Bob"
    client.post("/api/changes/undo", headers=OWNER)
    assert {names(index)[f] for f in new} == {None}


def test_a_persons_faces_and_photos(server):
    client, index, ann, _ = server
    pid = index.person_id("Ann")
    faces = client.get(f"/api/people/{pid}/faces", headers=OWNER).json()
    assert faces["name"] == "Ann" and {f["id"] for f in faces["faces"]} == set(ann)
    photos = client.get(f"/api/people/{pid}/photos", headers=OWNER).json()
    assert photos["total"] == 2 and [g["key"] for g in photos["groups"]] == ["2024-05"]
    assert len(photos["groups"][0]["ids"]) == 2


def test_rename_merge_and_forget(server):
    client, index, _, new = server
    ann = index.person_id("Ann")
    client.post("/api/people/name", json={"faces": new, "name": "Bob"}, headers=OWNER)
    bob = index.person_id("Bob")
    assert client.post(f"/api/people/{ann}/rename", json={"name": "Annie"}, headers=OWNER).status_code == 200
    assert client.get("/api/changes/last", headers=OWNER).json()["summary"] == "Renamed Ann to Annie"
    client.post(f"/api/people/{bob}/merge", json={"into": ann}, headers=OWNER)
    assert client.get("/api/changes/last", headers=OWNER).json()["summary"] == "Bob and Annie are one person now"
    client.post(f"/api/people/{ann}/forget", headers=OWNER)
    assert client.get("/api/people", headers=OWNER).json()["people"] == []


def test_not_them_hide_and_confirm(server):
    client, index, ann, new = server
    pid = index.person_id("Ann")
    client.post("/api/people/not", json={"faces": ann[:1], "person": pid}, headers=OWNER)
    assert client.get("/api/changes/last", headers=OWNER).json()["summary"] == "Took 1 face away from Ann"
    client.post("/api/people/hide", json={"faces": new[:1]}, headers=OWNER)
    assert names(index)[new[0]] is None
    r = client.post("/api/people/confirm", json={"yes": new[1:], "no": [], "name": "Ann"}, headers=OWNER)
    assert r.status_code == 200 and names(index)[new[1]] == "Ann"


def test_most_like_ticked(server):
    client, _, ann, new = server
    got = client.post("/api/people/like", json={"faces": [*ann, *new], "to": [new[1]]}, headers=OWNER).json()
    assert got["faces"][:2] == [new[1], new[0]]


def test_a_face_picture(server):
    client, _, ann, _ = server
    r = client.get(f"/api/faces/{ann[0]}/picture", headers=OWNER)
    assert r.status_code == 200 and r.headers["content-type"] == "image/webp"
    assert client.get("/api/faces/9999/picture", headers=OWNER).status_code == 404


def test_mistakes_are_said(server):
    client, *_ = server
    assert client.post("/api/people/name", json={"faces": [1], "name": "  "}, headers=OWNER).status_code == 400
    assert client.get("/api/people/9999/faces", headers=OWNER).status_code == 404
    assert client.post("/api/people/9999/forget", headers=OWNER).status_code == 404
    assert client.post("/api/people/name", json={"faces": [1], "name": "X"}, headers=OUTSIDER).status_code == 403


def test_renaming_to_someone_elses_name_says_who_they_are_now(server):
    client, index, _, new = server
    client.post("/api/people/name", json={"faces": new, "name": "Bob"}, headers=OWNER)
    bob, ann = index.person_id("Bob"), index.person_id("Ann")
    got = client.post(f"/api/people/{bob}/rename", json={"name": "Ann"}, headers=OWNER).json()
    assert got["person"] == ann
    got = client.post(f"/api/people/{ann}/rename", json={"name": "Annie"}, headers=OWNER).json()
    assert got["person"] == ann


def test_a_few_of_someones_faces_most_like_them_first_and_how_many(server):
    client, index, ann, _ = server
    pid = index.person_id("Ann")
    got = client.get(f"/api/people/{pid}/faces?best=1", headers=OWNER).json()
    allof = client.get(f"/api/people/{pid}/faces", headers=OWNER).json()
    assert got["count"] == 2 and allof["count"] == 2
    assert [f["id"] for f in got["faces"]] == [allof["faces"][-1]["id"]]


def test_a_photos_faces(server):
    client, index, ann, _ = server
    item = index.item_at(index.libraries()[0].id, "2024/IMG_0.jpg").id
    got = client.get(f"/api/item/{item}/faces", headers=OWNER).json()
    assert [(f["id"], f["name"]) for f in got["faces"]] == [(ann[0], "Ann")]
    assert client.get("/api/item/9999/faces", headers=OWNER).status_code == 404
