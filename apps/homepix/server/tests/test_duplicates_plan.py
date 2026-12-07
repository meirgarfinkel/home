# SPDX-License-Identifier: AGPL-3.0-or-later
"""Planning Move all: each kept copy first takes the details only its extras have (date, location, description,
keywords), then every extra goes to the Trash. Synthetic photos only; each test has its own Trash."""

import datetime as dt
import random
import shutil

import numpy as np
import pytest
from synthetic import write_photo

from homepix_server import fileops as fo
from homepix_server.db import Index
from homepix_server.duplicates import plan
from homepix_server.duplicates.find import find
from homepix_server.indexer import Indexer
from homepix_server.media import metadata

pytestmark = pytest.mark.skipif(shutil.which("exiftool") is None, reason="ExifTool isn't installed here")

KEEP = dt.datetime(2024, 5, 1, 10, 0, 0)
EXTRA = dt.datetime(2024, 9, 1, 12, 0, 0)


class Home:
    def __init__(self, tmp_path):
        self.lib = tmp_path / "lib"
        self.lib.mkdir()
        self.index = Index(tmp_path / "data" / "index.db")
        self.indexer = Indexer(self.index, tmp_path / "data" / "thumbs")
        self.index.media_dirs = (self.indexer.thumbs_dir, self.indexer.views_dir)
        self.indexer.add_folder(self.lib)
        self.seed = 0

    def photo(self, rel, when=KEEP, size=(128, 96), gps=None, **details):
        self.seed += 1
        p = self.lib / rel
        write_photo(p, when, random.Random(self.seed), size=size, gps=gps)
        if details:
            metadata.write(p, details)
        return p

    def look_alike(self, *rels):
        """Index, and make these look the same to the perceptual hash and the search model."""
        self.indexer.run_pass()
        lib = self.index.libraries()[0].id
        fps = [self.index.item_at(lib, r).fingerprint for r in rels]
        self.index.put_phashes([(fp, 7) for fp in fps])
        v = np.ones(512, np.float32)
        v /= np.linalg.norm(v)
        self.index.put_vectors([(fp, v.astype(np.float16).tobytes()) for fp in fps])
        return find(self.index)


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))
    return Home(tmp_path)


def read(p):
    return metadata.read([p])[str(p)]


def test_keeper_takes_date_location_description_keywords_from_extras(home):
    keeper = home.photo("2024/IMG_1.jpg", when=None, **{"XMP-dc:Subject": ["park"]})
    home.photo("2024/small/IMG_1.jpg", when=EXTRA, size=(64, 48), gps=(51.5, -0.12),
               **{"XMP-dc:Description": "Picnic", "XMP-dc:Subject": ["Park", "sun"]})  # fmt: skip
    groups = home.look_alike("2024/IMG_1.jpg", "2024/small/IMG_1.jpg")
    p = plan.preview(home.index, groups)
    assert (p.groups, p.files, p.exiftool) == (1, 1, True)
    assert p.details == [
        {"keeper": "2024/IMG_1.jpg", "text": "Date, location, description and keywords from IMG_1.jpg"}
    ]
    r = fo.run(home.index, "trash", plan.summary(p.files), p.steps)
    assert r.finished >= 2 and not r.skipped
    d = read(keeper)
    assert d.taken == EXTRA and d.description == "Picnic" and d.keywords == ["park", "sun"]
    assert d.gps == pytest.approx((51.5, -0.12), abs=1e-4)
    assert not (home.lib / "2024/small/IMG_1.jpg").exists()


def test_nothing_the_keeper_has_is_replaced(home):
    home.photo("2024/IMG_1.jpg", gps=(40.0, 3.0), **{"XMP-dc:Description": "Mine"})
    home.photo("2024/small/IMG_1.jpg", when=EXTRA, size=(64, 48), gps=(51.5, -0.12),
               **{"XMP-dc:Description": "Picnic"})  # fmt: skip
    p = plan.preview(home.index, home.look_alike("2024/IMG_1.jpg", "2024/small/IMG_1.jpg"))
    assert p.details == [] and [s["action"] for s in p.steps] == ["trash"]


def test_midnight_filler_takes_an_extras_real_time(home):
    home.photo("2024/IMG_1.jpg", when=dt.datetime(2024, 9, 1, 0, 0, 0))
    home.photo("2024/small/IMG_1.jpg", when=EXTRA, size=(64, 48))
    p = plan.preview(home.index, home.look_alike("2024/IMG_1.jpg", "2024/small/IMG_1.jpg"))
    assert p.details == [{"keeper": "2024/IMG_1.jpg", "text": "Date from IMG_1.jpg"}]


def test_exact_groups_take_no_details(home):
    home.photo("2024/IMG_1.jpg", when=None)
    shutil.copy2(home.lib / "2024/IMG_1.jpg", home.lib / "2024/IMG_1 copy.jpg")
    home.indexer.run_pass()
    p = plan.preview(home.index, find(home.index))
    assert p.details == [] and p.files == 1


def test_organized_name_is_renamed_to_the_new_date_and_year(home):
    home.photo("2023/2023_01_01_00_00_00.jpg", when=None)
    home.photo("2024/small/IMG_9.jpg", when=EXTRA, size=(64, 48))
    p = plan.preview(home.index, home.look_alike("2023/2023_01_01_00_00_00.jpg", "2024/small/IMG_9.jpg"))
    assert p.renamed == [{"from": "2023/2023_01_01_00_00_00.jpg", "to": "2024/2024_09_01_12_00_00.jpg"}]
    fo.run(home.index, "trash", plan.summary(p.files), p.steps)
    assert read(home.lib / "2024/2024_09_01_12_00_00.jpg").taken == EXTRA


def test_kept_copy_moves_into_the_tidy_place_of_its_extra(home):
    home.photo("iphone/IMG_7327.jpg", when=EXTRA, size=(128, 96))
    home.photo("2024/2024_09_01_12_00_00.jpg", when=EXTRA, size=(64, 48))
    p = plan.preview(home.index, home.look_alike("iphone/IMG_7327.jpg", "2024/2024_09_01_12_00_00.jpg"))
    assert p.renamed == [{"from": "iphone/IMG_7327.jpg", "to": "2024/2024_09_01_12_00_00.jpg"}]
    r = fo.run(home.index, "trash", plan.summary(p.files), p.steps)
    assert not r.skipped
    assert not (home.lib / "iphone/IMG_7327.jpg").exists()
    assert read(home.lib / "2024/2024_09_01_12_00_00.jpg").taken == EXTRA
    assert home.index.item_at(home.index.libraries()[0].id, "2024/2024_09_01_12_00_00.jpg").width == 128
    fo.undo(home.index)
    assert (home.lib / "iphone/IMG_7327.jpg").exists()
    assert home.index.item_at(home.index.libraries()[0].id, "2024/2024_09_01_12_00_00.jpg").width == 64


def test_tidy_place_keeps_the_kept_copys_own_extension_and_date(home):
    home.photo("iphone/IMG_7327.jpeg", when=None, size=(128, 96))
    home.photo("2024/2024_09_01_12_00_00.jpg", when=EXTRA, size=(64, 48))
    p = plan.preview(home.index, home.look_alike("iphone/IMG_7327.jpeg", "2024/2024_09_01_12_00_00.jpg"))
    assert p.renamed == [{"from": "iphone/IMG_7327.jpeg", "to": "2024/2024_09_01_12_00_00.jpeg"}]
    fo.run(home.index, "trash", plan.summary(p.files), p.steps)
    assert read(home.lib / "2024/2024_09_01_12_00_00.jpeg").taken == EXTRA  # (its date, taken from the extra)


def test_live_photo_clip_goes_with_its_extra(home):
    home.photo("2024/IMG_1.jpg")
    home.photo("2024/small/IMG_2.jpg", when=EXTRA, size=(64, 48))
    clip = home.lib / "2024/small/IMG_2.MOV"
    home.indexer.run_pass()
    clip.write_bytes(b"motion")
    with home.index.tx() as db:
        db.execute("UPDATE items SET kind = 'live', movie_rel_path = '2024/small/IMG_2.MOV' "
                   "WHERE rel_path = '2024/small/IMG_2.jpg'")  # fmt: skip
    p = plan.preview(home.index, home.look_alike("2024/IMG_1.jpg", "2024/small/IMG_2.jpg"))
    assert sorted(s["src"] for s in p.steps if s["action"] == "trash") == sorted(
        [str(home.lib / "2024/small/IMG_2.jpg"), str(clip)]
    )
    assert p.files == 1  # (the clip is part of its photo)


def test_live_photo_clip_stays_when_the_keeper_is_the_same_photo(home):
    home.photo("2024/IMG_1.jpeg", size=(128, 96))
    home.photo("2024/IMG_1.jpg", size=(64, 48))
    clip = home.lib / "2024/IMG_1.MOV"
    home.indexer.run_pass()
    clip.write_bytes(b"motion")
    with home.index.tx() as db:
        db.execute("UPDATE items SET kind = 'live', movie_rel_path = '2024/IMG_1.MOV' "
                   "WHERE rel_path = '2024/IMG_1.jpg'")  # fmt: skip
    groups = home.look_alike("2024/IMG_1.jpeg", "2024/IMG_1.jpg")
    assert groups[0].keeper.rel_path == "2024/IMG_1.jpeg"
    p = plan.preview(home.index, groups)
    assert [s["src"] for s in p.steps if s["action"] == "trash"] == [str(home.lib / "2024/IMG_1.jpg")]


def test_skipped_groups_are_not_in_the_preview(home):
    home.photo("2024/IMG_1.jpg")
    home.photo("2024/small/IMG_1.jpg", when=EXTRA, size=(64, 48))
    groups = home.look_alike("2024/IMG_1.jpg", "2024/small/IMG_1.jpg")
    home.index.set_skipped(groups[0].key, True)
    p = plan.preview(home.index, find(home.index))
    assert (p.groups, p.files, p.steps) == (0, 0, [])


def test_preview_without_exiftool_has_no_details_and_says_so(home, monkeypatch):
    home.photo("2024/IMG_1.jpg", when=None)
    home.photo("2024/small/IMG_1.jpg", when=EXTRA, size=(64, 48))
    groups = home.look_alike("2024/IMG_1.jpg", "2024/small/IMG_1.jpg")
    monkeypatch.setattr(plan, "exiftool_available", lambda: False)
    p = plan.preview(home.index, groups)
    assert (p.exiftool, p.details, [s["action"] for s in p.steps]) == (False, [], ["trash"])


def test_token_changes_when_a_file_changes(home):
    home.photo("2024/IMG_1.jpg")
    extra = home.photo("2024/small/IMG_1.jpg", when=EXTRA, size=(64, 48))
    groups = home.look_alike("2024/IMG_1.jpg", "2024/small/IMG_1.jpg")
    before = plan.preview(home.index, groups)
    assert plan.check(home.index, groups, before.token).token == before.token
    extra.write_bytes(extra.read_bytes() + b"more")
    with pytest.raises(plan.Stale) as stale:
        plan.check(home.index, groups, before.token)
    assert stale.value.preview.token != before.token


def test_a_meta_step_that_fails_still_trashes_the_extras(home):
    keeper = home.photo("2024/IMG_1.jpg", when=None)
    home.photo("2024/small/IMG_1.jpg", when=EXTRA, size=(64, 48))
    p = plan.preview(home.index, home.look_alike("2024/IMG_1.jpg", "2024/small/IMG_1.jpg"))
    keeper.chmod(0o444)
    keeper.parent.chmod(0o555)  # (ExifTool writes a new file beside it: refused)
    try:
        r = fo.run(home.index, "trash", plan.summary(p.files), p.steps)
    finally:
        keeper.parent.chmod(0o755)
    assert [why for _, why in r.skipped] and r.finished == 1
    assert not (home.lib / "2024/small/IMG_1.jpg").exists()


def test_summary_counts():
    assert plan.summary(1) == "Moved 1 duplicate to the Trash"
    assert plan.summary(1204) == "Moved 1,204 duplicates to the Trash"
