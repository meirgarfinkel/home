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
