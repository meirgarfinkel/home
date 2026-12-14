# SPDX-License-Identifier: AGPL-3.0-or-later
"""A "tell me about" list: what the documents say about a subject, grouped by document (the owner, 2026-12-12:
by document, at once, rather than by topic later), each line a passage's sentence most about it."""

import re
from dataclasses import dataclass

from . import config, store
from .quote import Piece, _around, _stem, sentences
from .search import Result


@dataclass
class AboutFile:
    result: Result  # the file's best passage (its name, place, number)
    lines: list[Piece]  # its passages' lines, best first


@dataclass
class AboutList:
    subject: str
    files: list[AboutFile]

    @property
    def passages(self) -> list[Result]:
        """Every listed passage, best first."""
        return sorted((p.result for f in self.files for p in f.lines), key=lambda r: -_score(r))


def _score(r: Result) -> float:
    return r.rerank if r.rerank is not None else r.score


def _line(subject: str, r: Result) -> Piece:
    """The passage's sentence sharing the most of the subject's words (its first when none does)."""
    words = {_stem(w) for w in store.query_words(subject)}
    spans = sentences(r.text) or [(0, len(r.text))]
    best = max(
        spans,
        key=lambda se: (len(words & {_stem(w) for w in re.findall(r"\w+", r.text[se[0] : se[1]].lower())}), -se[0]),
    )
    s, e = best
    c_start, c_end = _around(r.text, s, e, config.CONTEXT_SENTENCES)
    at = (r.start + s, r.start + e)
    return Piece(r, at, at, _score(r), (r.start + c_start, r.start + c_end), True)


def build(subject: str, results: list[Result]) -> AboutList:
    """The list from the subject's re-ranked results: those above ABOUT_MIN, grouped by file in the order of
    each file's best."""
    kept = [r for r in results if _score(r) > config.ABOUT_MIN and r.text.strip()]
    files: dict[int, AboutFile] = {}
    for r in kept:
        f = files.setdefault(r.file_id, AboutFile(r, []))
        f.lines.append(_line(subject, r))
    return AboutList(subject, list(files.values()))
