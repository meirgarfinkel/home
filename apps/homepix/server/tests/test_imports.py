# SPDX-License-Identifier: AGPL-3.0-or-later
# An import's settings: what can be saved (in words, when not), and why one waits.
from dataclasses import replace

import pytest

from homepix_server import drives, imports
from homepix_server.db import ImportRow, Index


@pytest.fixture
def setup(tmp_path):
    lib = tmp_path / "Pictures"
    (lib / "Imported").mkdir(parents=True)
    (tmp_path / "Inbox").mkdir()
    index = Index(tmp_path / "data" / "index.db")
    ref = drives.identify(lib)
    lib_id = index.add_library(ref.drive_id, ref.rel_root, ref.label)
    return tmp_path, index, lib_id


def row(index, lib_id, comes, name="Inbox", into="Imported", **more) -> ImportRow:
    ref = drives.identify(comes)
    return ImportRow(id=None, name=name, from_drive=ref.drive_id, from_rel=ref.rel_root, from_label=ref.label,
                     into_lib=lib_id, into_rel=into, **more)  # fmt: skip


def problem(setup, r):
    tmp, index, _ = setup
    return imports.problem(index, r, tmp / "data")


def test_a_good_import_has_no_problem_and_its_folders(setup):
    tmp, index, lib = setup
    r = row(index, lib, tmp / "Inbox")
    assert problem(setup, r) is None
    assert imports.comes_from(r) == tmp / "Inbox"
    assert imports.goes_into(index, r) == tmp / "Pictures" / "Imported"
    assert imports.goes_into(index, replace(r, tidy=True)) == tmp / "Pictures" / "Imported"  # (its year folders)
    assert imports.waiting(index, r) is None


def test_it_needs_a_name(setup):
    tmp, index, lib = setup
    assert problem(setup, row(index, lib, tmp / "Inbox", name="  ")) == "Give it a name (step 3)."


def test_comes_from_must_exist(setup):
    tmp, index, lib = setup
    r = row(index, lib, tmp / "Inbox")
    (tmp / "Inbox").rmdir()
    assert problem(setup, r) == "Choose the folder new photos arrive in (step 1)."


def test_not_homepixs_own_folder(setup):
    tmp, index, lib = setup
    assert (
        problem(setup, row(index, lib, tmp / "data"))
        == "That's where HomePix keeps its own files. Choose another folder."
    )
    assert problem(setup, row(index, lib, tmp)) == "That's where HomePix keeps its own files. Choose another folder."


def test_not_a_whole_library_folder(setup):
    tmp, index, lib = setup
    assert problem(setup, row(index, lib, tmp / "Pictures")) == (
        "That's your library itself. Choose the folder new photos arrive in."
    )


def test_not_containing_a_library_folder(setup):
    tmp, index, lib = setup
    (tmp / "Outer" / "Pics2").mkdir(parents=True)
    ref = drives.identify(tmp / "Outer" / "Pics2")
    index.add_library(ref.drive_id, ref.rel_root, "Pics2")
    assert (
        problem(setup, row(index, lib, tmp / "Outer"))
        == "That folder holds your library. Choose the folder new photos arrive in."
    )


def test_no_two_imports_on_one_folder(setup):
    tmp, index, lib = setup
    (tmp / "Inbox" / "sub").mkdir()
    index.save_import(row(index, lib, tmp / "Inbox", name="iCloud"))
    for comes in (tmp / "Inbox", tmp / "Inbox" / "sub"):
        assert problem(setup, row(index, lib, comes, name="Other")) == '"iCloud" already imports from that folder.'
    first = index.imports()[0]
    assert problem(setup, first) is None  # (itself, edited)


def test_goes_into_must_be_in_the_library(setup):
    tmp, index, lib = setup
    assert problem(setup, row(index, 999, tmp / "Inbox")) == "Choose where in your library they should go (step 2)."


def test_waiting_says_which_folder_isnt_connected(setup):
    tmp, index, lib = setup
    r = row(index, lib, tmp / "Inbox")
    (tmp / "Pictures" / "Imported").rmdir()
    assert imports.waiting(index, r) == "The library folder it imports into isn't connected. Is its drive plugged in?"
    (tmp / "Inbox").rmdir()
    assert imports.waiting(index, r) == "The folder it imports from isn't connected. Is its drive plugged in?"


def test_a_comes_from_inside_the_library_is_reported(setup):
    tmp, index, lib = setup
    (tmp / "Pictures" / "Inbox").mkdir()
    r = row(index, lib, tmp / "Pictures" / "Inbox")
    assert imports.inside_library(index, r) == (lib, "Inbox")
    assert imports.inside_library(index, row(index, lib, tmp / "Inbox")) is None
    assert problem(setup, r) is None
