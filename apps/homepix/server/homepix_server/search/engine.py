# SPDX-License-Identifier: AGPL-3.0-or-later
"""Searching (the search design): every part typed must hold. People and a date narrow the photos (SQL over faces
and the taken date); a description scores every photo's reading against the phrase.

What counts as a match is judged against the whole library's scores for that phrase (as the old homepix's
search did): there's no fixed number that means "match", so photos must stand well above a typical photo's
score, by median-based statistics a few strong matches don't skew. Judging against the whole library, not the
narrowed photos, keeps "on a boat" among someone's photos meaning a boat even if most of theirs are on one.

The readings are held in memory (reading them all from SQLite takes longer than the search) and reloaded when
new ones are written."""

import datetime as dt
import threading
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from ..db import Candidate, Index
from .model import ModelMissing
from .words import Reading, Which, read

CLEAR = 2.0  # a match: at least this many spreads above a typical photo's score
NEAR = 1.0  # possibly related: at least this many
MAX_NEAR = 8
CHUNK = 32_768  # readings scored at a time (float16 → float32 a chunk at a time keeps memory bounded)
GUESSED = "file-modified"
GUESSED_TITLE = "Date guessed from when the file changed"


@dataclass(frozen=True)
class Group:
    key: str  # "matches", "related", "guessed", or a month "YYYY-MM"
    title: str | None
    ids: list[int]


@dataclass(frozen=True)
class Found:
    parts: list[str]
    which: list[Which]
    groups: list[Group]
    total: int
    reading: tuple[int, int]  # (photos read for search, all photos)
    problem: str | None
    nothing: str | None


class Search:
    def __init__(self, index: Index, text_model: Callable[[], object]):
        self.index = index
        self._make_text = text_model
        self._text = None
        self._lock = threading.Lock()
        self._version = -1
        self._fps: list[str] = []
        self._row: dict[str, int] = {}
        self._mat = np.zeros((0, 512), np.float16)

    def run(self, text: str, today: dt.date | None = None) -> Found:
        people = {name: pid for pid, name in self.index.people()}
        r = read(text, list(people), today or dt.date.today())
        reading = self.index.reading_progress()

        def done(groups: list[Group], problem: str | None = None) -> Found:
            total = sum(len(g.ids) for g in groups)
            nothing = nothing_found(r) if total == 0 and not r.which and not problem else None
            return Found(r.parts, r.which, groups, total, reading, problem, nothing)

        if r.which:
            return done([])
        person_ids = [people[n] for n in r.people]
        where, args = r.dates.sql() if r.dates else ("1", [])
        if not r.words:
            cands = self.index.search_candidates(person_ids, where, args)
            return done(self._by_month(cands, r))
        try:
            phrase = self._text_model().phrase(r.words)
        except ModelMissing as e:
            return done([], f"Search by description isn't ready yet: {e}")
        return done(self._described(phrase, person_ids, where, args, r))

    # --- without a description: newest first, by month ------------------------------------------------------

    def _by_month(self, cands: list[Candidate], r: Reading) -> list[Group]:
        groups: dict[str, list[int]] = {}
        guessed = []
        for c in cands:
            if r.dates and c.taken_source == GUESSED:
                guessed.append(c.id)
            elif c.taken:
                groups.setdefault(c.taken[:7], []).append(c.id)
            else:
                groups.setdefault("undated", []).append(c.id)
        out = [Group(k, "No date" if k == "undated" else None, v) for k, v in groups.items()]
        return out + ([Group("guessed", GUESSED_TITLE, guessed)] if guessed else [])

    # --- with a description ------------------------------------------------------------------------------

    def _described(self, phrase: np.ndarray, person_ids, where, args, r: Reading) -> list[Group]:
        fps, row, scores = self._scores(phrase)
        if not fps:
            return []
        if len(scores) < 8:  # too few to tell what's typical: everything scored is a match
            clear = near = -np.inf
        else:
            typical = float(np.median(scores))
            spread = max(1.4826 * float(np.median(np.abs(scores - typical))), 0.005)
            clear, near = typical + CLEAR * spread, typical + NEAR * spread
        if person_ids or r.dates:
            cands = self.index.search_candidates(person_ids, where, args)
        else:  # the whole library: only what could be shown is asked for
            above = np.flatnonzero(scores >= clear)
            band = np.flatnonzero((scores >= near) & (scores < clear))
            band = band[np.argsort(-scores[band])][: MAX_NEAR * 8]
            wanted = [fps[i] for i in np.concatenate([above, band])]
            cands = []
            for start in range(0, len(wanted), 900):
                part = wanted[start : start + 900]
                cands += self.index.search_candidates([], f"fingerprint IN ({', '.join('?' * len(part))})", part)
        matches, related, guessed = [], [], []
        for c in cands:
            i = row.get(c.fingerprint)
            if i is None:
                continue  # not read for search yet
            s = float(scores[i])
            if r.dates and c.taken_source == GUESSED:
                if s >= near:
                    guessed.append((s, c.id))
            elif s >= clear:
                matches.append((s, c.id))
            elif s >= near:
                related.append((s, c.id))
        best = lambda xs: [i for _, i in sorted(xs, key=lambda x: -x[0])]  # noqa: E731
        groups = [Group("matches", None, best(matches))]
        if related:
            groups.append(Group("related", "Possibly related", best(related)[:MAX_NEAR]))
        if guessed:
            groups.append(Group("guessed", GUESSED_TITLE, best(guessed)))
        return [g for g in groups if g.ids]

    def _scores(self, phrase: np.ndarray) -> tuple[list[str], dict[str, int], np.ndarray]:
        with self._lock:
            version = self.index.vectors_changed()
            if version != self._version:
                self._fps, self._mat = self.index.vectors()
                self._row = {fp: i for i, fp in enumerate(self._fps)}
                self._version = version
            fps, row, mat = self._fps, self._row, self._mat
        q = np.asarray(phrase, np.float32)
        scores = np.empty(len(fps), np.float32)
        for start in range(0, len(fps), CHUNK):
            scores[start : start + CHUNK] = mat[start : start + CHUNK].astype(np.float32) @ q
        return fps, row, scores

    def _text_model(self):
        with self._lock:
            if self._text is None:
                self._text = self._make_text()
            return self._text


def nothing_found(r: Reading) -> str:
    """What the page says when nothing matched: what was looked for, in words."""
    who = ""
    if r.people:
        who = r.people[0] if len(r.people) == 1 else " and ".join([", ".join(r.people[:-1]), r.people[-1]])
        if len(r.people) > 1:
            who += " together"
    what = f'"{r.words}"' if r.words else ""
    text = f"{who} with {what}" if who and what else who or what
    if r.dates:
        when = r.dates.text
        joiner = "in" if when[:1].isdigit() or " to " in when else "from"
        text = f"{text} {joiner} {when}" if text else f"from {when}"
    return f"No photos of {text}." if not text.startswith("from ") else f"No photos {text}."
