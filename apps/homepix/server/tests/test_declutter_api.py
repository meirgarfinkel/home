# SPDX-License-Identifier: AGPL-3.0-or-later
"""The Declutter API: the sections, a section's photos for the viewer, Keep and Move to Trash (each one change in
the journal, which Undo takes back). Synthetic photos, stand-in readings; its own Trash."""

import datetime as dt
import random

import pytest
from starlette.testclient import TestClient
from synthetic import write_photo
from test_declutter_find import DistinctText, reading

from home_core.helper import HelperStatus
from home_core.launch import LaunchContext
from home_core.places import Places
from homepix_server.app import create_app
from homepix_server.db import Index
from homepix_server.indexer import Indexer
from homepix_server.search.engine import Search
from homepix_server.search.model import ModelMissing

OWNER = {"Host": "localhost:47250", "Origin": "http://localhost:47250"}


def _app(tmp_path, monkeypatch, text_model=DistinctText):
    """Two screenshots (Shots/1.jpg most likely), one photo of people, one of nothing in particular."""
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))
    monkeypatch.setenv("HOME_DATA_DIR", str(tmp_path / "data"))
    lib = tmp_path / "Pictures"
    names = ["Shots/1.jpg", "Shots/2.jpg", "Family/3.jpg", "Other/4.jpg"]
    for i, name in enumerate(names):
        write_photo(lib / name, dt.datetime(2024, 5, 1, 10, i), random.Random(i), size=(64, 48))
    index = Index(tmp_path / "data" / "index.db")
    indexer = Indexer(index, tmp_path / "data" / "thumbs")
    indexer.add_folder(lib)
    indexer.run_pass()
    lid = index.libraries()[0].id
    items = {n: index.item_at(lid, n) for n in names}
    toward = [{"a_screenshot_of_a_phone": 0.5}, {"a_screenshot_of_a_chat": 0.4}, {"people": 0.5}, {}]
    index.put_vectors([(items[n].fingerprint, reading(i, **toward[i])) for i, n in enumerate(names)])
    ctx = LaunchContext(
        places=Places("homepix"), helper=type("H", (), {"status": HelperStatus("off")})(), secret="s",
        port=47250, tailnet_host=lambda: None,
    )  # fmt: skip
    app = create_app(
        ctx, None, index=index, indexer=indexer, thumbs_dir=indexer.thumbs_dir, search=Search(index, text_model)
    )
    ids = {n: index.search_candidates([], "fingerprint = ?", [items[n].fingerprint])[0].id for n in names}
    return lib, index, app, ids


@pytest.fixture
def server(tmp_path, monkeypatch):
    lib, index, app, ids = _app(tmp_path, monkeypatch)
    with TestClient(app, client=("127.0.0.1", 50000)) as client:
        yield lib, index, client, ids


def get(client):
    return client.get("/api/declutter", headers=OWNER).json()


def test_list_sections_and_counts(server):
    _, index, client, ids = server
    d = get(client)
    shots = [ids["Shots/1.jpg"], ids["Shots/2.jpg"]]
    assert d["sections"] == [
        {
            "key": "screenshots",
            "title": "Screenshots",
            "ids": shots,
            "fingerprints": [index.item(i).fingerprint for i in shots],
        }
    ]
    assert (d["total"], d["unread"], d["problem"]) == (2, 0, None)


def test_keep_hides_and_undo_brings_back(server):
    _, _, client, ids = server
    r = client.post("/api/declutter/keep", json={"ids": [ids["Shots/2.jpg"]]}, headers=OWNER).json()
    assert r == {"ok": True, "done": True}
    assert get(client)["sections"][0]["ids"] == [ids["Shots/1.jpg"]]
    assert client.get("/api/changes/last", headers=OWNER).json()["summary"] == "Kept 1 photo"
    client.post("/api/changes/undo", headers=OWNER)
    assert get(client)["total"] == 2


def test_keep_says_how_many(server):
    _, _, client, ids = server
    client.post("/api/declutter/keep", json={"ids": [ids["Shots/1.jpg"], ids["Shots/2.jpg"]]}, headers=OWNER)
    assert client.get("/api/changes/last", headers=OWNER).json()["summary"] == "Kept 2 photos"
    assert get(client)["sections"] == []


def test_trash_moves_to_the_trash_and_undo_restores(server, tmp_path):
    lib, _, client, ids = server
    r = client.post("/api/declutter/trash", json={"ids": [ids["Shots/1.jpg"], ids["Shots/2.jpg"]]}, headers=OWNER)
    assert r.json() == {"ok": True, "done": True, "unplugged": 0}
    assert not (lib / "Shots/1.jpg").exists() and not (lib / "Shots/2.jpg").exists()
    assert sorted(p.name for p in (tmp_path / "share/Trash/files").iterdir()) == ["1.jpg", "2.jpg"]
    assert client.get("/api/changes/last", headers=OWNER).json()["summary"] == "Deleted 2 photos"
    assert get(client)["sections"] == []
    client.post("/api/changes/undo", headers=OWNER)
    assert (lib / "Shots/1.jpg").exists() and (lib / "Shots/2.jpg").exists()
    assert get(client)["total"] == 2


def test_trash_of_one_names_it(server):
    _, _, client, ids = server
    client.post("/api/declutter/trash", json={"ids": [ids["Shots/2.jpg"]]}, headers=OWNER)
    assert client.get("/api/changes/last", headers=OWNER).json()["summary"] == "Deleted 2.jpg"


def test_trash_skips_an_id_already_gone(server):
    lib, _, client, ids = server
    client.post("/api/declutter/trash", json={"ids": [ids["Shots/1.jpg"]]}, headers=OWNER)
    r = client.post("/api/declutter/trash", json={"ids": [ids["Shots/1.jpg"], ids["Shots/2.jpg"]]}, headers=OWNER)
    assert r.json()["ok"] is True
    assert not (lib / "Shots/2.jpg").exists()


def test_photos_of_a_section_in_list_order(server):
    _, _, client, ids = server
    r = client.get("/api/declutter/screenshots/photos", headers=OWNER).json()
    assert r["groups"][0]["ids"] == [ids["Shots/1.jpg"], ids["Shots/2.jpg"]]
    assert r["total"] == 2
    assert client.get("/api/declutter/ads/photos", headers=OWNER).json()["total"] == 0


def test_unknown_section_is_404(server):
    _, _, client, _ = server
    assert client.get("/api/declutter/nonsense/photos", headers=OWNER).status_code == 404


def test_a_missing_model_says_so(tmp_path, monkeypatch):
    def missing():
        raise ModelMissing("the search model couldn't be downloaded")

    _, _, app, _ = _app(tmp_path, monkeypatch, missing)
    with TestClient(app, client=("127.0.0.1", 50000)) as client:
        r = client.get("/api/declutter", headers=OWNER)
    assert r.status_code == 200
    assert r.json()["sections"] == []
    assert r.json()["problem"] == "Declutter isn't ready yet: the search model couldn't be downloaded"


def test_posts_need_the_page_origin(server):
    _, _, client, ids = server
    host = {"Host": "localhost:47250"}
    assert client.post("/api/declutter/keep", json={"ids": [ids["Shots/1.jpg"]]}, headers=host).status_code == 403
    assert client.post("/api/declutter/trash", json={"ids": [ids["Shots/1.jpg"]]}, headers=host).status_code == 403


def test_a_photo_whose_id_now_names_another_file_is_left(server):
    """A page open since before (its id given to a new photo since): only the photo it showed goes."""
    lib, index, client, ids = server
    shot = ids["Shots/1.jpg"]
    r = client.post("/api/declutter/trash", json={"ids": [shot], "fingerprints": ["not-what-it-is-now"]}, headers=OWNER)
    assert r.json()["ok"] is True
    assert (lib / "Shots/1.jpg").exists()
    client.post("/api/declutter/keep", json={"ids": [shot], "fingerprints": ["not-what-it-is-now"]}, headers=OWNER)
    assert get(client)["total"] == 2
