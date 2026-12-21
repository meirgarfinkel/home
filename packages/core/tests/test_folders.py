# SPDX-License-Identifier: Apache-2.0
import subprocess
import sys
from pathlib import Path

import pytest

from home_core import folders
from home_core.folders import PickerUnavailable, Unavailable, pick_folder


def test_the_portal_gives_back_the_chosen_folder_even_with_odd_characters():
    got = folders.portal("Add folder", call=lambda title: (0, ["file:///home/z/Zo%C3%AB%27s%20pics"]))
    assert got == Path("/home/z/Zoë's pics")


def test_cancelling_the_portal_is_no_folder():
    assert folders.portal("Add folder", call=lambda title: (1, [])) is None


def test_a_portal_that_isnt_there_is_unavailable():
    def missing(title):
        raise Unavailable("no portal")

    with pytest.raises(Unavailable):
        folders.portal("Add folder", call=missing)


def fake_run(code, out=""):
    def run(cmd, **kw):
        return subprocess.CompletedProcess(cmd, code, stdout=out, stderr="")

    return run


def test_zenity_gives_the_folder_and_cancel_is_none():
    have = lambda name: f"/usr/bin/{name}"  # noqa: E731
    assert folders.zenity("Add folder", run=fake_run(0, "/home/z/Photos\n"), which=have) == Path("/home/z/Photos")
    assert folders.zenity("Add folder", run=fake_run(1), which=have) is None


def test_zenity_missing_is_unavailable():
    with pytest.raises(Unavailable):
        folders.zenity("Add folder", run=fake_run(0, "/x"), which=lambda name: None)


def test_the_first_way_that_works_is_used():
    def nope(title):
        raise Unavailable("not here")

    assert pick_folder("Add folder", backends=[nope, lambda t: Path("/z")]) == Path("/z")
    assert pick_folder("Add folder", backends=[nope, lambda t: None]) is None


def test_when_nothing_can_show_a_window_it_says_so():
    def nope(title):
        raise Unavailable("not here")

    got = pick_folder("Add folder", backends=[nope, nope])
    assert isinstance(got, PickerUnavailable)
    assert "folder window" in got.reason


@pytest.mark.skipif(sys.platform != "linux", reason="Linux backends")
def test_linux_tries_the_portal_then_zenity_then_kdialog():
    assert [b.__name__ for b in folders.default_backends()] == ["portal", "zenity", "kdialog"]


def test_a_mac_gives_the_folder_without_its_last_slash_and_cancel_is_none():
    have = lambda name: f"/usr/bin/{name}"  # noqa: E731
    seen = []

    def run(cmd, **kw):
        seen.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, stdout="/Users/ann/Pictures/\n", stderr="")

    assert folders.mac("Add folder", run=run, which=have) == Path("/Users/ann/Pictures")
    assert seen[0][0] == "osascript" and seen[0][-1] == "Add folder"  # (the title as an argument, never in code)
    assert folders.mac("Add folder", run=fake_run(1), which=have) is None


def test_a_mac_uses_its_own_folder_window(monkeypatch):
    monkeypatch.setattr(folders.sys, "platform", "darwin")
    assert folders.default_backends() == [folders.mac]


def test_a_typed_folder_is_an_existing_folder_by_its_full_path(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    (tmp_path / "Photos").mkdir()
    (tmp_path / "a.txt").write_text("x")
    assert (
        folders.choose(lambda t: pytest.fail("no window"), "Add", f"  {tmp_path / 'Photos'}/ ") == tmp_path / "Photos"
    )
    assert folders.choose(lambda t: None, "Add", "~/Photos") == tmp_path / "Photos"
    assert folders.choose(lambda t: None, "Add", "Photos") == folders.NotAFolder(
        "Type the folder's whole path, starting with /."
    )
    assert folders.choose(lambda t: None, "Add", str(tmp_path / "Nope")) == folders.NotAFolder(
        f"There's no folder {tmp_path / 'Nope'} on this computer."
    )
    assert folders.choose(lambda t: None, "Add", str(tmp_path / "a.txt")) == folders.NotAFolder(
        f"There's no folder {tmp_path / 'a.txt'} on this computer."
    )
    assert folders.choose(lambda t: tmp_path, "Add", None) == tmp_path  # (nothing typed: the window)
