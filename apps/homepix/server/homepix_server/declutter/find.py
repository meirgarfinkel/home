# SPDX-License-Identifier: AGPL-3.0-or-later
"""Photos that may be junk (the declutter design), as the old homepix's `junk.py` found them: each photo's search
reading is compared with short descriptions of junk and of ordinary photos worth keeping, the way the search model
sorts a picture into one of several kinds. A photo is listed when the junk descriptions take at least JUNK_MIN of
the odds, under the kind of junk that fits it best. Nothing is stored: the list is worked out again each time,
from the readings search already holds in memory."""

import threading
from dataclasses import dataclass

import numpy as np

from ..db import Index
from ..search.engine import Search

# (key, what the page calls it, descriptions of it): the old app's, in its order
JUNK = [
    ("ads", "Ads and flyers", ["an advertisement", "a flyer", "a promotional poster", "a brochure", "a sale sign"]),
    (
        "screenshots",
        "Screenshots",
        ["a screenshot of a phone", "a screenshot of a computer screen", "a screenshot of a chat", "a web page"],
    ),
    (
        "documents",
        "Documents and receipts",
        ["a receipt", "a scanned document", "a page of printed text", "a form", "a bill"],
    ),
    ("memes", "Memes and forwarded images", ["a meme", "a greeting card with text", "an image with a caption"]),
    (
        "accidental",
        "Accidental shots",
        [
            "a blurry accidental photo",
            "the floor",
            "the inside of a pocket",
            "a completely black photo",
            "a blank wall",
            "the ceiling",
            "a finger over the camera lens",
        ],
    ),
]
# what ordinary photos show: the more of these, the fewer good photos are mistaken for junk
KEEP = [
    "people",
    "a family",
    "a child",
    "a baby",
    "friends together",
    "a selfie",
    "a portrait",
    "a group photo",
    "a wedding",
    "a birthday party",
    "a holiday celebration",
    "a pet",
    "a dog",
    "a cat",
    "a landscape",
    "the beach",
    "mountains",
    "a city street",
    "a building",
    "a garden",
    "flowers",
    "food on a table",
    "a meal",
    "a trip",
    "a park",
    "a sunset",
    "the sea",
    "a car",
    "a room in a house",
    "kids playing",
]
SHARPNESS = 100.0  # how the search model turns likeness into odds (its training scale)
JUNK_MIN = 0.6  # listed when the junk descriptions take at least this share of the odds

# which kind each description is (-1: worth keeping)
_KINDS = np.array([k for k, (_, _, ps) in enumerate(JUNK) for _ in ps] + [-1] * len(KEEP))


@dataclass(frozen=True)
class Section:
    key: str
    title: str
    ids: list[int]  # most likely junk first
    fingerprints: list[str]


class Declutter:
    def __init__(self, index: Index, search: Search):
        self.index = index
        self.search = search
        self._vecs: np.ndarray | None = None
        self._lock = threading.Lock()

    def _descriptions(self) -> np.ndarray:
        """The descriptions as readings, worked out once (ModelMissing when the text model isn't here)."""
        with self._lock:
            if self._vecs is None:
                phrases = [p for _, _, ps in JUNK for p in ps] + KEEP
                self._vecs = np.array([self.search.phrase(p) for p in phrases], np.float32)
            return self._vecs

    def sections(self) -> list[Section]:
        """The kinds in JUNK's order, those with nothing in them left out. (Every reading is scored at once; only
        the few that may be junk are looked up in the index.)"""
        vecs = self._descriptions()
        fps, row, like = self.search.likeness(vecs)
        if not len(like):
            return []
        logits = SHARPNESS * like
        logits -= logits.max(axis=1, keepdims=True)
        odds = np.exp(logits)
        odds /= odds.sum(axis=1, keepdims=True)
        share = odds[:, _KINDS >= 0].sum(axis=1)
        maybe = [int(i) for i in np.flatnonzero(share >= JUNK_MIN) if row.get(fps[i]) == i]
        never = self.index.named_fingerprints() | self.index.kept_fingerprints()
        at = {fps[i]: i for i in maybe if fps[i] not in never}
        items = self.index.items_with_fingerprints(list(at))
        kinds = np.stack([odds[:, k == _KINDS].sum(axis=1) for k in range(len(JUNK))], axis=1)
        found: list[list[tuple[float, int, str]]] = [[] for _ in JUNK]
        for item_id, fp in items:
            i = at[fp]
            found[int(kinds[i].argmax())].append((-float(share[i]), item_id, fp))
        for f in found:
            f.sort()
        return [
            Section(key, title, [i for _, i, _ in found[k]], [fp for _, _, fp in found[k]])
            for k, (key, title, _) in enumerate(JUNK)
            if found[k]
        ]

    def ids_of(self, key: str) -> list[int] | None:
        """A section's photos, in its order ([] when it has none; None for no such kind)."""
        if key not in {k for k, _, _ in JUNK}:
            return None
        return next((s.ids for s in self.sections() if s.key == key), [])
