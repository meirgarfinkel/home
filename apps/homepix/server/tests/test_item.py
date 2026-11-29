# SPDX-License-Identifier: AGPL-3.0-or-later
import datetime as dt
import random
from dataclasses import replace
from urllib.parse import quote

import pytest
from starlette.testclient import TestClient
from synthetic import write_photo, write_video

from home_core.helper import HelperStatus
from home_core.launch import LaunchContext
from home_core.places import Places
from homepix_server import info
from homepix_server.app import create_app
from homepix_server.db import Index
from homepix_server.indexer import Indexer

OWNER = {"Host": "localhost:47250"}


@pytest.fixture
def built(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME_DATA_DIR", str(tmp_path / "data"))
    lib = tmp_path / "Pictures"
    rng = random.Random(4)
    write_photo(lib / "2024" / "IMG_1.jpg", dt.datetime(2024, 5, 1, 10), rng, size=(400, 300),
                gps=(31.778, 35.2354), camera="Pixel 7")  # fmt: skip
    write_video(lib / "2024" / "VID_1.mp4", rng, frames=20)
    index = Index(tmp_path / "data" / "index.db")
    indexer = Indexer(index, tmp_path / "data" / "thumbs")
    indexer.add_folder(lib)
    indexer.run_pass()
    ctx = LaunchContext(
        places=Places("homepix"), helper=type("H", (), {"status": HelperStatus("off")})(), secret="s",
        port=47250, tailnet_host=lambda: None,
    )  # fmt: skip
    app = create_app(ctx, None, index=index, indexer=indexer, thumbs_dir=indexer.thumbs_dir)
    return lib, index, TestClient(app, client=("127.0.0.1", 50000))


def item_id(index, rel):
    return next(i for m, _ in index.months() for i in index.month_items(m).ids if index.item(i).rel_path == rel)


def test_a_photos_info(built):
    lib, index, client = built
    body = client.get(f"/api/item/{item_id(index, '2024/IMG_1.jpg')}", headers=OWNER).json()
    assert body["kind"] == "photo"
    assert body["taken"] == "2024-05-01 10:00:00"
    assert body["dateSource"] == "written in the photo (EXIF)"
    assert body["dimensions"] == [400, 300]
    assert body["camera"] == "Pixel 7"
    assert body["gps"] == pytest.approx([31.778, 35.2354], abs=1e-3)
    assert body["library"] == "Pictures"
    assert body["path"] == "2024/IMG_1.jpg"
    assert body["offline"] is False
    assert body["size"].endswith(("KB", "MB", "bytes"))


def test_a_videos_info_has_its_length(built):
    lib, index, client = built
    body = client.get(f"/api/item/{item_id(index, '2024/VID_1.mp4')}", headers=OWNER).json()
    assert body["kind"] == "video"
    assert abs(body["duration"] - 2.0) < 0.3


def test_an_unplugged_items_info_comes_from_the_index(built):
    lib, index, client = built
    photo = item_id(index, "2024/IMG_1.jpg")
    lib.rename(lib.with_name("away"))
    body = client.get(f"/api/item/{photo}", headers=OWNER).json()
    assert body["offline"] is True
    assert body["taken"] == "2024-05-01 10:00:00"


def test_an_unknown_item_is_not_found(built):
    _, _, client = built
    assert client.get("/api/item/999999", headers=OWNER).status_code == 404


def test_a_path_that_leaves_the_library_is_never_resolved(built, tmp_path):
    lib, index, _ = built
    (tmp_path / "outside.jpg").write_bytes(b"x")
    ref = index.item(item_id(index, "2024/IMG_1.jpg"))
    assert info.resolve(index, replace(ref, rel_path="../outside.jpg")) is None
    assert info.resolve(index, replace(ref, rel_path=quote("../outside.jpg"))) is None


def test_a_linked_file_inside_the_library_is_never_resolved(built, tmp_path):
    lib, index, _ = built
    (tmp_path / "secret.jpg").write_bytes(b"x")
    (lib / "2024" / "link.jpg").symlink_to(tmp_path / "secret.jpg")
    ref = index.item(item_id(index, "2024/IMG_1.jpg"))
    assert info.resolve(index, replace(ref, rel_path="2024/link.jpg")) is None
    assert info.resolve(index, ref) == (lib / "2024" / "IMG_1.jpg").resolve()


def test_an_unplugged_photo_claims_no_pixel_size_only_its_shape(built):
    # the index holds the thumbnail's size, not the photo's: it's only good for the shape
    lib, index, client = built
    photo = item_id(index, "2024/IMG_1.jpg")
    lib.rename(lib.with_name("away"))
    body = client.get(f"/api/item/{photo}", headers=OWNER).json()
    assert "dimensions" not in body
    w, h = body["shape"]
    assert abs(w / h - 400 / 300) < 0.01
