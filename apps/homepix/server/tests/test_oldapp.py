# SPDX-License-Identifier: AGPL-3.0-or-later
# The old homepix's left-out ("excluded") folders, carried over once per library folder; its file only read.
import os

from synthetic import make_library

from homepix_server import oldapp
from homepix_server.db import Index
from homepix_server.indexer import Indexer


def _setup(tmp_path):
    lib = tmp_path / "Pictures"
    make_library(lib, 12, seed=2)
    index = Index(tmp_path / "data" / "index.db")
    indexer = Indexer(index, tmp_path / "data" / "thumbs")
    indexer.add_folder(lib)
    indexer.run_pass()
    year = sorted(p.name for p in lib.iterdir() if p.is_dir() and not p.name.startswith("."))[0]
    return lib, index, year


def test_old_excluded_folders_are_carried_over_once(tmp_path):
    lib, index, year = _setup(tmp_path)
    old = tmp_path / "settings.json"
    old.write_text('{"folders": [], "excluded": ["%s", "/nowhere/x"]}' % (lib / year))
    os.utime(old, (1_000_000, 1_000_000))
    before = old.read_bytes()
    lib_id = index.libraries()[0].id
    assert oldapp.carry_over_left_out(index, old) == 1
    assert index.left_out(lib_id) == [year]
    assert old.read_bytes() == before and old.stat().st_mtime == 1_000_000
    index.bring_back(lib_id, year)
    assert oldapp.carry_over_left_out(index, old) == 0
    assert index.left_out(lib_id) == []


def test_a_damaged_old_settings_file_is_left_alone(tmp_path):
    lib, index, year = _setup(tmp_path)
    old = tmp_path / "settings.json"
    old.write_bytes(b"\x00{not json")
    assert oldapp.carry_over_left_out(index, old) == 0
    assert old.read_bytes() == b"\x00{not json"
    assert oldapp.carry_over_left_out(index, tmp_path / "missing.json") == 0


def test_a_folder_added_later_gets_the_old_left_out_folders_too(tmp_path):
    lib = tmp_path / "Pictures"
    make_library(lib, 12, seed=2)
    year = sorted(p.name for p in lib.iterdir() if p.is_dir() and not p.name.startswith("."))[0]
    old = tmp_path / "settings.json"
    old.write_text('{"excluded": ["%s"]}' % (lib / year))
    index = Index(tmp_path / "data" / "index.db")
    indexer = Indexer(index, tmp_path / "data" / "thumbs", old_settings=old)
    indexer.add_folder(lib)
    assert index.left_out(index.libraries()[0].id) == [year]
