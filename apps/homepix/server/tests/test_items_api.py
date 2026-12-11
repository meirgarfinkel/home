# SPDX-License-Identifier: AGPL-3.0-or-later
"""Acting on selected photos (the multi-select design): Delete as one change with one Undo, and Download (one photo
as itself, several as one zip). Synthetic photos only; each test has its own Trash."""

import datetime as dt
import io
import random
import zipfile

import pytest
from starlette.testclient import TestClient
from synthetic import write_photo

from home_core.helper import HelperStatus
from home_core.launch import LaunchContext
from home_core.places import Places
from homepix_server.app import create_app
from homepix_server.db import Index
from homepix_server.indexer import Indexer

OWNER = {"Host": "localhost:47250", "Origin": "http://localhost:47250"}


@pytest.fixture
def server(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))
    monkeypatch.setenv("HOME_DATA_DIR", str(tmp_path / "data"))
    lib = tmp_path / "Pictures"
    write_photo(lib / "2024/IMG_1.jpg", dt.datetime(2024, 5, 1, 10), random.Random(1), size=(64, 48))
    write_photo(lib / "2024/IMG_2.jpg", dt.datetime(2024, 5, 1, 11), random.Random(2), size=(64, 48))
    write_photo(lib / "2023/IMG_1.jpg", dt.datetime(2023, 5, 1, 11), random.Random(3), size=(64, 48))
    (lib / "2024/IMG_1.jpg.xmp").write_text("sidecar")
    index = Index(tmp_path / "data" / "index.db")
    indexer = Indexer(index, tmp_path / "data" / "thumbs")
    indexer.add_folder(lib)
    indexer.run_pass()
    ctx = LaunchContext(
        places=Places("homepix"), helper=type("H", (), {"status": HelperStatus("off")})(), secret="s",
        port=47250, tailnet_host=lambda: "homepix.tail1.ts.net",
    )  # fmt: skip
    app = create_app(ctx, None, index=index, indexer=indexer, thumbs_dir=indexer.thumbs_dir)
    with TestClient(app, client=("127.0.0.1", 50000)) as client:
        yield lib, index, client


def picked(index, *rels):
    refs = [index.item_at(index.libraries()[0].id, r) for r in rels]
    return {"ids": [r.id for r in refs], "fingerprints": [r.fingerprint for r in refs]}


def test_delete_many_is_one_change_and_one_undo(server):
    lib, index, client = server
    r = client.post("/api/items/delete", json=picked(index, "2024/IMG_1.jpg", "2024/IMG_2.jpg"), headers=OWNER)
    assert r.status_code == 200 and r.json()["done"] is True
    assert sorted(p.name for p in (lib / "2024").iterdir()) == []
    assert client.get("/api/changes/last", headers=OWNER).json()["summary"] == "Deleted 2 photos"
    assert client.post("/api/changes/undo", headers=OWNER).status_code == 200
    assert sorted(p.name for p in (lib / "2024").iterdir()) == ["IMG_1.jpg", "IMG_1.jpg.xmp", "IMG_2.jpg"]


def test_delete_skips_a_stale_fingerprint(server):
    lib, index, client = server
    body = picked(index, "2024/IMG_1.jpg", "2024/IMG_2.jpg")
    body["fingerprints"][1] = "0" * 40  # (that id is another photo now)
    client.post("/api/items/delete", json=body, headers=OWNER)
    assert (lib / "2024/IMG_2.jpg").exists() and not (lib / "2024/IMG_1.jpg").exists()


def test_download_one_is_the_file(server):
    lib, index, client = server
    r = client.post("/api/items/download", json=picked(index, "2024/IMG_2.jpg"), headers=OWNER)
    assert r.content == (lib / "2024/IMG_2.jpg").read_bytes()
    assert 'filename="IMG_2.jpg"' in r.headers["content-disposition"]


def test_download_many_is_a_zip(server):
    lib, index, client = server
    r = client.post(
        "/api/items/download", json=picked(index, "2024/IMG_1.jpg", "2024/IMG_2.jpg", "2023/IMG_1.jpg"), headers=OWNER
    )
    assert r.headers["content-type"] == "application/zip"
    assert 'filename="HomePix 3 photos.zip"' in r.headers["content-disposition"]
    z = zipfile.ZipFile(io.BytesIO(r.content))
    assert z.namelist() == ["IMG_1.jpg", "IMG_2.jpg", "IMG_1 (2).jpg"]
    assert z.read("IMG_1 (2).jpg") == (lib / "2023/IMG_1.jpg").read_bytes()
    assert all(i.compress_type == zipfile.ZIP_STORED for i in z.infolist())


def test_download_from_a_form(server):
    """The page posts a form so the browser saves the answer itself (a big zip never sits in the page)."""
    import json

    lib, index, client = server
    body = {"picked": json.dumps(picked(index, "2024/IMG_1.jpg", "2024/IMG_2.jpg"))}
    r = client.post("/api/items/download", data=body, headers=OWNER)
    assert r.status_code == 200 and r.headers["content-type"] == "application/zip"
