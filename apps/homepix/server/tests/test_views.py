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


def month_of(index, item_id):
    for m, _ in index.months():
        if item_id in index.month_items(m).ids:
            return f"{m // 100:04d}-{m % 100:02d}"
    raise AssertionError("not in any month")


def test_the_month_list_carries_each_items_shape(built):
    # the viewer draws the photo's exact rectangle at once, without waiting for its info
    lib, index, client, _ = built
    big = find(index, "big.jpg").id
    body = client.get(f"/api/timeline/{month_of(index, big)}", headers=OWNER).json()
    i = body["ids"].index(big)
    w, h = body["shapes"][2 * i], body["shapes"][2 * i + 1]
    assert len(body["shapes"]) == 2 * len(body["ids"])
    assert h > w and abs(w / h - 2000 / 3000) < 0.01  # turned upright (orientation 6)


def size_of(response):
    return Image.open(io.BytesIO(response.content)).size


def test_a_photo_comes_in_three_sizes_with_the_same_shape(built):
    lib, index, client, _ = built
    big = find(index, "big.jpg").id
    fp = index.item(big).fingerprint
    sizes = {s: size_of(client.get(f"/media/{big}/screen/{fp}?size={s}", headers=OWNER)) for s in (480, 1440, 2048)}
    assert max(sizes[480]) == 480 and max(sizes[1440]) == 1440 and max(sizes[2048]) in (2000, 2048)
    ratio = sizes[2048][0] / sizes[2048][1]
    for w, h in sizes.values():
        assert abs(w / h - ratio) < 0.01
    assert size_of(client.get(f"/media/{big}/screen/{fp}", headers=OWNER)) == sizes[2048]  # the default
    assert client.get(f"/media/{big}/screen/{fp}?size=999", headers=OWNER).status_code == 404


def test_previews_are_made_while_indexing_and_served_without_reading_the_photo(built, monkeypatch):
    from homepix_server import views

    lib, index, client, _ = built
    big = find(index, "big.jpg").id
    fp = index.item(big).fingerprint
    monkeypatch.setattr(views, "load_photo", lambda *a, **k: (_ for _ in ()).throw(AssertionError("decoded")))
    r = client.get(f"/media/{big}/screen/{fp}?size=480", headers=OWNER)
    assert r.status_code == 200 and max(size_of(r)) == 480


def test_photos_indexed_before_previews_existed_get_them_on_the_next_pass(built, tmp_path):
    lib, index, client, _ = built
    previews = list((tmp_path / "data" / "views").rglob("*-480.webp"))
    assert len(previews) == 3  # the photo, the HEIC and the video
    for p in previews:
        p.unlink()
    indexer = Indexer(index, tmp_path / "data" / "thumbs")
    indexer.run_pass()
    assert len(list((tmp_path / "data" / "views").rglob("*-480.webp"))) == 3


def test_download_smaller_is_a_2048_jpeg_upright_with_its_date(built):
    import io

    from PIL import Image

    lib, index, client, _ = built
    ref = find(index, "big.jpg")  # 3000 × 2000 stored, shown turned a quarter (orientation 6)
    r = client.get(f"/media/{ref.id}/download?size=2048", headers=OWNER)
    assert r.status_code == 200 and r.headers["content-type"] == "image/jpeg"
    assert 'filename="big.jpg"' in r.headers["content-disposition"]
    with Image.open(io.BytesIO(r.content)) as im:
        assert im.size == (1365, 2048)  # upright, the long side 2,048
        exif = im.getexif()
        assert exif.get(0x0112, 1) == 1  # (turned already: no orientation left to apply)
        assert exif.get_ifd(0x8769).get(0x9003) == "2024:05:01 00:00:00"  # its date kept


def test_download_smaller_of_a_heic_is_named_jpg(built):
    lib, index, client, _ = built
    ref = find(index, "phone.heic")
    r = client.get(f"/media/{ref.id}/download?size=2048", headers=OWNER)
    assert r.headers["content-type"] == "image/jpeg" and 'filename="phone.jpg"' in r.headers["content-disposition"]


def test_download_smaller_of_a_video_is_the_original(built):
    lib, index, client, _ = built
    ref = find(index, "clip.mp4")
    r = client.get(f"/media/{ref.id}/download?size=2048", headers=OWNER)
    assert r.content == (lib / "clip.mp4").read_bytes()
