# SPDX-License-Identifier: AGPL-3.0-or-later
import sys

import pytest

from homepix_server import drives


def test_a_folder_is_found_again_from_its_drive(tmp_path):
    folder = tmp_path / "Pictures" / "Zoë's photos"
    folder.mkdir(parents=True)
    ref = drives.identify(folder)
    assert ref.drive_id
    assert drives.locate(ref.drive_id, ref.rel_root) == folder.resolve()
    assert ref.label == "Zoë's photos"


def test_an_unknown_drive_is_unplugged():
    assert drives.locate("uuid:0000-not-a-drive", "Pictures") is None


def test_a_missing_folder_on_a_present_drive_is_unplugged_too(tmp_path):
    ref = drives.identify(tmp_path)
    assert drives.locate(ref.drive_id, ref.rel_root + "/gone-away") is None


@pytest.mark.skipif(sys.platform != "linux", reason="Linux mounts")
def test_linux_uses_the_filesystem_uuid_where_there_is_one():
    ref = drives.identify(__import__("pathlib").Path("/"))
    assert ref.drive_id.startswith(("uuid:", "mount:"))


@pytest.mark.skipif(sys.platform != "linux", reason="Linux mounts")
def test_parts_of_one_disk_mounted_in_two_places_are_told_apart(tmp_path, monkeypatch):
    """Fedora's default: one btrfs disk, '/' from its @ part and '/home' from its @home part."""
    root, home, usb = tmp_path / "root", tmp_path / "home", tmp_path / "My Disk"
    (home / "z" / "Pictures").mkdir(parents=True)
    root.mkdir()
    (usb / "DCIM").mkdir(parents=True)
    usb_escaped = str(usb).replace(" ", "\\040")
    mountinfo = (
        f"36 1 0:30 /@ {root} rw - btrfs /dev/sda2 rw\n"
        f"37 1 0:30 /@home {home} rw - btrfs /dev/sda2 rw\n"
        f"38 1 8:17 / {usb_escaped} rw - ext4 /dev/sdb1 rw\n"
    )
    monkeypatch.setattr(drives, "_read_mountinfo", lambda: mountinfo)
    monkeypatch.setattr(drives, "_linux_uuid_of", {"/dev/sda2": "AAA", "/dev/sdb1": "BBB"}.get)

    ref = drives.identify(home / "z" / "Pictures")
    assert (ref.drive_id, ref.rel_root, ref.label) == ("uuid:AAA", "@home/z/Pictures", "Pictures")
    assert drives.locate(ref.drive_id, ref.rel_root) == home / "z" / "Pictures"

    usb_ref = drives.identify(usb / "DCIM")
    assert (usb_ref.drive_id, usb_ref.rel_root) == ("uuid:BBB", "DCIM")
    assert drives.locate("uuid:BBB", "DCIM") == usb / "DCIM"


def test_a_mac_names_a_drive_by_where_it_is_mounted_and_finds_the_folder_again(tmp_path, monkeypatch):
    folder = tmp_path / "Pictures" / "2024"
    folder.mkdir(parents=True)
    monkeypatch.setattr(drives.sys, "platform", "darwin")
    ref = drives.identify(folder)
    assert ref.drive_id.startswith("mount:") and ref.label == "2024"
    assert drives.locate(ref.drive_id, ref.rel_root) == folder.resolve()
