# SPDX-License-Identifier: AGPL-3.0-or-later
import datetime as dt
import random

from synthetic import write_photo, write_video

from homepix_server.media.fingerprint import quick_hash
from homepix_server.media.photos import IMAGE_EXTS, load_photo
from homepix_server.media.video import video_frame, video_meta


def test_jpeg_and_heic_open(tmp_path):
    rng = random.Random(1)
    for name in ("a.jpg", "b.heic"):
        write_photo(tmp_path / name, dt.datetime(2020, 5, 1), rng, size=(120, 80))
        img = load_photo(tmp_path / name, 1024)
        assert img.size == (120, 80)
        assert img.mode == "RGB"
    assert {".jpg", ".heic", ".dng"} <= IMAGE_EXTS


def test_a_rotated_photo_comes_out_the_right_way_up(tmp_path):
    write_photo(tmp_path / "r.jpg", None, random.Random(2), size=(120, 80), orientation=6)
    assert load_photo(tmp_path / "r.jpg", 1024).size == (80, 120)


def test_a_big_photo_is_decoded_smaller(tmp_path):
    write_photo(tmp_path / "big.jpg", None, random.Random(3), size=(3000, 2000))
    assert max(load_photo(tmp_path / "big.jpg", 640).size) == 640


def test_a_video_has_a_length_and_a_frame(tmp_path):
    write_video(tmp_path / "v.mp4", random.Random(4), frames=20)
    meta = video_meta(tmp_path / "v.mp4")
    assert abs(meta["duration"] - 2.0) < 0.3
    frame = video_frame(tmp_path / "v.mp4", 256)
    assert frame is not None
    assert max(frame.size) <= 256


def test_the_fingerprint_is_stable_and_follows_the_content(tmp_path):
    p = tmp_path / "a.jpg"
    write_photo(p, None, random.Random(5))
    first = quick_hash(p, p.stat().st_size)
    assert quick_hash(p, p.stat().st_size) == first
    write_photo(p, None, random.Random(6))
    assert quick_hash(p, p.stat().st_size) != first


def test_a_camera_jpeg_for_the_screen_decodes_at_half_size(tmp_path):
    # 4,032 px halves to 2,016: just under the screen image's 2,048, so it decodes at a quarter of the pixels
    from PIL import Image

    path = tmp_path / "IMG.jpg"
    write_photo(path, dt.datetime(2024, 5, 1), random.Random(1), size=(4032, 3024))
    opened = []
    real_open = Image.open

    def spy(p, *a, **k):
        img = real_open(p, *a, **k)
        opened.append(img)
        return img

    Image.open = spy
    try:
        out = load_photo(path, 2048)
    finally:
        Image.open = real_open
    assert out.size == (2016, 1512)
    assert opened[0].size == (2016, 1512)  # the decoder itself worked at half size


def test_the_screen_image_is_quick_to_encode(tmp_path, monkeypatch):
    from homepix_server import views

    saved = {}
    monkeypatch.setattr(views, "_atomic_save", lambda img, target, fmt, **kw: saved.update(kw) or target)
    path = tmp_path / "IMG.jpg"
    write_photo(path, dt.datetime(2024, 5, 1), random.Random(1), size=(800, 600))
    views.screen(path, "ab" * 20, tmp_path / "views")
    assert saved["method"] == 0  # WebP's fastest: ~50 ms instead of ~250 ms, about 5% bigger


def test_photo_size_is_the_whole_photo_turned_upright(tmp_path):
    import datetime as dt
    import random

    from synthetic import write_photo

    from homepix_server.media.photos import load_photo, photo_size

    p = tmp_path / "IMG_1.jpg"
    write_photo(p, dt.datetime(2024, 5, 1), random.Random(1), size=(2000, 1500))
    assert photo_size(p) == (2000, 1500)
    assert max(load_photo(p, 640).size) <= 640  # (decoded small; its size is still the whole photo's)
    q = tmp_path / "IMG_2.jpg"
    write_photo(q, dt.datetime(2024, 5, 1), random.Random(2), size=(2000, 1500), orientation=6)
    assert photo_size(q) == (1500, 2000)
