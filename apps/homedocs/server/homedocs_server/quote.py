# SPDX-License-Identifier: AGPL-3.0-or-later
"""The quoted answer: the documents' own words, never retyped.

The marker reads the question with each of the best MARK_PASSAGES passages and marks the words that answer
it. Each kept mark becomes a piece: the marked words (the phrase) and the sentence or sentences they're in,
both as places in the file's text, so what's shown is always a slice of the file. When nothing is marked
surely enough (MARK_MIN), or the best passage's re-rank score is under NOT_FOUND_RERANK, the answer is "your
documents don't say", with the closest passages. A surest mark under SURE_MIN makes it "this may answer it"
rather than the answer. Each piece also has its context: a sentence or so either side, from its passage.
Without a marker, the best passage's sentence sharing the most words with the question is the piece (the
baseline the marker is measured against).
"""

import re
from dataclasses import dataclass, field
from typing import Literal

from . import config, store
from .search import Found, Result


@dataclass
class Piece:
    result: Result
    phrase: tuple[int, int]  # the marked words, as start and end in the file's text
    sentence: tuple[int, int]  # the sentence(s) they're in, likewise
    score: float
    context: tuple[int, int] = (0, 0)  # the sentence(s) with CONTEXT_SENTENCES either side, likewise
    sure: bool = False  # score at SURE_MIN or more


@dataclass
class QuotedAnswer:
    status: Literal["answered", "maybe", "not_found", "empty", "about"]  # maybe: "this may answer it"
    pieces: list[Piece]
    closest: list[Result]  # when not_found: the passages nearest the question
    found: Found  # what search found (the eval reads its candidates)
    timings: dict[str, float] = field(default_factory=dict)
    about: object = None  # a "tell me about" list (about.AboutList), when the question is one

    @property
    def passage_ids(self) -> list[int]:
        """The passages the answer's quotes come from (a "tell me about" list's included), for the next turn."""
        ids = [p.result.chunk_id for p in self.pieces]
        if self.about is not None:
            ids += [r.chunk_id for r in self.about.passages]
        return list(dict.fromkeys(ids))


# a sentence ends at . ! or ? and a space, a blank line, or a line break before a list item, heading or table
# row; a single line break inside a paragraph (text wrapped by hand) doesn't end one (0.13's rule)
_SENTENCE_END = re.compile(r"(?<=[.!?])[\"')\]]*\s+|\n[ \t]*\n\s*|\n(?=[ \t]*(?:[-*•#|>]|\d+[.)]\s))")


def sentences(text: str) -> list[tuple[int, int]]:
    """Where each sentence (or line) of text starts and ends, spaces left out."""
    out, at = [], 0
    for m in [*_SENTENCE_END.finditer(text), None]:
        end = m.start() if m else len(text)
        piece = text[at:end]
        if piece.strip():
            s = at + len(piece) - len(piece.lstrip())
            out.append((s, at + len(piece.rstrip())))
        if m:
            at = m.end()
    return out


def answer(found: Found, marker, question: str | None = None, has_passages: bool = True) -> QuotedAnswer:
    """The quoted answer to found's question (marker: a Marker, or None for the baseline). has_passages: the
    library has any; nothing found is "empty" only when it hasn't, else "your documents don't say"."""
    question = found.question if question is None else question
    results = found.results
    if not results:
        return QuotedAnswer("not_found" if has_passages else "empty", [], [], found)
    closest = results[: config.SHOW_CLOSEST]
    best = results[0].rerank
    if config.NOT_FOUND_RERANK is not None and best is not None and best < config.NOT_FOUND_RERANK:
        return QuotedAnswer("not_found", [], closest, found)

    top = [r for r in results[: config.MARK_PASSAGES] if r.text.strip()]
    marks = marker.mark(question, [r.text for r in top]) if marker is not None else _baseline(question, top)
    pieces = []
    for r, spans in zip(top, marks, strict=True):
        kept = sorted((s for s in spans if s[2] >= config.MARK_MIN), key=lambda s: -s[2])
        for start, end, score in kept[:1]:  # one piece per passage: its surest mark
            start, end = max(0, start), min(len(r.text), end)
            while start < end and r.text[start].isspace():
                start += 1
            while end > start and r.text[end - 1].isspace():
                end -= 1
            if start >= end:
                continue
            s_start, s_end = _around(r.text, start, end)
            sentence = (r.start + s_start, r.start + s_end)
            c_start, c_end = _around(r.text, start, end, config.CONTEXT_SENTENCES)
            if any(p.result.file_id == r.file_id and p.sentence[0] < sentence[1] and sentence[0] < p.sentence[1]
                   for p in pieces):  # fmt: skip
                continue  # the same words through an overlapping passage
            context = (r.start + c_start, r.start + c_end)
            sure = score >= config.SURE_MIN
            pieces.append(Piece(r, (r.start + start, r.start + end), sentence, score, context, sure))
    pieces = pieces[: config.MAX_PIECES]
    if not pieces:
        return QuotedAnswer("not_found", [], closest, found)
    return QuotedAnswer("answered" if any(p.sure for p in pieces) else "maybe", pieces, [], found)


def _around(text: str, start: int, end: int, more: int = 0) -> tuple[int, int]:
    """The sentences of text the span start..end touches, and MORE either side, from the first's start to the
    last's end."""
    all_ = sentences(text)
    touched = [i for i, (s, e) in enumerate(all_) if s < end and e > start]
    if not touched:
        return start, end
    first, last = max(0, touched[0] - more), min(len(all_) - 1, touched[-1] + more)
    return min(all_[first][0], start), max(all_[last][1], end)


def _baseline(question: str, passages: list[Result]) -> list[list[tuple[int, int, float]]]:
    """No marker: in the best passage only, its sentence sharing the most of the question's words (stemmed
    as keyword search does), scored by the share of them it has."""
    words = {_stem(w) for w in store.query_words(question)}
    out = [[] for _ in passages]
    if not passages or not words:
        return out
    text = passages[0].text
    scored = [
        (len(words & {_stem(w) for w in re.findall(r"\w+", text[s:e].lower())}), s, e) for s, e in sentences(text)
    ]
    shared, s, e = max(scored, default=(0, 0, 0))
    if shared:
        out[0] = [(s, e, shared / len(words))]
    return out


def _stem(w: str) -> str:
    for end in ("ing", "ly", "ed", "es", "s"):
        if w.endswith(end) and len(w) > len(end) + 2:
            return w[: -len(end)]
    return w
