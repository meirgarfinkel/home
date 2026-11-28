# SPDX-License-Identifier: AGPL-3.0-or-later
# Adapted from homepix's tests/test_dates.py (GPL-3.0, same author): the date rule (PIX-3.3), unchanged.
import datetime as dt
import time

import pytest

from homepix_server.media import dates


@pytest.fixture
def israel(monkeypatch):
    """This computer's clock in Israel (UTC+2 in winter, +3 in summer)."""
    if not hasattr(time, "tzset"):
        pytest.skip("time zones can't be switched here")
    monkeypatch.setenv("TZ", "Asia/Jerusalem")
    time.tzset()
    yield
    monkeypatch.undo()
    time.tzset()


def test_the_rule():
    best_date = dates.best_date
    mtime = dt.datetime(2025, 11, 30, 9, 52).timestamp()
    exif = dt.datetime(2022, 12, 13, 15, 11, 16)
    # the name, when the photo holds no date (not when the file was copied)
    assert best_date("/p/2022_04_01_07_32_31.jpg", [], mtime) == ("2022-04-01 07:32:31", "filename")
    # the earliest real one
    assert best_date("/p/2022_12_13_15_11_18.heic", [(exif, "exif")], mtime) == ("2022-12-13 15:11:16", "exif")
    assert best_date("/p/2019_01_02_03_04_05.jpg", [(exif, "exif")], mtime) == ("2019-01-02 03:04:05", "filename")
    # the same moment: the photo's own wins
    assert best_date("/p/2022_12_13_15_11_16.jpg", [(exif, "exif")], mtime)[1] == "exif"
    # a placeholder never beats a real date, even an earlier one
    stamp = dt.datetime(2023, 1, 1)
    assert best_date("/p/2023_05_28_23_07_00_38.jpg", [(stamp, "exif")], mtime) == ("2023-05-28 23:07:00", "filename")
    assert best_date("/p/IMG_1.jpg", [(dt.datetime(1998, 2, 9, 6, 49), "exif"), (exif, "exif")], mtime)[0] == str(exif)
    # but it's better than nothing
    assert best_date("/p/2015_01_01_00_00_00_3.jpg", [], mtime) == ("2015-01-01 00:00:00", "placeholder")
    assert best_date("/p/IMG_1.jpg", [], mtime) == ("2025-11-30 09:52:00", "file-modified")


def test_dates_out_of_range_dont_count():
    assert dates.parse("0000:00:00 00:00:00") is None
    assert dates.parse("1970:01:01 00:00:00") is None
    assert dates.parse("2024:07:01 09:30:05+02:00") == dt.datetime(2024, 7, 1, 9, 30, 5)
    assert dates.date_in_name("IMG_4411.jpg") is None


@pytest.mark.parametrize(
    "name,found,want",
    [
        # a Pixel: its name is UTC, the photo's own time is local: the photo's time
        ("PXL_20261111_122346078.jpg", [("2026-11-11 14:23:46", "exif")], ("2026-11-11 14:23:46", "exif")),
        ("PXL_20261111_122346078.jpg", [], ("2026-11-11 14:23:46", "filename")),  # its name, turned local
        ("PXL_20260710_230000000.jpg", [], ("2026-07-11 02:00:00", "filename")),  # (summer; the next day)
        # named by the organizer before 1.17, by that UTC time: the photo's own time
        ("2026_11_11_12_23_46.jpg", [("2026-11-11 14:23:46", "exif")], ("2026-11-11 14:23:46", "exif")),
        # a day alone never beats a time on that day; it does when it's all there is
        ("2024-07-01 party.jpg", [("2024-07-01 14:30:00", "exif")], ("2024-07-01 14:30:00", "exif")),
        ("IMG-20240701-WA0007.jpg", [], ("2024-07-01 00:00:00", "filename")),
        # two dates that aren't one moment: still the earliest
        ("2020_01_01_10_00_00.jpg", [("2021-05-05 09:00:00", "exif")], ("2020-01-01 10:00:00", "filename")),
        ("IMG_20240701_093005.jpg", [("2024-07-01 09:30:05", "exif")], ("2024-07-01 09:30:05", "exif")),
        # videos: their clock, turned local (found holds it local already)
        ("2024_07_01_06_30_05.mp4", [("2024-07-01 09:30:05", "video")], ("2024-07-01 09:30:05", "video")),
        ("PXL_20240701_063005123.mp4", [("2024-07-01 09:30:05", "video")], ("2024-07-01 09:30:05", "video")),
        # a camera that wrote its local time as if it were UTC: the camera's own name has it right
        ("VID_20240701_093005.mp4", [("2024-07-01 12:30:05", "video")], ("2024-07-01 09:30:05", "filename")),
        # seconds apart is one clock, not two time zones: the earliest stays, so the name isn't changed
        ("2022_04_19_14_13_28.jpg", [("2022-04-19 14:13:29", "exif")], ("2022-04-19 14:13:28", "filename")),
    ],
)
def test_every_date_is_local_time(israel, name, found, want):
    got = dates.best_date(f"/x/{name}", [(dt.datetime.fromisoformat(d), s) for d, s in found], 0)
    assert got == want


def test_a_placeholder_video_clock_stays_a_placeholder(israel):
    jan1 = dt.datetime(2020, 1, 1)
    assert dates._video_local(jan1, dates.to_local(jan1)) == jan1
