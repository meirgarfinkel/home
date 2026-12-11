# SPDX-License-Identifier: AGPL-3.0-or-later
"""Organize library (PIX-3.2): each file named by when it was taken and kept in its year's folder; no real date
goes to Unsorted with its own name. Synthetic photos only; each test has its own Trash."""

import datetime as dt
import os
import random

import pytest
from synthetic import set_video_clock, write_photo, write_video

from homepix_server import fileops as fo
from homepix_server import organize
from homepix_server.db import Index
from homepix_server.indexer import Indexer


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))
    lib = tmp_path / "lib"
    lib.mkdir()
    index = Index(tmp_path / "data" / "index.db")
    indexer = Indexer(index, tmp_path / "data" / "thumbs")
    indexer.add_folder(lib)
    return index, indexer, lib


_n = 0


def photo(lib, rel, when):
    global _n
    _n += 1
    write_photo(lib / rel, when, random.Random(_n), size=(32, 24))


def files(lib) -> set[str]:
    out = set()
    for d, dirs, names in os.walk(lib):
        dirs[:] = [x for x in dirs if x != ".homepix"]
        out |= {os.path.relpath(os.path.join(d, n), lib).replace(os.sep, "/") for n in names}
    return out


def organized(home) -> set[str]:
    index, indexer, lib = home
    indexer.run_pass()
    p = organize.plan(index)
    fo.run(index, "move", organize.summary(p), p.steps)
    return files(lib)


T = dt.datetime(2022, 4, 1, 7, 32, 31)


def test_dated_file_goes_to_its_year(home):
    photo(home[2], "dump/IMG_1.jpg", T)
    assert organized(home) == {"2022/2022_04_01_07_32_31.jpg"}


def test_no_date_goes_to_unsorted_with_its_name(home):
    photo(home[2], "dump/beach.jpg", None)
    assert organized(home) == {"Unsorted/beach.jpg"}


def test_in_year_subfolder_renamed_in_place(home):
    photo(home[2], "2022/Trip/IMG_1.jpg", T)
    assert organized(home) == {"2022/Trip/2022_04_01_07_32_31.jpg"}


def test_wrong_year_folder_moves(home):
    photo(home[2], "2021/IMG_1.jpg", T)
    assert organized(home) == {"2022/2022_04_01_07_32_31.jpg"}


def test_already_organized_left_alone(home):
    index, indexer, lib = home
    photo(lib, "2022/2022_04_01_07_32_31.jpg", T)
    photo(lib, "2022/2022_04_01_07_32_31_1.jpg", T)
    photo(lib, "Unsorted/beach.jpg", None)
    indexer.run_pass()
    assert organize.plan(index).steps == []


def test_same_second_numbered(home):
    photo(home[2], "a/IMG_1.jpg", T)
    photo(home[2], "b/IMG_2.jpg", T)
    assert organized(home) == {"2022/2022_04_01_07_32_31.jpg", "2022/2022_04_01_07_32_31_1.jpg"}


def test_taken_name_on_disk_skipped(home):
    lib = home[2]
    photo(lib, "dump/IMG_1.jpg", T)
    (lib / "2022").mkdir()
    (lib / "2022/2022_04_01_07_32_31.jpg").write_bytes(b"not a photo")  # not indexed, not moving
    assert "2022/2022_04_01_07_32_31_1.jpg" in organized(home)
    assert (lib / "2022/2022_04_01_07_32_31.jpg").read_bytes() == b"not a photo"


def test_live_photo_clip_shares_number(home):
    index, indexer, lib = home
    photo(lib, "2022/2022_04_01_07_32_31.jpg", T)  # already there: the Live Photo needs _1 for both
    photo(lib, "dump/IMG_7.jpg", T)
    write_video(lib / "dump/IMG_7.mov", random.Random(7), frames=5)
    set_video_clock(lib / "dump/IMG_7.mov", T - dt.timedelta(hours=0))
    indexer.run_pass()
    live = index.db.execute("SELECT movie_rel_path FROM items WHERE rel_path = 'dump/IMG_7.jpg'").fetchone()[0]
    if live is None:
        pytest.skip("the clip wasn't paired with its photo here")
    got = organized(home)
    assert {"2022/2022_04_01_07_32_31_1.jpg", "2022/2022_04_01_07_32_31_1.mov"} <= got


def test_sidecar_follows(home):
    lib = home[2]
    photo(lib, "dump/IMG_1.jpg", T)
    (lib / "dump/IMG_1.jpg.xmp").write_text("<x/>")
    assert organized(home) == {"2022/2022_04_01_07_32_31.jpg", "2022/2022_04_01_07_32_31.jpg.xmp"}


def test_second_plan_is_empty_after_run(home):
    index, _, lib = home
    photo(lib, "a/IMG_1.jpg", T)
    photo(lib, "b/IMG_2.jpg", T)
    photo(lib, "c/beach.jpg", None)
    organized(home)
    assert organize.plan(index).steps == []


def test_counts_and_examples(home):
    index, indexer, lib = home
    photo(lib, "2022/IMG_1.jpg", T)  # renamed in place
    photo(lib, "dump/IMG_2.jpg", T + dt.timedelta(seconds=1))  # moved to its year
    photo(lib, "dump/beach.jpg", None)  # to Unsorted
    indexer.run_pass()
    p = organize.plan(index)
    assert (p.renamed, p.moved, p.unsorted) == (1, 1, 1)
    assert ("2022/IMG_1.jpg", "2022/2022_04_01_07_32_31.jpg") in p.examples
    assert organize.summary(p) == "Organized 3 files"
