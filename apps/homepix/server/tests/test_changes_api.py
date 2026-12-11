# SPDX-License-Identifier: AGPL-3.0-or-later
"""Delete to the Trash, the last change, undo and redo, through the server (slice 1 of the imports design)."""

import datetime as dt
import random

import pytest
from starlette.testclient import TestClient
from synthetic import write_photo

from home_core.helper import HelperStatus
from home_core.launch import LaunchContext
from home_core.places import Places
from homepix_server.app import create_app
from homepix_server.db import Index
from homepix_server.indexer import Indexer

TAILNET = "homepix.tail1.ts.net"
OWNER = {"Host": "localhost:47250", "Origin": "http://localhost:47250"}
VISITOR = {"Host": TAILNET, "Home-Helper-Secret": "s", "Origin": f"https://{TAILNET}"}


@pytest.fixture
def server(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))
    monkeypatch.setenv("HOME_DATA_DIR", str(tmp_path / "data"))
    lib = tmp_path / "Pictures"
    write_photo(lib / "2024/IMG_1.jpg", dt.datetime(2024, 5, 1, 10), random.Random(1), size=(64, 48))
    write_photo(lib / "2024/IMG_2.jpg", dt.datetime(2024, 5, 1, 11), random.Random(2), size=(64, 48))
    (lib / "2024/IMG_1.jpg.xmp").write_text("sidecar")
    index = Index(tmp_path / "data" / "index.db")
    indexer = Indexer(index, tmp_path / "data" / "thumbs")
    indexer.add_folder(lib)
    indexer.run_pass()
    ctx = LaunchContext(
        places=Places("homepix"), helper=type("H", (), {"status": HelperStatus("off")})(), secret="s",
        port=47250, tailnet_host=lambda: TAILNET,
    )  # fmt: skip
    app = create_app(ctx, None, index=index, indexer=indexer, thumbs_dir=indexer.thumbs_dir)
    with TestClient(app, client=("127.0.0.1", 50000)) as client:
        yield lib, index, client, tmp_path


def item_id(index, rel):
    return index.item_at(index.libraries()[0].id, rel).id


def timeline_ids(client):
    months = client.get("/api/timeline", headers=OWNER).json()["months"]
    return [i for m in months for i in client.get(f"/api/timeline/{m['month']}", headers=OWNER).json()["ids"]]


def test_delete_sends_the_photo_to_the_trash_and_out_of_the_timeline(server):
    lib, index, client, tmp = server
    one = item_id(index, "2024/IMG_1.jpg")
    r = client.post(f"/api/item/{one}/delete", headers=OWNER)
    assert r.status_code == 200 and r.json()["done"] is True
    assert not (lib / "2024/IMG_1.jpg").exists() and not (lib / "2024/IMG_1.jpg.xmp").exists()  # its sidecar too
    assert {p.name for p in (tmp / "share/Trash/files").iterdir()} == {"IMG_1.jpg", "IMG_1.jpg.xmp"}
    assert one not in timeline_ids(client)


def test_delete_on_an_unplugged_drive_says_so(server):
    lib, index, client, tmp = server
    one = item_id(index, "2024/IMG_1.jpg")
    lib.rename(lib.with_name("away"))
    r = client.post(f"/api/item/{one}/delete", headers=OWNER)
    assert r.status_code == 409 and r.json()["detail"] == "This photo's drive is unplugged."
    assert index.db.execute("SELECT COUNT(*) FROM ops").fetchone()[0] == 0  # nothing journaled


def test_an_unknown_item_is_not_found(server):
    _, _, client, _ = server
    assert client.post("/api/item/999999/delete", headers=OWNER).status_code == 404


def test_last_says_what_was_done_and_what_can_be_undone(server):
    lib, index, client, _ = server
    assert client.get("/api/changes/last", headers=OWNER).json() is None
    client.post(f"/api/item/{item_id(index, '2024/IMG_1.jpg')}/delete", headers=OWNER)
    last = client.get("/api/changes/last", headers=OWNER).json()
    assert last == {
        "summary": "Deleted IMG_1.jpg", "state": "done", "canUndo": True, "canRedo": False,
        "undo": "Deleted IMG_1.jpg", "redo": None, "problem": None,
    }  # fmt: skip


def test_a_change_that_failed_is_named_even_when_an_earlier_one_can_be_undone(server):
    lib, index, client, _ = server
    client.post(f"/api/item/{item_id(index, '2024/IMG_1.jpg')}/delete", headers=OWNER)
    (lib / "2024").chmod(0o555)  # (a file can't leave a folder it can't be taken out of)
    try:
        client.post(f"/api/item/{item_id(index, '2024/IMG_2.jpg')}/delete", headers=OWNER)
    finally:
        (lib / "2024").chmod(0o755)
    last = client.get("/api/changes/last", headers=OWNER).json()
    assert last["canUndo"] is True and last["undo"] == "Deleted IMG_1.jpg"
    assert last["problem"].startswith("Couldn't delete IMG_2.jpg: ")


def test_last_names_what_undo_and_redo_would_take_back(server):
    _, index, client, _ = server
    client.post(f"/api/item/{item_id(index, '2024/IMG_1.jpg')}/delete", headers=OWNER)
    client.post(f"/api/item/{item_id(index, '2024/IMG_2.jpg')}/delete", headers=OWNER)
    client.post("/api/changes/undo", headers=OWNER)
    last = client.get("/api/changes/last", headers=OWNER).json()
    assert last["summary"] == "Undo: Deleted IMG_2.jpg"
    assert (last["undo"], last["redo"]) == ("Deleted IMG_1.jpg", "Deleted IMG_2.jpg")


def test_undo_brings_it_back_to_the_same_month(server):
    lib, index, client, _ = server
    one = item_id(index, "2024/IMG_1.jpg")
    before = client.get("/api/timeline", headers=OWNER).json()["months"]
    client.post(f"/api/item/{one}/delete", headers=OWNER)
    r = client.post("/api/changes/undo", headers=OWNER)
    assert r.status_code == 200
    assert (lib / "2024/IMG_1.jpg").exists() and (lib / "2024/IMG_1.jpg.xmp").exists()
    assert client.get("/api/timeline", headers=OWNER).json()["months"] == before
    assert len(timeline_ids(client)) == 2
    assert client.get("/api/changes/last", headers=OWNER).json()["canRedo"] is True


def test_redo_deletes_it_again(server):
    lib, index, client, _ = server
    client.post(f"/api/item/{item_id(index, '2024/IMG_1.jpg')}/delete", headers=OWNER)
    client.post("/api/changes/undo", headers=OWNER)
    assert client.post("/api/changes/redo", headers=OWNER).status_code == 200
    assert not (lib / "2024/IMG_1.jpg").exists()


def test_nothing_to_undo_or_redo_says_so(server):
    _, _, client, _ = server
    r = client.post("/api/changes/undo", headers=OWNER)
    assert r.status_code == 409 and r.json()["detail"] == "Nothing to undo."
    r = client.post("/api/changes/redo", headers=OWNER)
    assert r.status_code == 409 and r.json()["detail"] == "Nothing to redo."


def test_a_tailnet_visitor_can_delete_and_undo(server):
    lib, index, client, _ = server
    assert client.post(f"/api/item/{item_id(index, '2024/IMG_1.jpg')}/delete", headers=VISITOR).status_code == 200
    assert client.post("/api/changes/undo", headers=VISITOR).status_code == 200
    assert (lib / "2024/IMG_1.jpg").exists()


def test_a_delete_without_the_right_origin_is_refused(server):
    lib, index, client, _ = server
    bad = OWNER | {"Origin": "http://evil.example"}
    assert client.post(f"/api/item/{item_id(index, '2024/IMG_1.jpg')}/delete", headers=bad).status_code == 403
    assert (lib / "2024/IMG_1.jpg").exists()


def test_organize_preview_counts(server):
    lib, index, client, tmp = server
    r = client.post("/api/organize/preview", headers=OWNER)
    assert r.status_code == 200
    p = r.json()
    assert (p["files"], p["renamed"], p["moved"], p["unsorted"]) == (2, 2, 0, 0)
    assert {"from": "2024/IMG_1.jpg", "to": "2024/2024_05_01_10_00_00.jpg"} in p["examples"]
    assert (lib / "2024/IMG_1.jpg").exists()  # a preview changes nothing


def test_organize_runs_and_undoes(server):
    lib, index, client, tmp = server
    r = client.post("/api/organize", headers=OWNER)
    assert r.status_code == 200 and r.json()["done"] is True
    names = {p.name for p in (lib / "2024").iterdir()}
    assert names == {"2024_05_01_10_00_00.jpg", "2024_05_01_10_00_00.jpg.xmp", "2024_05_01_11_00_00.jpg"}
    assert client.post("/api/organize", headers=OWNER).status_code == 409  # nothing left to do
    assert client.post("/api/changes/undo", headers=OWNER).status_code == 200
    assert {p.name for p in (lib / "2024").iterdir()} == {"IMG_1.jpg", "IMG_1.jpg.xmp", "IMG_2.jpg"}


needs_exiftool = pytest.mark.skipif(not __import__("shutil").which("exiftool"), reason="ExifTool isn't installed")


@needs_exiftool
def test_rotate_endpoint_turns_the_photo_and_undoes(server):
    from homepix_server.media import metadata

    lib, index, client, tmp = server
    one = item_id(index, "2024/IMG_1.jpg")
    assert client.get(f"/api/item/{one}", headers=OWNER).json()["canRotate"] is True
    r = client.post(f"/api/item/{one}/rotate", headers=OWNER)
    assert r.status_code == 200 and r.json()["done"] is True
    # its new fingerprint and shape: the page swaps that one picture, nothing else is asked again
    assert r.json()["fingerprint"] == index.item(one).fingerprint
    assert r.json()["shape"] == [48, 64]
    p = str(lib / "2024/IMG_1.jpg")
    assert metadata.read([p])[p].orientation == 6
    assert client.get("/api/changes/last", headers=OWNER).json()["summary"] == "Rotated IMG_1.jpg"
    assert client.post("/api/changes/undo", headers=OWNER).status_code == 200
    assert metadata.read([p])[p].orientation == 1


@needs_exiftool
def test_rotate_twice_quickly_turns_twice(server):
    from homepix_server.media import metadata

    lib, index, client, tmp = server
    one = item_id(index, "2024/IMG_1.jpg")
    client.post(f"/api/item/{one}/rotate", headers=OWNER)
    client.post(f"/api/item/{one}/rotate", headers=OWNER)
    p = str(lib / "2024/IMG_1.jpg")
    assert metadata.read([p])[p].orientation == 3


def test_organize_preview_says_when_photos_are_still_being_added(server, monkeypatch):
    from homepix_server.indexer import Indexer, IndexStatus

    lib, index, client, tmp = server
    assert client.post("/api/organize/preview", headers=OWNER).json()["reading"] == 0
    monkeypatch.setattr(Indexer, "status", property(lambda self: IndexStatus(state="indexing", done=2, total=9)))
    assert client.post("/api/organize/preview", headers=OWNER).json()["reading"] == 7
