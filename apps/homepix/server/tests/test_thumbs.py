# SPDX-License-Identifier: AGPL-3.0-or-later
from PIL import Image

from homepix_server import thumbs


def test_both_sizes_are_square_crops_of_the_middle(tmp_path):
    img = Image.new("RGB", (2000, 1000), "white")
    img.paste((255, 0, 0), (500, 0, 1500, 1000))  # a red square in the middle
    thumbs.make(img, "ab12", tmp_path)
    for size in thumbs.SIZES:
        path = thumbs.path(tmp_path, "ab12", size)
        assert path.parent.name == "ab"
        with Image.open(path) as t:
            assert t.size == (size, size)
            r, g, b = t.convert("RGB").getpixel((size // 2, size // 2))
            assert r > 200 and g < 60
            r, g, b = t.convert("RGB").getpixel((2, 2))
            assert r > 200 and g < 60  # the crop is the middle: red to the edges


def test_a_small_picture_isnt_blown_up(tmp_path):
    thumbs.make(Image.new("RGB", (100, 80), "blue"), "cd34", tmp_path)
    with Image.open(thumbs.path(tmp_path, "cd34", 640)) as t:
        assert t.size == (80, 80)


def test_exists_says_whether_both_are_there(tmp_path):
    assert not thumbs.exists(tmp_path, "ef56")
    thumbs.make(Image.new("RGB", (300, 300)), "ef56", tmp_path)
    assert thumbs.exists(tmp_path, "ef56")
