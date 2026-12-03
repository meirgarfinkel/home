# SPDX-License-Identifier: AGPL-3.0-or-later
# Imports running: each batch one undoable change, indexed before it counts as done; what's been dealt with
# remembered; unplugged folders wait; ask-first imports wait for Review.
import datetime as dt
import random
import threading
import time
from dataclasses import replace

import pytest
from synthetic import write_photo

from homepix_server import drives
from homepix_server.changes import Changes
from homepix_server.db import ImportRow, Index
from homepix_server.importer import Importer
from homepix_server.indexer import Indexer

LATER = 10_000


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))
    lib, inbox = tmp_path / "Pictures", tmp_path / "Inbox"
    (lib / "Imported").mkdir(parents=True)
    inbox.mkdir()
    index = Index(tmp_path / "data" / "index.db")
    indexer = Indexer(index, tmp_path / "data" / "thumbs")
    indexer.add_folder(lib)
    changes = Changes(index)
    indexer.held = changes.held
    changes.start()
    ref = drives.identify(inbox)
    row = ImportRow(id=None, name="Inbox", from_drive=ref.drive_id, from_rel=ref.rel_root, from_label="Inbox",
                    into_lib=index.libraries()[0].id, into_rel="Imported")  # fmt: skip
    import_id = index.save_import(row)
    importer = Importer(index, changes, indexer, tmp_path / "data")
    yield index, changes, importer, import_id, lib, inbox
    changes.stop()


_n = 0


def drop(folder, *names):
    global _n
    for name in names:
        _n += 1
        write_photo(folder / name, dt.datetime(2024, 5, 1, 10, 0, _n % 60), random.Random(1000 + _n), size=(64, 48))


def check(home):
    index, changes, importer, *_ = home
    ticket = importer.check(now=time.time() + LATER)
    if ticket is not None:
        changes.wait(ticket, 30)
    return ticket


def files(folder):
    return sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file())


def seen(index):
    return index.db.execute("SELECT rel_path, op_id IS NOT NULL, item_id IS NOT NULL FROM import_seen").fetchall()


def test_an_import_moves_new_files_in_and_they_are_in_the_timeline_at_once(home):
    index, changes, importer, import_id, lib, inbox = home
    drop(inbox, "a.jpg", "b.jpg")
    assert check(home) is not None
    assert files(inbox) == []
    assert files(lib / "Imported") == ["a.jpg", "b.jpg"]
    assert index.months() == [(202405, 2)]  # no indexing pass ran: the import indexed them
    assert sorted(seen(index)) == [("a.jpg", 1, 1), ("b.jpg", 1, 1)]


def test_undo_puts_them_back_and_they_are_not_imported_again(home):
    index, changes, importer, import_id, lib, inbox = home
    drop(inbox, "a.jpg")
    check(home)
    changes.wait(changes.undo(), 30)
    assert files(inbox) == ["a.jpg"] and files(lib / "Imported") == []
    assert check(home) is None  # not wanted: left alone
    assert files(inbox) == ["a.jpg"] and index.months() == []


def test_a_new_file_after_an_undo_is_imported(home):
    index, changes, importer, import_id, lib, inbox = home
    drop(inbox, "a.jpg")
    check(home)
    changes.wait(changes.undo(), 30)
    drop(inbox, "b.jpg")
    check(home)
    assert files(inbox) == ["a.jpg"] and files(lib / "Imported") == ["b.jpg"]


def test_unplugged_comes_from_or_goes_into_waits_and_forgets_nothing(home):
    index, changes, importer, import_id, lib, inbox = home
    drop(inbox, "a.jpg")
    inbox.rename(inbox.parent / "away")
    assert check(home) is None
    assert index.import_(import_id).waiting == "The folder it imports from isn't connected. Is its drive plugged in?"
    (inbox.parent / "away").rename(inbox)
    (lib / "Imported").rmdir()
    assert check(home) is None
    assert (
        index.import_(import_id).waiting
        == "The library folder it imports into isn't connected. Is its drive plugged in?"
    )
    assert files(inbox) == ["a.jpg"] and seen(index) == []
    (lib / "Imported").mkdir()
    check(home)
    assert index.import_(import_id).waiting is None and files(lib / "Imported") == ["a.jpg"]


def test_a_stopped_batch_remembers_only_what_finished(home):
    index, changes, importer, import_id, lib, inbox = home
    index.save_import(replace(index.import_(import_id), empty_after=False))  # (copies stop between files)
    drop(inbox, "a.jpg", "b.jpg", "c.jpg")
    from homepix_server import incoming

    batch = incoming.check(index, index.import_(import_id), time.time() + LATER)
    stop = threading.Event()
    with changes.held:
        importer.run_batches([batch], progress=lambda done, total: done >= 1 and stop.set(), should_stop=stop.is_set)
    came = files(lib / "Imported")
    assert 1 <= len(came) < 3
    assert len(seen(index)) == len(came)
    check(home)
    assert len(files(inbox)) == 3 and len(files(lib / "Imported")) == 3 and len(seen(index)) == 3


def test_ask_first_waits_for_review_and_unticked_stay(home):
    index, changes, importer, import_id, lib, inbox = home
    index.save_import(replace(index.import_(import_id), ask_first=True))
    drop(inbox, "a.jpg", "b.jpg")
    assert check(home) is None
    assert sorted(f.rel for f, _ in importer.pending(import_id).imports) == ["a.jpg", "b.jpg"]
    assert files(lib / "Imported") == []
    changes.wait(importer.run_review(import_id, [str(inbox / "b.jpg")]), 30)
    assert files(lib / "Imported") == ["a.jpg"] and files(inbox) == ["b.jpg"]
    assert importer.pending(import_id) is None
    check(home)
    assert [f.rel for f, _ in importer.pending(import_id).imports] == ["b.jpg"]
    importer.cancel_review(import_id)
    assert importer.pending(import_id) is None and files(inbox) == ["b.jpg"]


def test_paused_imports_are_not_checked(home):
    index, changes, importer, import_id, lib, inbox = home
    index.save_import(replace(index.import_(import_id), paused=True))
    drop(inbox, "a.jpg")
    assert check(home) is None
    assert files(inbox) == ["a.jpg"] and index.import_(import_id).checked is None


def test_the_status_line_says_imported_and_undo_names_it(home):
    index, changes, importer, import_id, lib, inbox = home
    drop(inbox, "a.jpg", "b.jpg")
    check(home)
    last = changes.last()
    assert (last["summary"], last["canUndo"]) == ("Imported 2 photos from Inbox", True)
    row = index.import_(import_id)
    assert row.imported_count == 2 and row.imported is not None and row.checked is not None


def test_a_crash_partway_through_copies_is_remembered_from_the_journal(home, monkeypatch):
    index, changes, importer, import_id, lib, inbox = home
    from homepix_server import fileops, incoming

    index.save_import(replace(index.import_(import_id), empty_after=False))
    drop(inbox, "a.jpg", "b.jpg")
    batch = incoming.check(index, index.import_(import_id), time.time() + LATER)
    real, n = fileops.copy_file, {"i": 0}

    def dying(*a, **k):
        n["i"] += 1
        if n["i"] == 2:
            raise KeyboardInterrupt  # the computer goes off here
        return real(*a, **k)

    monkeypatch.setattr(fileops, "copy_file", dying)
    with changes.held, pytest.raises(KeyboardInterrupt):
        importer.run_batches([batch])
    monkeypatch.setattr(fileops, "copy_file", real)
    fileops.recover(index)
    check(home)
    assert files(lib / "Imported") == ["a.jpg", "b.jpg"]  # a.jpg not again as a_1.jpg


def test_a_batch_whose_import_was_paused_or_changed_since_is_not_done(home):
    index, changes, importer, import_id, lib, inbox = home
    from homepix_server import incoming

    drop(inbox, "a.jpg")
    batch = incoming.check(index, index.import_(import_id), time.time() + LATER)
    index.save_import(replace(index.import_(import_id), paused=True))
    with changes.held:
        importer.run_batches([batch])
    index.save_import(replace(index.import_(import_id), paused=False, into_rel=""))
    with changes.held:
        importer.run_batches([batch])
    assert files(inbox) == ["a.jpg"] and seen(index) == []


def test_a_review_waiting_when_ask_first_is_turned_off_is_dropped(home):
    index, changes, importer, import_id, lib, inbox = home
    index.save_import(replace(index.import_(import_id), ask_first=True, empty_after=False))
    drop(inbox, "a.jpg")
    check(home)
    index.save_import(replace(index.import_(import_id), ask_first=False))
    check(home)
    assert importer.pending(import_id) is None
    assert importer.run_review(import_id, []) is None
    assert files(lib / "Imported") == ["a.jpg"]


def test_a_check_waits_for_a_queued_review(home):
    index, changes, importer, import_id, lib, inbox = home
    index.save_import(replace(index.import_(import_id), ask_first=True, empty_after=False))
    drop(inbox, "a.jpg")
    check(home)
    with changes.held:  # another change is running: the review's waits its turn
        ticket = importer.run_review(import_id, [])
        checking = threading.Thread(target=importer.check, kwargs={"now": time.time() + LATER})
        checking.start()
    changes.wait(ticket, 30)
    checking.join(30)
    assert importer.pending(import_id) is None
    assert files(lib / "Imported") == ["a.jpg"]


def test_a_file_changed_after_it_was_found_waits_for_the_next_check(home):
    index, changes, importer, import_id, lib, inbox = home
    from homepix_server import incoming

    drop(inbox, "a.jpg")
    batch = incoming.check(index, index.import_(import_id), time.time() + LATER)
    (inbox / "a.jpg").unlink()
    drop(inbox, "a.jpg")  # other content, same name
    with changes.held:
        importer.run_batches([batch])
    assert files(inbox) == ["a.jpg"] and seen(index) == []
    check(home)
    assert files(lib / "Imported") == ["a.jpg"] and len(seen(index)) == 1
