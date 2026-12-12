# SPDX-License-Identifier: AGPL-3.0-or-later
"""Stand-ins for the models, with the same methods: quick, no downloads, and predictable."""

import re
import zlib

import numpy as np


def _words(text):
    return re.findall(r"\w+", text.lower())


def word_id(word: str) -> int:
    return zlib.crc32(word.lower().encode())


class FakeEmbedder:
    """Each word hashed into one of 64 numbers: texts sharing words get similar vectors."""

    key = "fake-embedder"
    dim = 64

    def __init__(self):
        self.calls = 0  # texts embedded, to check copies are embedded once

    def embed(self, texts, batch=8):
        self.calls += len(texts)
        out = np.zeros((len(texts), self.dim), np.float32)
        for i, t in enumerate(texts):
            for w in _words(t):
                out[i, zlib.crc32(w.encode()) % self.dim] += 1
        out[:, 0] += 1e-3  # (no zero vectors)
        return out / np.linalg.norm(out, axis=1, keepdims=True)

    def embed_question(self, question):
        return self.embed([question])[0]


class FakeSparse:
    """Each word is its own token (its crc32), weight 1, plus the words a small table says it means: a
    passage saying "wages" is found by a question saying "income"."""

    key = "fake-sparse"
    MEANS = {"wages": ["income", "make", "earn", "pay", "salary"], "rent": ["lease", "landlord"]}

    def __init__(self):
        self.calls = 0

    def encode(self, texts, batch=8, min_weight=None):
        self.calls += len(texts)
        out = []
        for t in texts:
            terms = {}
            for w in _words(t):
                terms[word_id(w)] = 1.0
                for related in self.MEANS.get(w, []):
                    terms[word_id(related)] = 0.5
            out.append(terms)
        return out

    def query(self, question):
        return {word_id(w): 1.0 for w in _words(question)}


class FakeReranker:
    """Scores a passage by how many of the question's words it has."""

    key = "fake-reranker"

    def score(self, question, passages):
        q = set(_words(question))
        return [float(len(q & set(_words(p)))) for p in passages]


class FakeMarker:
    """Marks, in each passage, the sentence sharing the most words with the question (none if it shares
    none), scored by the share of the question's words it has."""

    key = "fake-marker"

    def mark(self, question, passages):
        q = set(_words(question))
        out = []
        for p in passages:
            best = None
            for m in re.finditer(r"[^.!?\n]+[.!?]?", p):
                shared = len(q & set(_words(m.group())))
                if shared and (best is None or shared > best[2]):
                    start = m.start() + (len(m.group()) - len(m.group().lstrip()))
                    best = (start, m.end(), shared)
            out.append([(best[0], best[1], best[2] / max(len(q), 1))] if best else [])
        return out


class FakeChat:
    """The chat model's stand-in: each stream() gives the next reply (or reply(system, user) when it's a
    function), a word at a time, DELAY seconds apart; .calls records (system, user)."""

    def __init__(self, replies, delay: float = 0.0):
        self.replies = replies
        self.delay = delay
        self.calls: list[tuple[str, str]] = []
        self._stopped = False

    def stream(self, system, user, max_tokens, should_stop):
        import time

        self._stopped = False
        self.calls.append((system, user))
        if callable(self.replies):
            reply = self.replies(system, user)
        else:
            reply = self.replies[min(len(self.calls), len(self.replies)) - 1]
        words = reply.split(" ")
        for i, w in enumerate(words):
            if self._stopped or should_stop():
                return
            yield w if i == len(words) - 1 else w + " "
            if self.delay:
                time.sleep(self.delay)

    def stop(self):
        self._stopped = True

    def close(self):
        self.stop()
