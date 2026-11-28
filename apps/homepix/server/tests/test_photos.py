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
