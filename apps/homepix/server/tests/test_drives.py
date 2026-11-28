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
