# SPDX-License-Identifier: AGPL-3.0-or-later
"""One change to files at a time (PIX-4.6): changes run in order on their own thread, the indexer waits while
one runs, stopping waits for the one under way, and a change a crash interrupted is recovered at start."""

import datetime as dt
import os
import random
import threading
import time

import pytest
from starlette.testclient import TestClient
from synthetic import write_photo

from home_core.helper import HelperStatus
from home_core.launch import LaunchContext
from home_core.places import Places
from homepix_server import changes as ch
from homepix_server import fileops as fo
from homepix_server.app import create_app
from homepix_server.db import Index
from homepix_server.indexer import Indexer


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))
    monkeypatch.setenv("HOME_DATA_DIR", str(tmp_path / "data"))
    lib = tmp_path / "lib"
    for i in range(3):
        write_photo(lib / f"{i}.jpg", dt.datetime(2024, 5, 1, 10, i), random.Random(i), size=(64, 48))
    index = Index(tmp_path / "data" / "index.db")
    indexer = Indexer(index, tmp_path / "data" / "thumbs")
    indexer.add_folder(lib)
    indexer.run_pass()
    changes = ch.Changes(index)
    indexer.held = changes.held
    changes.start()
    yield index, indexer, lib, changes
    changes.stop()


def blocking(monkeypatch):
    """fileops.run made to wait for `go` (and to record when each started and ended)."""
    go, started, log = threading.Event(), threading.Event(), []
    real = fo.run

    def run(index, kind, summary, steps, *a, **k):
        log.append(("start", summary))
        started.set()
        go.wait(5)
        out = real(index, kind, summary, steps, *a, **k)
        log.append(("end", summary))
        return out

    monkeypatch.setattr(ch.fileops, "run", run)
    return go, started, log


def test_two_changes_asked_at_once_run_one_after_the_other(home, monkeypatch):
    index, _, lib, changes = home
    go, _, log = blocking(monkeypatch)
    a = changes.submit("trash", "A", lambda: fo.plan_trash([lib / "0.jpg"]))
    b = changes.submit("trash", "B", lambda: fo.plan_trash([lib / "1.jpg"]))
    go.set()
    changes.wait(b, 5)
    changes.wait(a, 5)
    assert log == [("start", "A"), ("end", "A"), ("start", "B"), ("end", "B")]


def test_a_change_asked_while_one_runs_isnt_lost(home, monkeypatch):
    index, _, lib, changes = home
    go, started, _ = blocking(monkeypatch)
    changes.submit("trash", "Deleted 0.jpg", lambda: fo.plan_trash([lib / "0.jpg"]))
    started.wait(5)
    b = changes.submit("trash", "Deleted 1.jpg", lambda: fo.plan_trash([lib / "1.jpg"]))
    assert changes.busy()
    assert changes.last()["summary"] == "Deleted 1.jpg"
    assert changes.last()["state"] == "waiting"
    go.set()
    changes.wait(b, 5)
    assert changes.last()["state"] == "done" and changes.last()["canUndo"] is True
    assert not (lib / "0.jpg").exists() and not (lib / "1.jpg").exists()


def test_the_indexer_waits_for_a_change(home, monkeypatch):
    index, indexer, lib, changes = home
    go, started, _ = blocking(monkeypatch)
    t = changes.submit("move", "Moved", lambda: fo.plan_into([lib / "0.jpg"], lib / "sub", "move"))
    started.wait(5)
    passing = threading.Thread(target=indexer.run_pass)
    passing.start()
    time.sleep(0.3)
    assert passing.is_alive()  # waiting for the change
    go.set()
    changes.wait(t, 5)
    passing.join(5)
    rows = sorted(r[0] for r in index.db.execute("SELECT rel_path FROM items"))
    assert rows == ["1.jpg", "2.jpg", "sub/0.jpg"]  # nothing lost, nothing doubled


def test_stopping_waits_for_the_change_under_way(home, monkeypatch):
    index, _, lib, changes = home
    go, started, _ = blocking(monkeypatch)
    changes.submit("trash", "Deleted 0.jpg", lambda: fo.plan_trash([lib / "0.jpg"]))
    started.wait(5)
    stopping = threading.Thread(target=changes.stop)
    stopping.start()
    time.sleep(0.3)
    assert stopping.is_alive()
    go.set()
    stopping.join(5)
    assert not stopping.is_alive()
    assert index.db.execute("SELECT state FROM ops").fetchone()[0] == "done"


def test_undo_and_redo_go_through_the_same_queue(home):
    index, _, lib, changes = home
    changes.wait(changes.submit("trash", "Deleted 0.jpg", lambda: fo.plan_trash([lib / "0.jpg"])), 5)
    changes.wait(changes.undo(), 5)
    assert (lib / "0.jpg").exists() and changes.last()["canRedo"] is True
    changes.wait(changes.redo(), 5)
    assert not (lib / "0.jpg").exists()


def test_a_crash_partway_is_recovered_at_start(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))
    monkeypatch.setenv("HOME_DATA_DIR", str(tmp_path / "data"))
    lib = tmp_path / "lib"
    write_photo(lib / "a.jpg", dt.datetime(2024, 5, 1), random.Random(1), size=(64, 48))
    index = Index(tmp_path / "data" / "index.db")
    indexer = Indexer(index, tmp_path / "data" / "thumbs")
    indexer.add_folder(lib)
    indexer.run_pass()
    # a move caught by a crash at its hidden name
    with index.tx() as db:
        db.execute("INSERT INTO ops (id, kind, summary, started, state) VALUES (1, 'move', 'Moved', 'x', 'running')")
        db.execute(
            "INSERT INTO op_steps (op_id, seq, action, src, dst, done) VALUES (1, 0, 'move', ?, ?, 1)",
            (str(lib / "a.jpg"), str(lib / "b.jpg")),
        )
    os.rename(lib / "a.jpg", lib / ".homepix-moving-1-0")
    ctx = LaunchContext(
        places=Places("homepix"), helper=type("H", (), {"status": HelperStatus("off")})(), secret="s",
        port=47250, tailnet_host=lambda: "homepix.tail1.ts.net",
    )  # fmt: skip
    app = create_app(ctx, None, index=index, indexer=indexer, thumbs_dir=indexer.thumbs_dir)
    with TestClient(app, client=("127.0.0.1", 50000)):
        pass  # starting up recovers
    assert index.db.execute("SELECT state FROM ops WHERE id = 1").fetchone()[0] == "interrupted"
    assert not (lib / ".homepix-moving-1-0").exists()
    assert sorted(r[0] for r in index.db.execute("SELECT rel_path FROM items")) == sorted(
        p.name for p in lib.iterdir() if p.suffix == ".jpg"
    )


# --- from the final review --------------------------------------------------------------------------------


def make_ctx():
    return LaunchContext(
        places=Places("homepix"), helper=type("H", (), {"status": HelperStatus("off")})(), secret="s",
        port=47250, tailnet_host=lambda: "homepix.tail1.ts.net",
    )  # fmt: skip


def test_stopping_doesnt_wait_for_a_long_index_pass(home, monkeypatch):
    """A change queued while the indexer holds the library (a first index can take hours): stopping tells the
    indexer first, so it lets go, the change runs, and everything stops promptly."""
    from homepix_server.app import shut_down

    index, indexer, lib, changes = home
    holding = threading.Event()

    def endless_pass():  # a library that takes forever to index, until told to stop
        with indexer.held:
            holding.set()
            while not indexer._stop.is_set():
                time.sleep(0.02)

    monkeypatch.setattr(indexer, "run_pass", endless_pass)
    indexer.start()
    holding.wait(5)
    t = changes.submit("trash", "Deleted 0.jpg", lambda: fo.plan_trash([lib / "0.jpg"]))
    stopping = threading.Thread(target=shut_down, args=(indexer, changes), daemon=True)
    stopping.start()
    stopping.join(3)
    assert not stopping.is_alive(), "stopping hung behind the index pass"
    assert changes.done(t) and not (lib / "0.jpg").exists()  # the queued change ran before stopping


def test_a_change_waits_for_one_batch_of_indexing_not_the_whole_pass(home, monkeypatch):
    index, indexer, lib, changes = home
    for i in range(3, 3 + 3 * 40):  # many new photos: a long pass
        write_photo(lib / "new" / f"{i}.jpg", dt.datetime(2024, 6, 1, 10, i % 60), random.Random(i), size=(64, 48))
    real = indexer._read
    reading = threading.Event()

    def slow(*a, **k):
        reading.set()
        time.sleep(0.03)
        return real(*a, **k)

    monkeypatch.setattr(indexer, "_read", slow)
    passing = threading.Thread(target=indexer.run_pass)
    passing.start()
    reading.wait(5)
    t0 = time.monotonic()
    changes.wait(changes.submit("trash", "Deleted 0.jpg", lambda: fo.plan_trash([lib / "0.jpg"])), 10)
    waited = time.monotonic() - t0
    assert passing.is_alive(), "the change should finish while the pass is still going"
    passing.join(30)
    assert waited < 2.5 and not (lib / "0.jpg").exists()
    rows = {r[0] for r in index.db.execute("SELECT rel_path FROM items")}
    assert "0.jpg" not in rows and len([r for r in rows if r.startswith("new/")]) == 120  # nothing lost or doubled


def test_a_delete_the_trash_refused_isnt_reported_as_done(home, monkeypatch):
    from homepix_server import trash

    index, _, lib, changes = home

    def refuse(path):
        raise trash.TrashError("There's no Trash on the drive that HomePix can use")

    monkeypatch.setattr(trash, "reserve", refuse)
    changes.wait(changes.submit("trash", "Deleted 0.jpg", lambda: fo.plan_trash([lib / "0.jpg"])), 5)
    last = changes.last()
    assert last["summary"] == "Couldn't delete 0.jpg: There's no Trash on the drive that HomePix can use"
    assert last["canUndo"] is False and (lib / "0.jpg").exists()


def test_a_failed_import_says_couldnt_import(home, tmp_path):
    index, indexer, lib, changes = home
    gone = [
        {"action": "move", "src": str(tmp_path / "Inbox" / f"{i}.jpg"), "dst": str(lib / f"n{i}.jpg")} for i in (1, 2)
    ]
    changes.wait(changes.submit("import", "Imported 2 photos from Inbox", lambda: gone), 5)
    assert changes.last()["summary"].startswith("Couldn't import 2 photos from Inbox: ")


def test_recovery_leaves_a_change_on_an_absent_drive_for_later(tmp_path, monkeypatch):
    """At start (often before an external drive mounts), a change whose files are on a drive that isn't there is
    left to finish when it is, never decided as "not there"."""
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))
    monkeypatch.setenv("HOME_DATA_DIR", str(tmp_path / "data"))
    drive = tmp_path / "drive"
    lib = drive / "Pictures"
    write_photo(lib / "a.jpg", dt.datetime(2024, 5, 1), random.Random(1), size=(64, 48))
    index = Index(tmp_path / "data" / "index.db")
    indexer = Indexer(index, tmp_path / "data" / "thumbs")
    indexer.add_folder(lib)
    indexer.run_pass()
    with index.tx() as db:
        db.execute("INSERT INTO ops (id, kind, summary, started, state) VALUES (1, 'move', 'Moved', 'x', 'running')")
        db.execute(
            "INSERT INTO op_steps (op_id, seq, action, src, dst, done) VALUES (1, 0, 'move', ?, ?, 1)",
            (str(lib / "a.jpg"), str(lib / "sub" / "a.jpg")),
        )
    os.rename(lib / "a.jpg", lib / ".homepix-moving-1-0")
    drive.rename(tmp_path / "unplugged")
    fo.recover(index)
    assert index.db.execute("SELECT state FROM ops WHERE id = 1").fetchone()[0] == "running"  # left for later
    (tmp_path / "unplugged").rename(drive)
    fo.recover(index)
    assert index.db.execute("SELECT state FROM ops WHERE id = 1").fetchone()[0] == "interrupted"
    assert not (lib / ".homepix-moving-1-0").exists()
    assert (lib / "a.jpg").exists() or (lib / "sub" / "a.jpg").exists()


def test_one_broken_change_doesnt_stop_recovery(home, monkeypatch):
    index, _, lib, _ = home
    with index.tx() as db:
        db.execute("INSERT INTO ops (id, kind, summary, started, state) VALUES (9, 'move', 'Moved', 'x', 'running')")
    monkeypatch.setattr(fo, "_second_phase_started", lambda *a: (_ for _ in ()).throw(RuntimeError("damaged")))
    notes = fo.recover(index)  # doesn't raise: the server still starts
    assert len(notes) == 1 and "damaged" in notes[0]
