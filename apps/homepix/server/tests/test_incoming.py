# SPDX-License-Identifier: AGPL-3.0-or-later
# Finding what's new in an import's Comes from folder, and where each file goes. Nothing here changes a file.
import datetime as dt
import os
import random
import shutil
import time
from pathlib import Path

import pytest
from synthetic import write_photo, write_video

from homepix_server import drives, incoming
from homepix_server.db import ImportRow, Index
from homepix_server.indexer import Indexer

LATER = 10_000  # seconds: "now" far enough on that every file has settled


@pytest.fixture
def home(tmp_path):
    lib, inbox = tmp_path / "Pictures", tmp_path / "Inbox"
    (lib / "Imported").mkdir(parents=True)
    inbox.mkdir()
    index = Index(tmp_path / "data" / "index.db")
    indexer = Indexer(index, tmp_path / "data" / "thumbs")
    indexer.add_folder(lib)
    ref = drives.identify(inbox)
    row = ImportRow(id=None, name="Inbox", from_drive=ref.drive_id, from_rel=ref.rel_root, from_label="Inbox",
                    into_lib=index.libraries()[0].id, into_rel="Imported")  # fmt: skip
    row = index.import_(index.save_import(row))
    return index, indexer, row, lib, inbox


def photo(path: Path, when=dt.datetime(2024, 5, 1, 10, 0, 0), seed=1):
    write_photo(path, when, random.Random(seed), size=(64, 48))
    return path


def check(home, **changes):
    index, _, row, *_ = home
    from dataclasses import replace

    return incoming.check(index, replace(row, **changes), time.time() + LATER, lambda: False)


def tree(*roots) -> dict[str, bytes]:
    return {str(p): p.read_bytes() for r in roots for p in sorted(r.rglob("*")) if p.is_file()}


def test_a_file_is_taken_only_once_still_for_two_minutes(home):
    *_, inbox = home
    a = photo(inbox / "a.jpg")
    now = time.time()
    assert incoming.settled(inbox, now) == []
    assert incoming.settled(inbox, now + 119) == []
    assert [p for p, _ in incoming.settled(inbox, now + 121)] == [a]
    os.utime(a, (now + 5000, now + 5000))  # a camera's clock ahead: its time doesn't hold it back
    assert [p for p, _ in incoming.settled(inbox, now + 121)] == [a]


def test_hidden_and_part_files_are_ignored(home):
    *_, inbox = home
    keep = photo(inbox / "c.jpg")
    for name in (".hidden.jpg", "x.jpg.part", "y.JPG.PARTIAL", "z.tmp", "w.crdownload", "~$v.jpg", ".sub/b.jpg"):
        photo(inbox / name)
    (inbox / "notes.txt").write_text("hi")
    assert [p for p, _ in incoming.settled(inbox, time.time() + LATER)] == [keep]


def test_already_in_the_library_is_not_imported_again(home):
    index, indexer, row, lib, inbox = home
    photo(lib / "2024" / "a.jpg", seed=5)
    indexer.run_pass()
    shutil.copy2(lib / "2024" / "a.jpg", inbox / "copy.jpg")
    photo(inbox / "new.jpg", seed=6)
    b = check(home)
    assert [f.rel for f in b.already] == ["copy.jpg"]
    assert [f.rel for f, _ in b.imports] == ["new.jpg"]
    assert {s["action"] for s in b.steps if s["src"].endswith("copy.jpg")} == {"trash"}
    assert not any(s["src"].endswith("copy.jpg") for s in check(home, empty_after=False).steps)


def test_names_never_overwrite_and_live_photos_share_a_stem(home):
    index, indexer, row, lib, inbox = home
    photo(lib / "Imported" / "IMG_1.jpg", seed=10)
    photo(inbox / "IMG_1.jpg", seed=11)
    photo(inbox / "sub" / "IMG_1.jpg", seed=12)
    photo(inbox / "IMG_2.jpg", seed=13)
    write_video(inbox / "IMG_2.mov", random.Random(14))
    write_video(lib / "Imported" / "IMG_2.mov", random.Random(15))
    b = check(home)
    goes = {f.rel: Path(d).relative_to(lib).as_posix() for f, d in b.imports}
    assert goes["IMG_1.jpg"] != goes["sub/IMG_1.jpg"]
    assert sorted([goes["IMG_1.jpg"], goes["sub/IMG_1.jpg"]]) == ["Imported/IMG_1_1.jpg", "Imported/IMG_1_2.jpg"]
    assert (goes["IMG_2.jpg"], goes["IMG_2.mov"]) == ("Imported/IMG_2_1.jpg", "Imported/IMG_2_1.mov")
    assert {s["action"] for s in b.steps} == {"move"}
    assert {s["action"] for s in check(home, empty_after=False).steps} == {"copy"}


def test_tidy_names_by_date_and_undated_go_to_unsorted(home):
    *_, lib, inbox = home
    photo(inbox / "a.jpg", when=dt.datetime(2024, 5, 1, 10, 0, 0), seed=20)
    photo(inbox / "b.jpg", when=dt.datetime(2024, 5, 1, 10, 0, 0), seed=21)
    photo(inbox / "IMG_0001.jpg", when=None, seed=22)
    b = check(home, tidy=True)
    goes = sorted(Path(d).relative_to(lib).as_posix() for _, d in b.imports)
    assert goes == ["Imported/2024/2024_05_01_10_00_00.jpg", "Imported/2024/2024_05_01_10_00_00_1.jpg",
                    "Imported/Unsorted/IMG_0001.jpg"]  # fmt: skip


def _came_in(home, rel_in_inbox, rel_in_lib):
    """As if an earlier import brought Inbox/rel_in_inbox in as the library's rel_in_lib."""
    index, indexer, row, lib, inbox = home
    indexer.run_pass()
    item = index.item_at(row.into_lib, rel_in_lib).id
    with index.tx() as db:
        db.execute(
            "INSERT INTO import_seen (import_id, rel_path, size, mtime, sha256, op_id, item_id, seen) "
            "VALUES (?, ?, 1, 1.0, 'old', NULL, ?, 'then')",
            (row.id, rel_in_inbox, item),
        )


def test_a_changed_file_is_a_new_version_only_when_same_photo(home):
    index, indexer, row, lib, inbox = home
    when = dt.datetime(2024, 5, 1, 10, 0, 0)
    photo(lib / "Imported" / "a.jpg", when=when, seed=30)
    photo(lib / "Imported" / "b.jpg", when=when, seed=31)
    _came_in(home, "a.jpg", "Imported/a.jpg")
    _came_in(home, "b.jpg", "Imported/b.jpg")
    photo(inbox / "a.jpg", when=when, seed=32)  # edited: other pixels, same date taken
    photo(inbox / "b.jpg", when=dt.datetime(2025, 1, 1), seed=33)  # another photo under a reused name
    b = check(home)
    assert [(f.rel, Path(prev).relative_to(lib).as_posix()) for f, prev in b.updates] == [("a.jpg", "Imported/a.jpg")]
    assert [(f.rel, Path(d).name) for f, d in b.imports] == [("b.jpg", "b_1.jpg")]
    trash = [s for s in b.steps if s["action"] == "trash"]
    assert [Path(s["src"]).relative_to(lib).as_posix() for s in trash] == ["Imported/a.jpg"]


def test_summary_wording(home):
    *_, row, _, _ = home
    from dataclasses import replace

    def batch(name, photos=0, videos=0, updates=0, already=0, empty_after=True):
        f = lambda i, ext: incoming.Incoming(Path(f"/x/{name}{i}{ext}"), f"{name}{i}{ext}", 1, 1.0, f"{name}{i}{ext}")  # noqa: E731
        b = incoming.Batch(replace(row, name=name, empty_after=empty_after))
        b.imports = [(f(i, ".jpg"), "") for i in range(photos)] + [(f(i, ".mp4"), "") for i in range(videos)]
        b.updates = [(f(i, ".heic"), "") for i in range(updates)]
        b.already = [f(i, ".png") for i in range(already)]
        return b

    assert incoming.summary([batch("iCloud photos", 37)]) == "Imported 37 photos from iCloud photos"
    assert incoming.summary([batch("A", 1)]) == "Imported 1 photo from A"
    assert incoming.summary([batch("A", 30, 2), batch("B", 10)]) == "Imported 40 photos and 2 videos from A and B"
    assert incoming.summary([batch("A", 3, updates=1)]) == "Imported 3 photos and updated 1 from A"
    assert incoming.summary([batch("A", updates=2)]) == "Updated 2 photos from A"
    assert incoming.summary([batch("A", already=5)]) == "Cleared 5 already imported from A"
    assert incoming.summary([batch("A", 1), batch("B", 1), batch("C", 1)]) == "Imported 3 photos from 3 imports"
    assert incoming.summary([batch("A", 1234)]) == "Imported 1,234 photos from A"


def test_check_changes_nothing_on_disk(home):
    index, indexer, row, lib, inbox = home
    photo(inbox / "a.jpg", seed=40)
    photo(inbox / "b.jpg", seed=41)
    before = tree(lib, inbox)
    b = check(home)
    assert len(b.imports) == 2
    assert tree(lib, inbox) == before


def test_leftover_minus_one_row_is_dealt(home):
    """An import_seen row whose op_id is -1 (written by code since removed) counts as dealt with, like any seen file
    with no undone change: it isn't brought in again."""
    index = home[0]
    with index.lock:
        index.db.execute(
            "INSERT INTO import_seen (import_id, rel_path, size, mtime, sha256, op_id, item_id, seen) "
            "VALUES (?, 'a.jpg', 1, 1, 'sha-a', -1, NULL, 1)",
            (home[2].id,),
        )
    assert incoming._history(index, "sha-a") == "dealt"
