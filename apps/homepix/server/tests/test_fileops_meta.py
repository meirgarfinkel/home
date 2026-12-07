# SPDX-License-Identifier: AGPL-3.0-or-later
"""Writing details into a photo's own file as a step in the journal (`meta`), undoable; and "not duplicates"
(`apart`), a change to the index alone. Writing changes the file's bytes and so its fingerprint: what's known about
the photo by fingerprint follows it. Synthetic photos only; each test has its own Trash."""

import datetime as dt
import random
import shutil

import numpy as np
import pytest
from synthetic import write_photo

from homepix_server import fileops as fo
from homepix_server import thumbs, views
from homepix_server.changes import Changes
from homepix_server.db import FaceRow, Index
from homepix_server.indexer import Indexer
from homepix_server.media import metadata

pytestmark = pytest.mark.skipif(shutil.which("exiftool") is None, reason="ExifTool isn't installed here")


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))
    lib = tmp_path / "lib"
    write_photo(lib / "2024/IMG_1.jpg", dt.datetime(2024, 5, 1, 10), random.Random(1), size=(64, 48))
    index = Index(tmp_path / "data" / "index.db")
    indexer = Indexer(index, tmp_path / "data" / "thumbs")
    index.media_dirs = (indexer.thumbs_dir, indexer.views_dir)
    indexer.add_folder(lib)
    indexer.run_pass()
    return index, indexer, lib


def item(index, rel="2024/IMG_1.jpg"):
    return index.item_at(index.libraries()[0].id, rel)


def meta_step(path, edit):
    d = metadata.read([path])[str(path)]
    new = metadata.changes(path, d, edit)
    return {"action": "meta", "src": str(path), "dst": str(path), "before": {"old": metadata.values_before(d, new),
                                                                            "new": new}}  # fmt: skip


def know(index, fp):
    """Faces, a faces-read mark, a search reading and a "not duplicates" pair, all by fingerprint."""
    v = np.ones(512, np.float16).tobytes()
    index.add_faces([FaceRow(fp, 0.1, 0.1, 0.2, 0.2, 0.9, b"\0" * 16, None, 0, 0, None, 100.0)])
    index.put_vectors([(fp, v)])
    with index.tx(items=False) as db:
        db.execute("INSERT INTO faces_read (fingerprint) VALUES (?)", (fp,))
        db.execute("INSERT INTO dup_apart (a, b) VALUES (?, ?)", tuple(sorted((fp, "zz-other"))))


def known(index, fp) -> tuple:
    q = lambda sql: index.db.execute(sql, (fp,)).fetchone()[0]  # noqa: E731
    return (
        q("SELECT count(*) FROM faces WHERE fingerprint = ?"),
        q("SELECT count(*) FROM faces_read WHERE fingerprint = ?"),
        q("SELECT count(*) FROM search_vectors WHERE fingerprint = ?"),
        q("SELECT count(*) FROM dup_apart WHERE a = ? OR b = ?".replace("b = ?", "b = ?1").replace("a = ?", "a = ?1")),
    )


def test_meta_writes_and_undo_restores_details_and_fingerprint(home):
    index, _, lib = home
    p = lib / "2024/IMG_1.jpg"
    before = item(index).fingerprint
    r = fo.run(index, "details", "Gave IMG_1.jpg details", [meta_step(p, metadata.Edit(description="Picnic"))])
    assert r.finished == 1 and not r.skipped
    assert metadata.read([p])[str(p)].description == "Picnic"
    now = item(index)
    assert now.fingerprint != before
    assert thumbs.path(index.media_dirs[0], now.fingerprint, 256).is_file()  # (its thumbnails follow it)
    assert views.screen_path(index.media_dirs[1], now.fingerprint, views.PREVIEW).is_file()
    fo.undo(index)
    assert metadata.read([p])[str(p)].description == ""
    assert item(index).fingerprint == before


def test_meta_moves_faces_vectors_and_read_mark_to_the_new_fingerprint_and_back_on_undo(home):
    index, _, lib = home
    old = item(index).fingerprint
    know(index, old)
    fo.run(index, "details", "x", [meta_step(lib / "2024/IMG_1.jpg", metadata.Edit(description="Picnic"))])
    new = item(index).fingerprint
    assert known(index, new) == (1, 1, 1, 1)
    assert known(index, old) == (0, 0, 0, 0)
    fo.undo(index)
    assert known(index, old) == (1, 1, 1, 1)
    assert known(index, new) == (0, 0, 0, 0)


def test_meta_copies_keyed_data_when_an_exact_copy_keeps_the_old_fingerprint(home):
    index, indexer, lib = home
    shutil.copy2(lib / "2024/IMG_1.jpg", lib / "2024/IMG_1 copy.jpg")
    indexer.run_pass()
    old = item(index).fingerprint
    assert item(index, "2024/IMG_1 copy.jpg").fingerprint == old
    know(index, old)
    fo.run(index, "details", "x", [meta_step(lib / "2024/IMG_1.jpg", metadata.Edit(description="Picnic"))])
    new = item(index).fingerprint
    assert known(index, new) == (1, 1, 1, 1)
    assert known(index, old) == (1, 1, 1, 1)  # (the copy still has them)
    fo.undo(index)
    assert known(index, old) == (1, 1, 1, 1)
    assert known(index, new) == (0, 0, 0, 0)


def test_meta_on_a_missing_file_is_skipped(home):
    index, _, lib = home
    p = lib / "2024/IMG_1.jpg"
    step = meta_step(p, metadata.Edit(description="Picnic"))
    p.unlink()
    r = fo.run(index, "details", "x", [step])
    assert r.finished == 0 and r.skipped[0][1] == "it isn't there any more"


def test_meta_follows_a_rename_in_the_same_change(home):
    index, _, lib = home
    p, q = lib / "2024/IMG_1.jpg", lib / "2024/2024_06_02_08_30_00.jpg"
    steps = fo.plan_moves([(str(p), str(q))]) + [meta_step(p, metadata.Edit(description="Picnic"))]
    r = fo.run(index, "details", "x", steps)
    assert r.finished == 2
    assert metadata.read([q])[str(q)].description == "Picnic"
    fo.undo(index)
    assert p.exists() and metadata.read([p])[str(p)].description == ""


def test_recover_meta_finished_and_not(home, tmp_path):
    index, _, lib = home
    p = lib / "2024/IMG_1.jpg"
    old = item(index).fingerprint
    know(index, old)
    done = meta_step(p, metadata.Edit(description="Picnic"))
    other = lib / "2024/IMG_2.jpg"
    write_photo(other, dt.datetime(2024, 5, 2, 10), random.Random(2), size=(64, 48))
    home[1].run_pass()
    not_done = meta_step(other, metadata.Edit(description="Beach"))
    # a crash after the first file was written, before it was marked finished; ExifTool's temporary file left
    places = fo.Places(index)
    op_id = fo._journal(index, places, "details", "x", [done, not_done], None)
    metadata.write(p, done["before"]["new"])
    tmp = metadata.exiftool_temp_file(other)
    open(tmp, "wb").close()
    fo.recover(index)
    steps = {s["src"]: s["done"] for s in fo._steps(index.db, "op_id = ?", (op_id,))}
    assert steps == {str(p): fo.FINISHED, str(other): fo.SKIPPED}
    assert not (lib / "2024" / "IMG_2.jpg_exiftool_tmp").exists()
    assert known(index, item(index).fingerprint) == (1, 1, 1, 1)  # (the index followed the finished one)
    assert thumbs.path(index.media_dirs[0], item(index).fingerprint, 256).is_file()


def test_apart_step_and_its_undo(home):
    index, _, _ = home
    pairs = [["a", "b"], ["c", "c"]]
    step = {"action": "apart", "src": None, "dst": None,
            "before": {"old": {"pairs": pairs, "apart": False}, "new": {"pairs": pairs, "apart": True}}}  # fmt: skip
    v = index.dups_changed()
    fo.run(index, "apart", "Marked 2 groups as not duplicates", [step])
    assert index.apart_pairs() == {("a", "b"), ("c", "c")}
    assert index.dups_changed() > v
    fo.undo(index)
    assert index.apart_pairs() == set()


def test_changes_keeps_a_plans_exception(home):
    index, _, _ = home
    changes = Changes(index)
    changes.start()
    try:

        def plan():
            raise LookupError("stale")

        ticket = changes.submit("trash", "x", plan)
        changes.wait(ticket, 5)
        assert isinstance(changes.error(ticket), LookupError)
    finally:
        changes.stop()
