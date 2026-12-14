# SPDX-License-Identifier: AGPL-3.0-or-later
"""Finding the passages that answer a question.

1. Keyword: the passages with any of the question's words (in any of their forms), best first by BM25.
2. Meaning: the passages whose vectors are nearest the question's.
3. Expanded words: the passages whose expanded words (the word-expansion model's, made while indexing) best
   match the question's own words: "Wages" is found by "make".
4. Fuse: weighted reciprocal rank fusion. Each passage scores weight / (RRF_K + its place) in each list it's
   in, summed. (The searches' own scores can't be compared; places can.)
5. Re-rank: the re-ranker reads the question with each of the best RERANK_CANDIDATES (with its file name and
   headings) and scores how well it answers it; its order is blended with the fused one (RERANK_BLEND).
6. The same passage from identical files in two places is shown once.

Without a model, its search is left out (keyword search alone when there are none).
Settings are read from config at each search, so the eval's --set takes effect.
"""

import threading
import time
from dataclasses import dataclass, field

from . import config, store
from .db import Library


@dataclass
class Result:
    chunk_id: int
    file_id: int
    path: str
    name: str
    text: str
    start: int  # where the passage starts and ends in its file's text
    end: int
    page: int | None
    page_end: int | None
    heading: str | None
    offline: bool
    score: float  # the fused place's points, or the re-ranker's score once re-ranked
    rerank: float | None = None  # the re-ranker's score (None: not re-ranked)
    spans: list[tuple[int, int]] = field(default_factory=list)  # the question's words in text, to highlight

    def where(self) -> str:
        """Its place in the file, in words: "Page 4", "Pages 4-5", or its headings."""
        if self.page:
            return f"Page {self.page}" if self.page_end in (None, self.page) else f"Pages {self.page}-{self.page_end}"
        return self.heading or ""


@dataclass
class Found:
    question: str
    results: list[Result]  # re-ranked, best first, each passage once
    timings: dict[str, float]  # seconds per step
    candidates: list[int] = field(default_factory=list)  # every fused passage, best first (for the eval)
    lists: dict[str, list[tuple[int, float]]] = field(default_factory=dict)  # each search's own, (id, score)


def fuse(ranked: list[list[int]], weights: list[float] | None = None, k: int | None = None) -> list[int]:
    """Weighted reciprocal rank fusion of ranked lists of ids, best first."""
    k = config.RRF_K if k is None else k
    weights = weights or [1.0] * len(ranked)
    scores: dict[int, float] = {}
    for ids, w in zip(ranked, weights, strict=True):
        for place, cid in enumerate(ids):
            scores[cid] = scores.get(cid, 0.0) + w / (k + place + 1)
    return sorted(scores, key=lambda c: -scores[c])


def fuse_scores(lists: list[list[tuple[int, float]]], weights: list[float] | None = None) -> list[int]:
    """Score fusion: each list's scores scaled to 0-1 (its best 1, its worst 0), weighted and summed; a passage
    a list doesn't have gets 0 from it. Unlike rank fusion, it keeps how far ahead a search's best one is."""
    weights = weights or [1.0] * len(lists)
    scores: dict[int, float] = {}
    for ranked, w in zip(lists, weights, strict=True):
        if not ranked:
            continue
        values = [s for _, s in ranked]
        low, span = min(values), max(values) - min(values)
        for cid, s in ranked:
            scores[cid] = scores.get(cid, 0.0) + w * ((s - low) / span if span > 0 else 1.0)
    return sorted(scores, key=lambda c: -scores[c])


class Searcher:
    """Searches lib with whichever models are given (None: that search is left out). refresh() reloads the
    in-memory indexes after indexing changes them. Safe to use from several threads."""

    def __init__(self, lib: Library, embedder=None, sparse=None, reranker=None, reranker2=None):
        self.lib, self.embedder, self.sparse, self.reranker = lib, embedder, sparse, reranker
        self.reranker2 = reranker2  # (a slower, surer one, for the first one's best RERANK2_TOP only)
        self.dense_index: store.DenseIndex | None = None
        self.sparse_index: store.SparseIndex | None = None
        self._lock = threading.Lock()

    def refresh(self):
        dense = (
            store.DenseIndex.load(self.lib.db, self.embedder.key, self.embedder.dim, config.DENSE_INT8)
            if self.embedder is not None
            else None
        )
        sparse = store.SparseIndex.load(self.lib.db, self.sparse.key) if self.sparse is not None else None
        with self._lock:
            self.dense_index, self.sparse_index = dense, sparse

    def search(self, question: str, keep: int | None = None, extra: list[int] | None = None) -> Found:
        """keep: how many to re-rank and return (config.RERANK_CANDIDATES if None). extra: passage ids put
        among the candidates before re-ranking (a follow-up's earlier passages)."""
        timings: dict[str, float] = {}
        db = self.lib.db
        with self._lock:
            dense_index, sparse_index = self.dense_index, self.sparse_index

        t = time.perf_counter()
        rows = store.keyword_search(db, question, config.KEYWORD_CANDIDATES, every=False)
        keyword = [(r["id"], r["score"]) for r in rows]
        timings["keyword"] = time.perf_counter() - t

        t = time.perf_counter()
        dense = []
        if self.embedder is not None and dense_index is not None and len(dense_index):
            vec = self.embedder.embed_question(question)
            dense = dense_index.search(vec, config.DENSE_CANDIDATES)
        timings["dense"] = time.perf_counter() - t

        t = time.perf_counter()
        sparse = []
        if self.sparse is not None and sparse_index is not None and len(sparse_index):
            sparse = sparse_index.search(self.sparse.query(question), config.SPARSE_CANDIDATES)
        timings["sparse"] = time.perf_counter() - t

        lists = {"keyword": keyword, "dense": dense, "sparse": sparse}
        weights = [config.WEIGHT_KEYWORD, config.WEIGHT_DENSE, config.WEIGHT_SPARSE]
        if config.FUSION == "score":
            ids = fuse_scores(list(lists.values()), weights)
        else:
            ids = fuse([[c for c, _ in ranked] for ranked in lists.values()], weights)
        if extra:
            ids = list(dict.fromkeys([*extra, *ids]))
        results = _unique(_results(db, ids))

        t = time.perf_counter()
        results = results[: keep or config.RERANK_CANDIDATES]
        if self.reranker is not None and results:
            # (with where each is from, as the models read it: "This is your total income ... 71,762" says
            # nothing of a tax return, its file name does)
            texts = [store.model_text(r.name, r.heading, r.text) for r in results]
            for r, s in zip(results, self.reranker.score(question, texts), strict=True):
                r.rerank = s
            results = _blend(results)
        timings["rerank"] = time.perf_counter() - t

        if self.reranker2 is not None and results:
            t = time.perf_counter()
            top = results[: config.RERANK2_TOP]
            texts = [store.model_text(r.name, r.heading, r.text) for r in top]
            scores = self.reranker2.score(question, texts)
            order = sorted(range(len(top)), key=lambda i: -scores[i])
            results = [top[i] for i in order] + results[len(top) :]
            timings["rerank2"] = time.perf_counter() - t

        spans = store.highlights(db, question, [r.chunk_id for r in results])
        for r in results:
            r.spans = spans.get(r.chunk_id, [])
        return Found(question, results, timings, ids, lists)


def _blend(results: list[Result]) -> list[Result]:
    """The results (in the fused order, scored by the re-ranker) in the re-ranker's order, with RERANK_BLEND
    of the fused order mixed in (reciprocal rank fusion, weighted)."""
    by_score = sorted(range(len(results)), key=lambda i: -results[i].rerank)
    points = [0.0] * len(results)
    for place, i in enumerate(by_score):
        points[i] += 1 / (config.RRF_K + place)
    for i in range(len(results)):
        points[i] += config.RERANK_BLEND / (config.RRF_K + i)
    return [results[i] for i in sorted(range(len(results)), key=lambda i: -points[i])]


def _results(db, ids: list[int]) -> list[Result]:
    """The passages with these ids, in this order (any removed meanwhile left out)."""
    if not ids:
        return []
    by_id = {}
    for at in range(0, len(ids), 500):
        part = ids[at : at + 500]
        rows = db.execute(
            "SELECT c.id, c.file_id, f.path, f.name, c.text, c.char_start, c.char_end, c.page, c.page_end, "
            f"c.heading, f.offline FROM chunks c JOIN files f ON f.id = c.file_id "
            f"WHERE c.id IN ({','.join('?' * len(part))})",
            part,
        )
        by_id.update((r["id"], r) for r in rows)
    out = []
    for place, cid in enumerate(ids):
        r = by_id.get(cid)
        if r is not None:
            out.append(
                Result(
                    cid, r["file_id"], r["path"], r["name"], r["text"], r["char_start"], r["char_end"],
                    r["page"], r["page_end"], r["heading"], bool(r["offline"]), -float(place),
                )
            )  # fmt: skip
    return out


def _unique(results: list[Result]) -> list[Result]:
    seen, out = set(), []
    for r in results:
        if r.text not in seen:
            seen.add(r.text)
            out.append(r)
    return out
