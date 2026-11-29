# SPDX-License-Identifier: AGPL-3.0-or-later
import datetime as dt
import hashlib
import io
import os
import random

import pytest
from PIL import Image
from starlette.testclient import TestClient
from synthetic import write_photo, write_video

from home_core.helper import HelperStatus
from home_core.launch import LaunchContext
from home_core.places import Places
from homepix_server.app import create_app
from homepix_server.db import Index
from homepix_server.indexer import Indexer

OWNER = {"Host": "localhost:47250"}
OWNER_POST = OWNER | {"Origin": "http://localhost:47250"}
TAILNET = "homepix.tail1.ts.net"
VISITOR = {"Host": TAILNET, "Home-Helper-Secret": "s", "Origin": f"https://{TAILNET}"}


class Launcher:
    def __init__(self):
        self.calls = []

    def open(self, path):
        self.calls.append(("open", path))

    def show(self, path):
        self.calls.append(("show", path))


def tree_hash(root):
    h = hashlib.sha1()
    for dirpath, dirnames, filenames in sorted(os.walk(root)):
        dirnames.sort()
        for name in sorted(filenames):
            with open(os.path.join(dirpath, name), "rb") as f:
                h.update(name.encode() + f.read())
    return h.hexdigest()


@pytest.fixture
def built(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME_DATA_DIR", str(tmp_path / "data"))
    lib = tmp_path / "Pictures"
    rng = random.Random(5)
    write_photo(lib / "big.jpg", dt.datetime(2024, 5, 1), rng, size=(3000, 2000), orientation=6)
    write_photo(lib / "phone.heic", dt.datetime(2024, 5, 2), rng, size=(1200, 900))
    write_video(lib / "clip.mp4", rng, frames=30)
    index = Index(tmp_path / "data" / "index.db")
    indexer = Indexer(index, tmp_path / "data" / "thumbs")
    indexer.add_folder(lib)
    indexer.run_pass()
    launcher = Launcher()
    ctx = LaunchContext(
        places=Places("homepix"), helper=type("H", (), {"status": HelperStatus("off")})(), secret="s",
        port=47250, tailnet_host=lambda: TAILNET,
    )  # fmt: skip
    app = create_app(
        ctx, None, index=index, indexer=indexer, thumbs_dir=indexer.thumbs_dir,
        views_dir=tmp_path / "data" / "views", launcher=launcher,
    )  # fmt: skip
    return lib, index, TestClient(app, client=("127.0.0.1", 50000)), launcher


def find(index, rel):
    for m, _ in index.months():
        for i in index.month_items(m).ids:
            ref = index.item(i)
            if ref.rel_path == rel:
                return ref
    raise KeyError(rel)


def test_the_screen_image_is_at_most_2048_and_the_right_way_up(built):
    lib, index, client, _ = built
    ref = find(index, "big.jpg")
    r = client.get(f"/media/{ref.id}/screen/{ref.fingerprint}", headers=OWNER)
    assert r.status_code == 200
    assert r.headers["cache-control"] == "public, max-age=31536000, immutable"
    img = Image.open(io.BytesIO(r.content))
    assert img.size == (1365, 2048)  # 3000×2000, turned a quarter (orientation 6), fitted in 2,048


def test_an_old_fingerprint_is_not_found(built):
    lib, index, client, _ = built
    ref = find(index, "big.jpg")
    assert client.get(f"/media/{ref.id}/screen/{'0' * 40}", headers=OWNER).status_code == 404


def test_heic_is_shown_as_jpeg_and_a_jpeg_as_itself(built):
    lib, index, client, _ = built
    heic, jpeg = find(index, "phone.heic"), find(index, "big.jpg")
    full = client.get(f"/media/{heic.id}/full/{heic.fingerprint}", headers=OWNER)
    assert full.headers["content-type"] == "image/jpeg"
    assert Image.open(io.BytesIO(full.content)).size == (1200, 900)
    original = client.get(f"/media/{jpeg.id}/full/{jpeg.fingerprint}", headers=OWNER)
    assert original.content == (lib / "big.jpg").read_bytes()


def test_a_video_is_served_as_it_is_with_byte_ranges(built):
    lib, index, client, _ = built
    ref = find(index, "clip.mp4")
    r = client.get(f"/media/{ref.id}/video", headers=OWNER | {"Range": "bytes=0-99"})
    assert r.status_code == 206
    assert r.content == (lib / "clip.mp4").read_bytes()[:100]
    assert r.headers["content-type"] == "video/mp4"
    frame = client.get(f"/media/{ref.id}/screen/{ref.fingerprint}", headers=OWNER)
    assert frame.status_code == 200  # a video's screen image is its frame


def test_download_is_the_original(built):
    lib, index, client, _ = built
    ref = find(index, "phone.heic")
    r = client.get(f"/media/{ref.id}/download", headers=OWNER)
    assert r.content == (lib / "phone.heic").read_bytes()
    assert 'filename="phone.heic"' in r.headers["content-disposition"]


def test_nothing_in_the_library_changes(built):
    lib, index, client, _ = built
    before = tree_hash(lib)
    for rel in ("big.jpg", "phone.heic", "clip.mp4"):
        ref = find(index, rel)
        client.get(f"/media/{ref.id}/screen/{ref.fingerprint}", headers=OWNER)
        client.get(f"/media/{ref.id}/full/{ref.fingerprint}", headers=OWNER)
    assert tree_hash(lib) == before


def test_an_unplugged_photo_says_so(built):
    lib, index, client, _ = built
    ref = find(index, "phone.heic")
    lib.rename(lib.with_name("away"))
    r = client.get(f"/media/{ref.id}/full/{ref.fingerprint}", headers=OWNER)
    assert r.status_code == 404
    assert "This photo's drive is unplugged." in r.text


def test_a_screen_image_made_before_still_shows_when_unplugged(built):
    lib, index, client, _ = built
    ref = find(index, "big.jpg")
    client.get(f"/media/{ref.id}/screen/{ref.fingerprint}", headers=OWNER)
    lib.rename(lib.with_name("away"))
    assert client.get(f"/media/{ref.id}/screen/{ref.fingerprint}", headers=OWNER).status_code == 200


def test_open_and_show_are_for_the_owner_on_the_computer(built):
    lib, index, client, launcher = built
    ref = find(index, "big.jpg")
    assert client.post(f"/api/item/{ref.id}/open", headers=VISITOR).status_code == 403
    assert client.post(f"/api/item/{ref.id}/open", headers=OWNER_POST).status_code == 200
    assert client.post(f"/api/item/{ref.id}/show", headers=OWNER_POST).status_code == 200
    target = (lib / "big.jpg").resolve()
    assert launcher.calls == [("open", target), ("show", target)]


@pytest.mark.parametrize("which", ["screen", "full"])
def test_the_same_image_asked_for_at_once_is_made_once_and_every_ask_gets_it(tmp_path, monkeypatch, which):
    # the viewer asks for a photo's screen image from several places at once (beside it, ahead, itself)
    import threading
    import time

    from homepix_server import views
    from homepix_server.media import photos

    path = tmp_path / ("IMG.heic" if which == "full" else "IMG.jpg")
    write_photo(path.with_suffix(".jpg"), dt.datetime(2024, 5, 1), random.Random(1), size=(1200, 900))
    if which == "full":
        path.with_suffix(".jpg").rename(path)  # (read by content: a "HEIC" that's really a JPEG, so it's converted)
    made = []
    real = photos.load_photo

    def slow_load(p, *a, **k):
        made.append(p)
        time.sleep(0.05)  # long enough for the others to arrive meanwhile
        return real(p, *a, **k)

    monkeypatch.setattr(views, "load_photo", slow_load)
    results, errors = [], []

    def ask():
        try:
            out = (
                views.screen(path, "ab" * 20, tmp_path / "views")
                if which == "screen"
                else views.full(path, "ab" * 20, tmp_path / "views")[0]
            )
            results.append(out)
        except Exception as e:  # noqa: BLE001
            errors.append(e)

    threads = [threading.Thread(target=ask) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert errors == []
    assert len(results) == 4 and all(r.is_file() for r in results)
    assert len(made) == 1
