# SPDX-License-Identifier: AGPL-3.0-or-later
"""Reading and writing a photo's own details through ExifTool (synthetic photos only)."""

import datetime as dt
import os
import random
import shutil

import pytest
from synthetic import write_photo

from homepix_server.media import exiftool, metadata

pytestmark = pytest.mark.skipif(shutil.which("exiftool") is None, reason="ExifTool isn't installed here")

WHEN = dt.datetime(2024, 5, 1, 10, 0, 0)


@pytest.fixture
def photo(tmp_path):
    p = tmp_path / "IMG_1.jpg"
    write_photo(p, WHEN, random.Random(1), gps=(51.5, -0.12))
    return p


def details(p):
    return metadata.read([p])[str(p)]


def test_reads_date_gps_description_keywords(photo):
    metadata.write(photo, {"XMP-dc:Description": "Picnic", "XMP-dc:Subject": ["park", "Sun"]})
    d = details(photo)
    assert d.taken == WHEN
    assert d.gps == pytest.approx((51.5, -0.12), abs=1e-4)
    assert d.description == "Picnic"
    assert d.keywords == ["park", "Sun"]
    assert d.kind == "JPEG"


def test_write_keeps_mtime_and_undo_values_restore_the_file_details(photo):
    os.utime(photo, (1_000_000_000, 1_000_000_000))
    d = details(photo)
    new = metadata.changes(photo, d, metadata.Edit(description="New words", gps=(40.0, 3.0)))
    old = metadata.values_before(d, new)
    metadata.write(photo, new)
    assert photo.stat().st_mtime == 1_000_000_000
    assert details(photo).description == "New words"
    assert metadata.holds_values(photo, new)
    metadata.write(photo, old)
    back = details(photo)
    assert back.description == "" and back.gps == pytest.approx((51.5, -0.12), abs=1e-4)
    assert metadata.holds_values(photo, old)


def test_keywords_added_case_free(photo):
    metadata.write(photo, {"XMP-dc:Subject": ["Park"]})
    new = metadata.changes(photo, details(photo), metadata.Edit(add_keywords=("park", "beach")))
    assert new["XMP-dc:Subject"] == ["Park", "beach"]


def test_date_written_to_every_date_tag_the_file_has(photo):
    metadata.write(photo, {"XMP-xmp:CreateDate": "2024:05:01 10:00:00"})
    later = dt.datetime(2024, 6, 2, 8, 30, 0)
    new = metadata.changes(photo, details(photo), metadata.Edit(date=later))
    assert new["ExifIFD:DateTimeOriginal"] == "2024:06:02 08:30:00"
    assert new["XMP-xmp:CreateDate"] == "2024:06:02 08:30:00"
    metadata.write(photo, new)
    assert details(photo).taken == later


def test_write_failure_raises_with_exiftools_reason(tmp_path):
    bad = tmp_path / "IMG_2.jpg"
    bad.write_bytes(b"not a photo at all")
    with pytest.raises(metadata.MetadataError):
        metadata.write(bad, {"XMP-dc:Description": "x"})


def test_missing_exiftool_is_reported(monkeypatch):
    monkeypatch.setenv("HOMEPIX_EXIFTOOL", "/nonexistent/exiftool")
    assert exiftool.available() is False
    monkeypatch.delenv("HOMEPIX_EXIFTOOL")
    assert exiftool.available() is True
