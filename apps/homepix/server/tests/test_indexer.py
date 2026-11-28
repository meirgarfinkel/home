# SPDX-License-Identifier: AGPL-3.0-or-later
import datetime as dt
import hashlib
import os
import random

import pytest
from synthetic import make_library, set_video_clock, write_photo, write_video

from homepix_server import thumbs
from homepix_server.db import Index
from homepix_server.indexer import Indexer


def tree_hash(root):
    h = hashlib.sha1()
    for dirpath, dirnames, filenames in sorted(os.walk(root)):
        dirnames.sort()
        for name in sorted(filenames):
            p = os.path.join(dirpath, name)
            st = os.stat(p)
            h.update(f"{p}:{st.st_size}:{st.st_mtime_ns}".encode())
            with open(p, "rb") as f:
                h.update(f.read())
    return h.hexdigest()


@pytest.fixture
def setup(tmp_path):
    lib = tmp_path / "Pictures"
    info = make_library(lib, 40, seed=5)
    index = Index(tmp_path / "data" / "index.db")
    indexer = Indexer(index, tmp_path / "data" / "thumbs")
    return lib, info, index, indexer


def test_a_folder_is_indexed_with_thumbnails_and_nothing_hidden(setup):
    lib, info, index, indexer = setup
    before = tree_hash(lib)
    assert indexer.add_folder(lib).result == "added"
    indexer.run_pass()
    assert sum(c for _, c in index.months()) == info.items
    assert index.unreadable_count() == len(info.unreadable)
    known = index.known(index.libraries()[0].id)
    assert not [p for p in known if p.startswith(".private")]
    assert tree_hash(lib) == before  # nothing in the library changed
    status = indexer.status
    assert status.state == "idle" and status.unreadable == len(info.unreadable)


def test_every_readable_item_has_its_thumbnails(setup):
    lib, info, index, indexer = setup
    indexer.add_folder(lib)
    indexer.run_pass()
    for month, _ in index.months():
        for fp in index.month_items(month).fingerprints:
            assert thumbs.exists(indexer.thumbs_dir, fp)


def test_a_live_photo_is_one_item(setup):
    lib, info, index, indexer = setup
    indexer.add_folder(lib)
    indexer.run_pass()
    kinds = "".join(index.month_items(m).kinds for m, _ in index.months())
    assert kinds.count("l") == len(info.live)
    assert kinds.count("v") == len(info.videos)


def test_a_short_clip_at_a_photos_moment_is_its_motion(tmp_path):
    lib = tmp_path / "lib"
    rng = random.Random(9)
    when = dt.datetime(2024, 7, 1, 9, 30, 5)
    write_photo(lib / "IMG_A.jpg", when, rng)
    clip = lib / "clip.mp4"  # no date in its name: its clock decides
    write_video(clip, rng, frames=15)
    set_video_clock(clip, when.astimezone().astimezone(dt.UTC).replace(tzinfo=None) + dt.timedelta(seconds=1))
    index = Index(tmp_path / "index.db")
    indexer = Indexer(index, tmp_path / "thumbs")
    indexer.add_folder(lib)
    indexer.run_pass()
    items = index.month_items(202407)
    assert items.kinds == "l"


def test_an_unplugged_library_keeps_its_photos_and_comes_back_without_redoing_anything(setup):
    lib, info, index, indexer = setup
    indexer.add_folder(lib)
    indexer.run_pass()
    months = index.months()
    some_fp = index.month_items(months[0][0]).fingerprints[0]
    made = thumbs.path(indexer.thumbs_dir, some_fp, 256).stat().st_mtime_ns

    away = lib.with_name("Pictures-away")
    lib.rename(away)
    indexer.run_pass()
    assert index.months() == months
    assert [(o.label, o.count) for o in indexer.status.offline] == [("Pictures", info.items)]

    away.rename(lib)
    indexer.run_pass()
    assert index.months() == months
    assert indexer.status.offline == []
    assert thumbs.path(indexer.thumbs_dir, some_fp, 256).stat().st_mtime_ns == made


def test_an_emptied_mount_point_isnt_taken_as_deleted_photos(setup):
    lib, info, index, indexer = setup
    indexer.add_folder(lib)
    indexer.run_pass()
    months = index.months()
    hidden_away = lib.with_name("hold")
    hidden_away.mkdir()
    for child in list(lib.iterdir()):
        child.rename(hidden_away / child.name)  # the folder is still there but empty: an unmounted drive
    indexer.run_pass()
    assert index.months() == months
    assert indexer.status.offline


def test_a_deleted_file_is_removed_on_the_next_pass(setup):
    lib, info, index, indexer = setup
    indexer.add_folder(lib)
    indexer.run_pass()
    total = sum(c for _, c in index.months())
    info.photos[0].unlink()
    indexer.run_pass()
    assert sum(c for _, c in index.months()) == total - 1


def test_a_changed_photo_gets_new_thumbnails(setup):
    lib, info, index, indexer = setup
    indexer.add_folder(lib)
    indexer.run_pass()
    p = info.photos[0]
    rel = p.relative_to(lib).as_posix()
    lib_id = index.libraries()[0].id
    old_fp = index.known(lib_id)[rel][2]
    write_photo(p, dt.datetime(2019, 1, 1), random.Random(77), size=(200, 150))
    indexer.run_pass()
    new_fp = index.known(lib_id)[rel][2]
    assert new_fp != old_fp
    assert thumbs.exists(indexer.thumbs_dir, new_fp)


def test_folders_arent_added_twice_or_inside_each_other(setup):
    lib, info, index, indexer = setup
    assert indexer.add_folder(lib).result == "added"
    again = indexer.add_folder(lib)
    assert (again.result, again.label) == ("already", "Pictures")
    inside = indexer.add_folder(lib / "2015")
    assert (inside.result, inside.label) == ("overlaps", "Pictures")
    around = indexer.add_folder(lib.parent)
    assert (around.result, around.label) == ("overlaps", "Pictures")


def test_the_thread_indexes_on_its_own_and_stops(setup):
    lib, info, index, indexer = setup
    indexer.start()
    try:
        indexer.add_folder(lib)
        end = dt.datetime.now() + dt.timedelta(seconds=30)
        while sum(c for _, c in index.months()) < info.items and dt.datetime.now() < end:
            __import__("time").sleep(0.05)
        assert sum(c for _, c in index.months()) == info.items
    finally:
        indexer.stop()
