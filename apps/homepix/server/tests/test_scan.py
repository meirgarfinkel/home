# SPDX-License-Identifier: AGPL-3.0-or-later
import os

import pytest
from synthetic import make_library

from homepix_server.media import scan


@pytest.fixture(scope="module")
def library(tmp_path_factory):
    root = tmp_path_factory.mktemp("library")
    return root, make_library(root, 60, seed=3)


def test_every_visible_photo_and_video_is_found(library):
    root, info = library
    result = scan.scan(root)
    found = set(result.files)
    want = {str(p) for p in info.photos + info.videos + info.unreadable}
    want |= {str(p) for pair in info.live for p in pair}
    assert found == want


def test_nothing_in_a_hidden_folder_is_ever_touched(library, monkeypatch):
    root, info = library
    touched = []
    real_stat, real_scandir = os.stat, os.scandir

    def stat(path, *a, **kw):
        touched.append(str(path))
        return real_stat(path, *a, **kw)

    def scandir(path=".", *a, **kw):
        touched.append(str(path))
        return real_scandir(path, *a, **kw)

    monkeypatch.setattr(os, "stat", stat)
    monkeypatch.setattr(os, "scandir", scandir)
    result = scan.scan(root)
    hidden = str(root / ".private")
    assert not [p for p in touched if p.startswith(hidden)]
    assert not [p for p in result.seen | result.unreadable | set(result.files) if p.startswith(hidden)]


def test_a_linked_folder_isnt_followed(tmp_path):
    make_library(tmp_path / "elsewhere", 5, seed=4, hidden=False)
    lib = tmp_path / "lib"
    lib.mkdir()
    (lib / "link").symlink_to(tmp_path / "elsewhere", target_is_directory=True)
    assert scan.scan(lib).files == {}


def test_live_photos_and_sidecars_are_grouped(library):
    root, info = library
    result = scan.scan(root)
    groups = scan.group(sorted(result.files), result.sidecars)
    by_main = {g.main: g for g in groups}
    for photo, movie in info.live:
        g = by_main[str(photo)]
        assert g.kind == "live"
        assert g.movie == str(movie)
        assert str(movie) not in by_main
    for side in info.sidecars:
        owner = by_main[str(side.with_suffix(".jpg"))]
        assert str(side) in owner.sidecars
    videos = {str(v) for v in info.videos}
    assert {g.main for g in groups if g.kind == "video"} == videos


def test_a_stop_request_ends_the_scan(library):
    root, _ = library
    assert scan.scan(root, should_stop=lambda: True) is None


def test_no_file_is_ever_dropped_by_grouping(tmp_path):
    names = ["IMG_1.JPG", "IMG_1.HEIC", "IMG_1.DNG", "IMG_1.MOV", "IMG_1.mp4", "V.mp4", "V.MOV", "solo.jpg"]
    paths = [str(tmp_path / n) for n in names]
    groups = scan.group(paths)
    covered = [g.main for g in groups] + [g.movie for g in groups if g.movie]
    assert sorted(covered) == sorted(paths)
    live = [g for g in groups if g.kind == "live"]
    assert [(g.main, g.movie) for g in live] == [(str(tmp_path / "IMG_1.HEIC"), str(tmp_path / "IMG_1.MOV"))]
