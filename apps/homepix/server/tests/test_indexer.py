# SPDX-License-Identifier: AGPL-3.0-or-later
import datetime as dt
import hashlib
import os
import random
import shutil

import pytest
from synthetic import make_library, set_video_clock, write_photo, write_video

from homepix_server import indexer as indexing
from homepix_server import portable, thumbs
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
    old_fp = index.known(lib_id)[rel].fingerprint
    write_photo(p, dt.datetime(2019, 1, 1), random.Random(77), size=(200, 150))
    indexer.run_pass()
    new_fp = index.known(lib_id)[rel].fingerprint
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


# --- from the final review ---------------------------------------------------------------------------


def kinds_of(index):
    return "".join(index.month_items(m).kinds for m, _ in index.months())


def test_live_photos_stay_live_on_every_pass(setup):
    lib, info, index, indexer = setup
    indexer.add_folder(lib)
    for _ in range(3):
        indexer.run_pass()
        assert kinds_of(index).count("l") == len(info.live)


def test_files_with_the_same_name_are_all_kept(tmp_path):
    lib = tmp_path / "lib"
    rng = random.Random(3)
    when = dt.datetime(2024, 5, 1, 12)
    write_photo(lib / "IMG_1.JPG", when, rng)
    write_photo(lib / "IMG_1.HEIC", when, rng)  # the same shot in two formats
    write_video(lib / "IMG_1.MOV", rng)  # its Live Photo movie
    write_video(lib / "V.mp4", rng)
    write_video(lib / "V.MOV", rng)
    index = Index(tmp_path / "index.db")
    indexer = Indexer(index, tmp_path / "thumbs")
    indexer.add_folder(lib)
    indexer.run_pass()
    kinds = kinds_of(index)
    assert sorted(kinds) == sorted("lpvv")  # HEIC + MOV live, the JPEG, and both videos


def test_a_motion_clip_is_paired_even_after_indexing_was_interrupted(tmp_path, monkeypatch):
    lib = tmp_path / "lib"
    rng = random.Random(9)
    when = dt.datetime(2024, 7, 1, 9, 30, 5)
    write_photo(lib / "IMG_A.jpg", when, rng)
    clip = lib / "clip.mp4"
    write_video(clip, rng, frames=15)
    set_video_clock(clip, when.astimezone().astimezone(dt.UTC).replace(tzinfo=None) + dt.timedelta(seconds=1))
    index = Index(tmp_path / "index.db")
    indexer = Indexer(index, tmp_path / "thumbs")
    indexer.add_folder(lib)
    monkeypatch.setattr("homepix_server.indexer.BATCH", 1)
    calls = {"n": 0}
    real = indexer._read

    def read_then_quit(*a):
        calls["n"] += 1
        if calls["n"] == 1:
            indexer._stop.set()  # homepix quits while the first file is read; the clip waits for next time
        return real(*a)

    monkeypatch.setattr(indexer, "_read", read_then_quit)
    indexer.run_pass()
    monkeypatch.setattr(indexer, "_read", real)
    indexer._stop.clear()
    indexer.run_pass()  # started again
    assert index.month_items(202407).kinds == "l"


def test_read_errors_from_a_drive_that_went_away_are_tried_again(setup, monkeypatch):
    lib, info, index, indexer = setup
    indexer.add_folder(lib)
    from homepix_server.media import fingerprint

    real = fingerprint.quick_hash
    calls = {"n": 0}

    def flaky(path, size):
        calls["n"] += 1
        if calls["n"] > 10:
            raise OSError(5, "Input/output error")
        return real(path, size)

    monkeypatch.setattr("homepix_server.indexer.quick_hash", flaky)
    indexer.run_pass()
    monkeypatch.setattr("homepix_server.indexer.quick_hash", real)
    indexer.run_pass()
    assert sum(c for _, c in index.months()) == info.items
    assert index.unreadable_count() == len(info.unreadable)


def test_a_library_that_vanishes_while_being_read_is_offline_not_unreadable(setup, monkeypatch):
    lib, info, index, indexer = setup
    indexer.add_folder(lib)
    away = lib.with_name("gone")
    real = indexer._read
    calls = {"n": 0}

    def unplug_midway(g, rel, st, root):
        calls["n"] += 1
        if calls["n"] == 5:
            lib.rename(away)  # the drive is pulled out
        return real(g, rel, st, root)

    monkeypatch.setattr(indexer, "_read", unplug_midway)
    indexer.run_pass()
    assert indexer.status.offline
    assert index.unreadable_count() == 0
    away.rename(lib)
    monkeypatch.setattr(indexer, "_read", real)
    indexer.run_pass()
    assert sum(c for _, c in index.months()) == info.items


def test_an_unexpected_error_doesnt_stop_indexing(setup, monkeypatch):
    lib, info, index, indexer = setup
    indexer.add_folder(lib)
    monkeypatch.setattr(index, "upsert", lambda *a: (_ for _ in ()).throw(RuntimeError("disk full")))
    indexer.start()
    try:
        end = dt.datetime.now() + dt.timedelta(seconds=10)
        while indexer.status.state != "error" and dt.datetime.now() < end:
            __import__("time").sleep(0.05)
        assert indexer.status.state == "error"
        assert "disk full" in indexer.status.message
        monkeypatch.undo()
        indexer.rescan()
        end = dt.datetime.now() + dt.timedelta(seconds=30)
        while sum(c for _, c in index.months()) < info.items and dt.datetime.now() < end:
            __import__("time").sleep(0.05)
        assert sum(c for _, c in index.months()) == info.items
    finally:
        indexer.stop()


def test_adding_a_folder_says_at_once_that_its_being_looked_through(setup):
    lib, info, index, indexer = setup
    indexer.add_folder(lib)
    assert (indexer.status.state, indexer.status.scanning) == ("indexing", "Pictures")
    indexer.run_pass()
    assert (indexer.status.state, indexer.status.scanning) == ("idle", None)


def test_a_hidden_folder_is_never_added(setup):
    lib, info, index, indexer = setup
    assert indexer.add_folder(lib / ".private").result == "hidden"
    assert index.libraries() == []


def test_a_folder_removed_while_being_read_is_forgotten_without_an_error(setup, monkeypatch):
    lib, info, index, indexer = setup
    indexer.add_folder(lib)
    real = indexer._read
    calls = {"n": 0}

    def remove_midway(g, rel, st, root):
        calls["n"] += 1
        if calls["n"] == 5:
            with indexer.held:  # as the Remove request does
                index.remove_library(index.libraries()[0].id)
        return real(g, rel, st, root)

    monkeypatch.setattr(indexer, "_read", remove_midway)
    indexer.run_pass()
    assert index.libraries() == []
    assert sum(c for _, c in index.months()) == 0
    assert indexer.status.state == "idle"


def test_a_left_out_folder_is_not_read_and_not_forgotten(setup):
    lib, info, index, indexer = setup
    indexer.add_folder(lib)
    indexer.run_pass()
    lib_id = index.libraries()[0].id
    year = sorted(p.name for p in lib.iterdir() if p.is_dir() and not p.name.startswith("."))[0]
    old = sorted((lib / year).rglob("*.jpg"))[0]
    index.leave_out(lib_id, year)
    hidden = index.hidden_count(lib_id, year)
    assert hidden > 0
    write_photo(lib / year / "NEW_1.jpg", dt.datetime(2011, 6, 1, 12, 0, 0), random.Random(99), size=(64, 48))
    old.unlink()
    indexer.run_pass()
    rel = lambda p: p.relative_to(lib).as_posix()  # noqa: E731
    known = index.known(lib_id)
    assert f"{year}/NEW_1.jpg" not in known  # nothing read there
    assert rel(old) in known  # nothing forgotten
    assert index.hidden_count(lib_id, year) == hidden
    assert index.bring_back(lib_id, year)
    indexer.run_pass()
    assert index.item_at(lib_id, f"{year}/NEW_1.jpg") is not None
    assert index.item_at(lib_id, rel(old)) is None


def test_a_library_folder_copied_to_another_computer_isnt_read_again(setup, tmp_path, monkeypatch):
    lib, info, index, indexer = setup
    indexer.add_folder(lib)
    indexer.run_pass()
    assert portable.Keeper(index).keep() == [index.libraries()[0].id]

    copy = tmp_path / "other computer" / "Pictures"
    shutil.copytree(lib, copy)  # (times kept, as a copy to a drive or another computer keeps them)
    other = Index(tmp_path / "other" / "index.db")
    again = Indexer(other, tmp_path / "other" / "thumbs")
    read = []
    real = indexing.quick_hash
    monkeypatch.setattr(indexing, "quick_hash", lambda p, size: read.append(p) or real(p, size))
    again.add_folder(copy)
    again.run_pass()
    assert sorted(p.name for p in read) == sorted(p.name for p in info.unreadable)  # (only those: tried again)
    assert sum(c for _, c in other.months()) == info.items
    for month, _ in other.months():
        for fp in other.month_items(month).fingerprints:
            assert thumbs.exists(again.thumbs_dir, fp)  # (made again by the previews pass)
