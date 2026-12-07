# SPDX-License-Identifier: AGPL-3.0-or-later
"""The duplicates API: the groups, keeping another copy, Skip for now, Not duplicates, and Move all (a preview,
then exactly what it showed, in one change one Undo takes back). Synthetic photos; its own Trash."""

import datetime as dt
import random
import shutil

import numpy as np
import pytest
from starlette.testclient import TestClient
from synthetic import write_photo

from home_core.helper import HelperStatus
from home_core.launch import LaunchContext
from home_core.places import Places
from homepix_server.app import create_app
from homepix_server.db import Index
from homepix_server.indexer import Indexer
from homepix_server.media import metadata

pytestmark = pytest.mark.skipif(shutil.which("exiftool") is None, reason="ExifTool isn't installed here")

OWNER = {"Host": "localhost:47250", "Origin": "http://localhost:47250"}


@pytest.fixture
def server(tmp_path, monkeypatch):
    """Three groups: two exact copies (2023), a near pair whose extra has a location (2024), and an exact pair
    (2022) that will be skipped."""
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))
    monkeypatch.setenv("HOME_DATA_DIR", str(tmp_path / "data"))
    lib = tmp_path / "Pictures"
    write_photo(lib / "2023/IMG_1.jpg", dt.datetime(2023, 5, 1, 10), random.Random(1), size=(64, 48))
    shutil.copy2(lib / "2023/IMG_1.jpg", lib / "2023/IMG_1 copy.jpg")
    write_photo(lib / "2024/IMG_2.jpg", None, random.Random(2), size=(128, 96))
    write_photo(lib / "2024/small/IMG_2.jpg", dt.datetime(2024, 6, 1, 9), random.Random(2), size=(64, 48),
                gps=(51.5, -0.12))  # fmt: skip
    write_photo(lib / "2022/IMG_3.jpg", dt.datetime(2022, 5, 1, 10), random.Random(3), size=(64, 48))
    shutil.copy2(lib / "2022/IMG_3.jpg", lib / "2022/IMG_3 copy.jpg")
    index = Index(tmp_path / "data" / "index.db")
    indexer = Indexer(index, tmp_path / "data" / "thumbs")
    indexer.add_folder(lib)
    indexer.run_pass()
    lid = index.libraries()[0].id
    near = [index.item_at(lid, r).fingerprint for r in ("2024/IMG_2.jpg", "2024/small/IMG_2.jpg")]
    index.put_phashes([(fp, 5) for fp in near])
    v = (np.ones(512, np.float32) / np.sqrt(512)).astype(np.float16).tobytes()
    index.put_vectors([(fp, v) for fp in near])
    ctx = LaunchContext(
        places=Places("homepix"), helper=type("H", (), {"status": HelperStatus("off")})(), secret="s",
        port=47250, tailnet_host=lambda: None,
    )  # fmt: skip
    app = create_app(ctx, None, index=index, indexer=indexer, thumbs_dir=indexer.thumbs_dir)
    with TestClient(app, client=("127.0.0.1", 50000)) as client:
        yield lib, index, client


def get(client):
    return client.get("/api/duplicates", headers=OWNER).json()


def paths(group):
    return [c["path"] for c in group["copies"]]


def test_list_counts_and_keeper(server):
    _, _, client = server
    d = get(client)
    assert d["count"] == {"groups": 3, "extras": 3, "skipped": 0}
    assert d["unchecked"] >= 0
    near = d["groups"][0]
    assert (near["how"], paths(near)) == ("near", ["2024/IMG_2.jpg", "2024/small/IMG_2.jpg"])
    assert near["keep"] == near["copies"][0]["id"]
    assert set(near["copies"][0]) >= {"id", "fingerprint", "kind", "width", "height", "size", "path", "taken"}
    assert [g["how"] for g in d["groups"]] == ["near", "exact", "exact"]


def test_keep_changes_the_keeper(server):
    _, _, client = server
    g = get(client)["groups"][1]
    other = g["copies"][1]["id"]
    assert client.post("/api/duplicates/keep", json={"key": g["key"], "item": other}, headers=OWNER).json() == {
        "ok": True
    }
    assert get(client)["groups"][1]["keep"] == other
    assert client.post("/api/duplicates/keep", json={"key": g["key"], "item": 99999}, headers=OWNER).status_code == 404
    assert client.post("/api/duplicates/keep", json={"key": "nope", "item": other}, headers=OWNER).status_code == 404


def test_skip_moves_group_last_and_out_of_counts(server):
    _, _, client = server
    g = get(client)["groups"][0]
    client.post("/api/duplicates/skip", json={"key": g["key"], "skipped": True}, headers=OWNER)
    d = get(client)
    assert d["count"] == {"groups": 2, "extras": 2, "skipped": 1}
    assert (d["groups"][-1]["key"], d["groups"][-1]["skipped"]) == (g["key"], True)
    client.post("/api/duplicates/skip", json={"key": g["key"], "skipped": False}, headers=OWNER)
    assert get(client)["groups"][0]["key"] == g["key"]


def test_apart_hides_the_group_and_undo_brings_it_back(server):
    _, _, client = server
    g = get(client)["groups"][1]
    r = client.post("/api/duplicates/apart", json={"keys": [g["key"]]}, headers=OWNER).json()
    assert r["ok"] is True
    assert g["key"] not in [x["key"] for x in get(client)["groups"]]
    assert client.get("/api/changes/last", headers=OWNER).json()["summary"] == "Marked 1 group as not duplicates"
    client.post("/api/changes/undo", headers=OWNER)
    assert g["key"] in [x["key"] for x in get(client)["groups"]]


def test_preview_then_trash_moves_extras_and_one_undo_restores_everything(server):
    lib, index, client = server
    g = get(client)["groups"][2]
    client.post("/api/duplicates/skip", json={"key": g["key"], "skipped": True}, headers=OWNER)
    keeper = lib / "2024/IMG_2.jpg"
    fp_before = index.item_at(index.libraries()[0].id, "2024/IMG_2.jpg").fingerprint
    p = client.post("/api/duplicates/preview", headers=OWNER).json()
    assert (p["groups"], p["files"], p["exiftool"]) == (2, 2, True)
    assert p["details"] == [{"keeper": "2024/IMG_2.jpg", "text": "Date and location from IMG_2.jpg"}]
    r = client.post("/api/duplicates/trash", json={"token": p["token"]}, headers=OWNER).json()
    assert r == {"ok": True, "done": True, "skipped": []}
    assert not (lib / "2024/small/IMG_2.jpg").exists() and not (lib / "2023/IMG_1 copy.jpg").exists()
    assert metadata.read([keeper])[str(keeper)].gps is not None
    d = get(client)
    assert [x["skipped"] for x in d["groups"]] == [True]
    assert client.get("/api/changes/last", headers=OWNER).json()["summary"] == "Moved 2 duplicates to the Trash"
    client.post("/api/changes/undo", headers=OWNER)
    assert (lib / "2024/small/IMG_2.jpg").exists() and (lib / "2023/IMG_1 copy.jpg").exists()
    assert metadata.read([keeper])[str(keeper)].gps is None
    # (the details are back; the bytes needn't be: ExifTool writes the file anew, so its fingerprint is a new one,
    # and what's known by fingerprint followed it)
    assert index.item_at(index.libraries()[0].id, "2024/IMG_2.jpg").fingerprint != fp_before
    assert get(client)["count"] == {"groups": 2, "extras": 2, "skipped": 1}  # (the restored extra keeps its hash)


def test_trash_with_a_stale_token_does_nothing_and_returns_the_new_preview(server):
    lib, _, client = server
    p = client.post("/api/duplicates/preview", headers=OWNER).json()
    extra = lib / "2023/IMG_1 copy.jpg"
    extra.touch()  # (changed since the preview)
    r = client.post("/api/duplicates/trash", json={"token": p["token"]}, headers=OWNER)
    assert r.status_code == 409
    detail = r.json()["detail"]
    assert detail["message"] == "The duplicates changed since you looked: here they are again."
    assert detail["preview"]["token"] != p["token"] and detail["preview"]["files"] == 3
    assert extra.exists() and (lib / "2024/small/IMG_2.jpg").exists()


def test_group_photos_for_the_viewer(server):
    _, _, client = server
    g = get(client)["groups"][0]
    d = client.get(f"/api/duplicates/{g['key']}/photos", headers=OWNER).json()
    assert d["total"] == 2 and d["groups"][0]["ids"] == [c["id"] for c in g["copies"]]
    assert client.get("/api/duplicates/nope/photos", headers=OWNER).status_code == 404


def test_a_keeper_that_cant_take_details_is_said_and_its_extras_still_go(server):
    lib, index, client = server
    keeper = lib / "2024/IMG_2.jpg"
    p = client.post("/api/duplicates/preview", headers=OWNER).json()
    keeper.chmod(0o444)
    keeper.parent.chmod(0o555)  # (ExifTool writes a new file beside it: refused)
    try:
        r = client.post("/api/duplicates/trash", json={"token": p["token"]}, headers=OWNER)
    finally:
        keeper.parent.chmod(0o755)
    body = r.json()
    assert body["ok"] is True and not (lib / "2023/IMG_1 copy.jpg").exists()
    assert [s["path"] for s in body["skipped"]] == ["2024/IMG_2.jpg"] and body["skipped"][0]["why"]
    last = client.get("/api/changes/last", headers=OWNER).json()
    assert last["problem"].startswith("1 file couldn't be changed: ")
