# SPDX-License-Identifier: AGPL-3.0-or-later
"""The safe filesystem (never replacing a file) and the system Trash (freedesktop.org; the Recycle Bin on
Windows). Every test uses a Trash in its own temporary folder, never the owner's."""

import os
import struct
import subprocess
import urllib.parse
from pathlib import Path

import pytest

from homepix_server import trash
from homepix_server.safefs import copy_file, free_name, move_file, rename_noreplace


@pytest.fixture(autouse=True)
def own_trash(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))
    monkeypatch.setenv("HOMEPIX_RECYCLE_BIN", str(tmp_path / "bin"))


def records(trash_dir: Path) -> list[str]:
    """Where each file in a freedesktop Trash came from, by its info file."""
    out = []
    for info in sorted((trash_dir / "info").glob("*.trashinfo")):
        line = next(x for x in info.read_text().splitlines() if x.startswith("Path="))
        out.append(urllib.parse.unquote(line[5:]))
    return out


def recycled_from(info: Path) -> str:
    data = info.read_bytes()
    (n,) = struct.unpack_from("<i", data, 24)
    return data[28 : 28 + 2 * n].decode("utf-16-le").rstrip("\0")


def test_safefs_never_replaces(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    a.write_text("a")
    b.write_text("b")
    for do in (
        lambda: rename_noreplace(a, b),
        lambda: move_file(a, b, tmp_path / ".p"),
        lambda: copy_file(a, b, tmp_path / ".p"),
    ):
        with pytest.raises(FileExistsError):
            do()
    assert a.read_text() == "a" and b.read_text() == "b" and not (tmp_path / ".p").exists()


def test_a_taken_name_gets_a_number(tmp_path):
    (tmp_path / "IMG_1.jpg").write_text("x")
    assert free_name(tmp_path, "IMG_1.jpg") == "IMG_1_1.jpg"
    assert free_name(tmp_path, "IMG_1.jpg", taken={"IMG_1_1.jpg"}) == "IMG_1_2.jpg"


def test_trash_goes_to_the_desktop_trash_and_restores(tmp_path):
    f = tmp_path / "lib" / "a.jpg"
    f.parent.mkdir()
    f.write_bytes(b"photo")
    went = trash.send(f, trash.reserve(f))
    home = tmp_path / "share" / "Trash"
    assert Path(went).parent == home / "files" and Path(went).read_bytes() == b"photo" and not f.exists()
    assert records(home) == [str(f)]
    trash.restore(went, f)
    assert f.read_bytes() == b"photo" and records(home) == [] and not Path(went).exists()


def test_two_photos_with_the_same_name_in_the_trash(tmp_path):
    a, b = tmp_path / "x" / "a.jpg", tmp_path / "y" / "a.jpg"
    for p in (a, b):
        p.parent.mkdir()
        p.write_bytes(p.parent.name.encode())
    went = [trash.send(p, trash.reserve(p)) for p in (a, b)]
    assert len(set(went)) == 2
    assert sorted(records(tmp_path / "share" / "Trash")) == sorted([str(a), str(b)])


def test_a_file_left_in_the_trash_doesnt_block_trashing_one_of_its_name(tmp_path):
    f = tmp_path / "a.jpg"
    f.write_bytes(b"mine")
    folder, _ = trash.trash_for(f)
    (folder / "files" / "a.jpg").write_bytes(b"left by another program, with no info file")
    went = trash.send(f, trash.reserve(f))
    assert Path(went).name != "a.jpg" and Path(went).read_bytes() == b"mine"
    assert (folder / "files" / "a.jpg").read_bytes().startswith(b"left by")


def test_a_file_on_another_drive_goes_to_that_drives_trash(tmp_path, monkeypatch):
    drive = tmp_path / "drive"
    f = drive / "Pictures" / "a.jpg"
    f.parent.mkdir(parents=True)
    f.write_bytes(b"photo")
    home_dev = os.stat(tmp_path).st_dev
    # the drive is another device: everything under it reports another device number
    monkeypatch.setattr(
        trash, "_device", lambda p: home_dev + 1 if Path(p).resolve().is_relative_to(drive) else home_dev
    )
    went = Path(trash.send(f, trash.reserve(f)))
    assert went.is_relative_to(drive / f".Trash-{os.getuid()}")
    assert records(drive / f".Trash-{os.getuid()}") == ["Pictures/a.jpg"]  # relative to the drive's top
    assert not list((tmp_path / "share").rglob("a.jpg"))


def test_recycle_bin_records_say_where_a_file_came_from(tmp_path):
    """Windows' $I file: version 2, the size, when, then the path (checked on every system)."""
    f = tmp_path / "Ünïcode photo.jpg"
    f.write_bytes(b"x" * 1234)
    dest = trash._reserve_recycled(f)
    name = os.path.basename(dest)
    assert name.startswith("$R") and len(name) == len("$RABC123.jpg") and name.endswith(".jpg")
    info = tmp_path / "bin" / ("$I" + name[2:])
    version, size = struct.unpack_from("<qq", info.read_bytes())
    assert (version, size) == (2, 1234) and recycled_from(info) == str(f)
    assert trash._reserve_recycled(f) != dest  # every reservation gets a name of its own


@pytest.mark.skipif(os.name != "nt" or not os.environ.get("CI"), reason="the real Recycle Bin, on a test machine")
def test_windows_lists_and_restores_what_goes_to_the_recycle_bin(tmp_path, monkeypatch):
    monkeypatch.delenv("HOMEPIX_RECYCLE_BIN")
    f = tmp_path / "homepix-recycle-test.jpg"
    f.write_bytes(b"photo")
    dest = trash.reserve(f)
    os.rename(f, dest)
    assert not f.exists() and os.path.dirname(dest).lower().endswith(trash._sid().lower())
    listed = subprocess.run(
        ["powershell", "-NoProfile", "-Command",
         "(New-Object -ComObject Shell.Application).NameSpace(10).Items() | ForEach-Object { $_.Name }"],
        capture_output=True, text=True, timeout=60,
    ).stdout  # fmt: skip
    assert "homepix-recycle-test" in listed
    trash.restore(dest, f)
    assert f.read_bytes() == b"photo" and not os.path.exists(dest)


def test_a_mac_lets_macos_choose_the_name_and_records_where_it_went(tmp_path, monkeypatch):
    from homepix_server import trash

    monkeypatch.setattr(trash.sys, "platform", "darwin")
    monkeypatch.delenv("HOMEPIX_FREEDESKTOP_TRASH", raising=False)
    monkeypatch.setattr(trash.Path, "home", lambda: tmp_path / "home")
    sent = []
    monkeypatch.setattr(trash, "_mac_trash", lambda p: sent.append(p) or str(tmp_path / "home/.Trash/a 2.jpg"))
    photo = tmp_path / "a.jpg"
    photo.write_bytes(b"x")
    reserved = trash.reserve(photo)
    assert reserved == str(tmp_path / "home" / ".Trash" / "a.jpg")
    assert trash.send(photo, reserved) == str(tmp_path / "home/.Trash/a 2.jpg") and sent == [str(photo)]
    trash.unreserve(reserved)  # (nothing to remove on a Mac)
