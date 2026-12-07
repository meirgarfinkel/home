# SPDX-License-Identifier: AGPL-3.0-or-later
"""Perceptual hashes, worked out in the background from the viewer's previews."""

import random
import time

from PIL import Image
from synthetic import _picture
from test_db import row

from homepix_server import views
from homepix_server.db import Index
from homepix_server.duplicates.phash import phash
from homepix_server.duplicates.reader import DupReader


def setup(tmp_path, *fps, made=None):
    index = Index(tmp_path / "index.db")
    lib = index.add_library("drive-1", "Pictures", "Pictures")
    index.upsert(lib, [row(f"{fp}.jpg", f"2026-03-{i + 1:02d} 10:00:00", fp=fp) for i, fp in enumerate(fps)])
    folder = tmp_path / "views"
    for n, fp in enumerate(fps if made is None else made):
        views.save_preview(_picture(random.Random(n), 400, 300), fp, folder)
    return index, folder


def test_reader_hashes_unhashed_photos_from_their_previews(tmp_path):
    index, folder = setup(tmp_path, "aa11", "bb22")
    assert DupReader(index, folder).read_some() == 2
    assert index.unhashed_count() == 0
    with Image.open(views.screen_path(folder, "aa11", views.PREVIEW)) as p:
        p.thumbnail((320, 320))
        want = phash(p)
    assert index.db.execute("SELECT phash FROM items WHERE fingerprint = 'aa11'").fetchone()[0] == want


def test_reader_skips_a_broken_preview_once(tmp_path):
    index, folder = setup(tmp_path, "aa11", "bb22", made=["bb22"])
    reader = DupReader(index, folder)
    views.screen_path(folder, "aa11", views.PREVIEW).parent.mkdir(parents=True, exist_ok=True)
    views.screen_path(folder, "aa11", views.PREVIEW).write_bytes(b"not a picture")
    assert reader.read_some() == 1
    assert reader.read_some() == 0  # (not tried again until the next start)
    assert index.unhashed_count() == 1


def test_it_reads_in_the_background_until_stopped(tmp_path):
    index, folder = setup(tmp_path, "aa11")
    reader = DupReader(index, folder)
    reader.start()
    try:
        deadline = time.monotonic() + 5
        while index.unhashed_count() and time.monotonic() < deadline:
            time.sleep(0.02)
    finally:
        reader.stop()
    assert index.unhashed_count() == 0
