# SPDX-License-Identifier: AGPL-3.0-or-later
"""Finding clutter (the declutter design): the old homepix's descriptions and numbers, scored against the search
readings already in memory. Stand-in readings: each description has a direction of its own."""

import time

import numpy as np
from test_db import row
from test_search_engine import Lib

from homepix_server.db import FaceRow
from homepix_server.declutter.find import JUNK, JUNK_MIN, KEEP, SHARPNESS, Declutter
from homepix_server.search.engine import Search

PHRASES = [p for _, _, ps in JUNK for p in ps] + KEEP


class DistinctText:
    """Each description its own direction (no two alike)."""

    def phrase(self, text: str) -> np.ndarray:
        v = np.zeros(512, np.float32)
        v[PHRASES.index(text) if text in PHRASES else 511] = 1
        return v


def reading(seed: int, **toward: float) -> bytes:
    """A photo's reading: small noise, plus a likeness to some descriptions (phrase → strength)."""
    rng = np.random.default_rng(seed)
    v = rng.standard_normal(512).astype(np.float32) * 0.003
    for phrase, strength in toward.items():
        v[PHRASES.index(phrase.replace("_", " "))] = strength
    return v.astype(np.float16).tobytes()


def junk(lib, seed, **toward):
    return lib.add(vec=reading(seed, **toward))


def declutter(lib) -> Declutter:
    return Declutter(lib.index, Search(lib.index, DistinctText))


def sections(lib) -> dict[str, list[int]]:
    return {s.key: s.ids for s in declutter(lib).sections()}


def test_the_old_apps_descriptions_and_numbers():
    assert [k for k, _, _ in JUNK] == ["ads", "screenshots", "documents", "memes", "accidental"]
    assert [t for _, t, _ in JUNK] == [
        "Ads and flyers", "Screenshots", "Documents and receipts", "Memes and forwarded images", "Accidental shots",
    ]  # fmt: skip
    assert len(PHRASES) == 54 and len(KEEP) == 30
    assert (SHARPNESS, JUNK_MIN) == (100.0, 0.6)


def test_a_screenshot_is_listed_under_screenshots(tmp_path):
    lib = Lib(tmp_path)
    shot = junk(lib, 1, a_screenshot_of_a_phone=0.5)
    lib.add(vec=reading(2))  # (nothing in particular)
    s = declutter(lib).sections()
    assert [(x.key, x.title, x.ids) for x in s] == [("screenshots", "Screenshots", [shot])]
    assert s[0].fingerprints == [lib.index.item(shot).fingerprint]


def test_a_photo_of_people_is_not_listed(tmp_path):
    lib = Lib(tmp_path)
    junk(lib, 1, people=0.5)
    assert sections(lib) == {}


def test_most_likely_first(tmp_path):
    lib = Lib(tmp_path)
    weaker = junk(lib, 1, a_screenshot_of_a_phone=0.3, people=0.28)
    stronger = junk(lib, 2, a_screenshot_of_a_phone=0.5)
    assert sections(lib) == {"screenshots": [stronger, weaker]}


def test_kinds_in_the_old_order(tmp_path):
    lib = Lib(tmp_path)
    shot = junk(lib, 1, a_screenshot_of_a_phone=0.5)
    ad = junk(lib, 2, a_flyer=0.5)
    assert list(sections(lib).items()) == [("ads", [ad]), ("screenshots", [shot])]


def test_below_the_bar_is_not_listed(tmp_path):
    lib = Lib(tmp_path)
    junk(lib, 1, a_screenshot_of_a_phone=0.3, people=0.3)  # (about half the odds each)
    assert sections(lib) == {}


def test_named_person_hidden_kept_and_unread_are_never_listed(tmp_path):
    lib = Lib(tmp_path)
    named = junk(lib, 1, a_receipt=0.5)
    fp = lib.index.item(named).fingerprint
    lib.index.add_faces([FaceRow(fp, 0, 0, 1, 1, 1, None, lib.index.person_id("Ann Lee"), 0, 0, None)])
    hidden = junk(lib, 2, a_receipt=0.5)
    lib.index.db.execute("UPDATE items SET hidden = 1 WHERE id = ?", (hidden,))
    kept = junk(lib, 3, a_receipt=0.5)
    lib.index.db.execute("INSERT INTO declutter_kept VALUES (?)", (lib.index.item(kept).fingerprint,))
    lib.add(read=False)
    listed = junk(lib, 4, a_receipt=0.5)
    assert sections(lib) == {"documents": [listed]}


def test_a_hidden_face_of_someone_named_does_not_keep_a_photo_off(tmp_path):
    lib = Lib(tmp_path)
    shot = junk(lib, 1, a_meme=0.5)
    fp = lib.index.item(shot).fingerprint
    lib.index.add_faces([FaceRow(fp, 0, 0, 1, 1, 1, None, lib.index.person_id("Ann Lee"), 0, 1, None)])
    assert sections(lib) == {"memes": [shot]}


def test_same_bytes_copies_are_each_listed_and_kept_together(tmp_path):
    lib = Lib(tmp_path)
    lib.index.upsert(lib.lib, [row(f"{n}.jpg", "2025-06-01 10:00:00", fp="same") for n in ("a", "b")])
    lib.index.put_vectors([("same", reading(1, a_flyer=0.5))])
    both = sorted(c.id for c in lib.index.search_candidates([], "fingerprint = 'same'", []))
    assert sorted(sections(lib)["ads"]) == both
    lib.index.db.execute("INSERT INTO declutter_kept VALUES ('same')")
    assert sections(lib) == {}


def test_ids_of_a_section_and_an_unknown_one(tmp_path):
    lib = Lib(tmp_path)
    shot = junk(lib, 1, a_screenshot_of_a_phone=0.5)
    d = declutter(lib)
    assert d.ids_of("screenshots") == [shot]
    assert d.ids_of("ads") == []
    assert d.ids_of("nonsense") is None


def test_odds_match_the_old_app(tmp_path):
    lib = Lib(tmp_path)
    vec = reading(7, a_screenshot_of_a_phone=0.31, a_flyer=0.29, people=0.27)
    shot = lib.add(vec=vec)
    m = np.frombuffer(vec, np.float16).astype(np.float32)
    logits = SHARPNESS * np.array([m @ DistinctText().phrase(p) for p in PHRASES])
    odds = np.exp(logits - logits.max())
    odds /= odds.sum()
    n_junk = sum(len(ps) for _, _, ps in JUNK)
    assert odds[:n_junk].sum() >= JUNK_MIN  # (the old app lists it)
    assert sections(lib) == {"screenshots": [shot]}


def test_60000_readings_take_under_300_ms(tmp_path):
    lib = Lib(tmp_path)
    n = 60_000
    fps = [f"f{i:06d}" for i in range(n)]
    lib.index.upsert(lib.lib, [row(f"{fp}.jpg", "2025-06-01 10:00:00", fp=fp) for fp in fps])
    mat = (np.random.default_rng(0).standard_normal((n, 512)) * 0.05).astype(np.float16)
    lib.index.put_vectors([(fp, mat[i].tobytes()) for i, fp in enumerate(fps)])
    d = declutter(lib)
    d.sections()  # (the first loads the readings and the descriptions)
    best = min(_timed(d) for _ in range(3))
    assert best < 0.3, best


def _timed(d):
    start = time.perf_counter()
    d.sections()
    return time.perf_counter() - start
