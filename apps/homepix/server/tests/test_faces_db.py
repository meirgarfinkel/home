# SPDX-License-Identifier: AGPL-3.0-or-later
"""The index's part in finding faces: which photos were read for faces, and each face's size."""

from test_db import row
from test_search_db import library

from homepix_server.db import FaceRow


def test_photos_not_read_for_faces_come_newest_first_once_per_fingerprint(tmp_path):
    index, _ = library(
        tmp_path,
        row("old.jpg", "2024-01-01 10:00:00", fp="f1"),
        row("new.jpg", "2026-03-02 10:00:00", fp="f2"),
        row("copy/new.jpg", "2026-03-02 10:00:00", fp="f2"),
        row("clip.mp4", "2026-05-01 10:00:00", kind="video", fp="v1"),
    )
    assert [fp for _, fp in index.unread_for_faces(10)] == ["f2", "f1"]


def test_putting_faces_marks_the_photo_read(tmp_path):
    index, _ = library(
        tmp_path, row("a.jpg", "2026-03-02 10:00:00", fp="f1"), row("b.jpg", "2026-03-03 10:00:00", fp="f2")
    )
    before = index.faces_changed()
    index.put_faces("f1", [FaceRow("f1", 0.1, 0.1, 0.2, 0.2, 0.9, b"\0" * 512, None, 0, 0, None, px=120.0)])
    index.put_faces("f2", [])
    assert index.unread_for_faces(10) == []
    assert index.db.execute("SELECT fingerprint, px FROM faces").fetchall() == [("f1", 120.0)]
    assert index.faces_changed() > before


def test_once_every_photo_is_read_the_index_isnt_searched_again_until_photos_change(tmp_path):
    index, lib = library(tmp_path, row("a.jpg", "2026-03-02 10:00:00", fp="f1"))
    index.put_faces("f1", [])
    assert index.unread_for_faces(10, [lib]) == []
    asked = []
    index.db.set_trace_callback(asked.append)
    assert index.unread_for_faces(10, [lib]) == []
    index.db.set_trace_callback(None)
    assert not any("faces_read" in q for q in asked)
    index.upsert(lib, [row("b.jpg", "2026-03-03 10:00:00", fp="f2")])
    assert [fp for _, fp in index.unread_for_faces(10, [lib])] == ["f2"]
