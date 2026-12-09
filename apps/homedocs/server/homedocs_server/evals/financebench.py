# SPDX-License-Identifier: AGPL-3.0-or-later
"""FinanceBench's public questions as a check on real, long documents: 150 questions over company filings
(10-K, 10-Q, earnings), each with the pages that answer it. Kept in ~/.cache/homedocs-dev/financebench (never
in the repo: it declares no licence).

Most answers are worked out from the filings, so they aren't scored. What is: found (a passage on an evidence
page among the N re-ranked), marked (among the K marked), quoted (a piece on an evidence page), and the time.
Only the filings the questions are about are indexed (linked into a folder of their own), unless all=True.
"""

import json
import os
import statistics
import time
from dataclasses import dataclass
from pathlib import Path

from .. import config
from ..engine import Engine
from .run import CACHE, build, split_key

SOURCE = CACHE.parent / "financebench"


@dataclass
class FBQuestion:
    id: str
    question: str
    file: str  # the filing's file name
    pages: set[int]  # the evidence pages, counted from 1 (as homedocs counts them)
    answer: str


def load(path: Path = SOURCE / "data" / "financebench_open_source.jsonl") -> list[FBQuestion]:
    out = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if line.strip():
            r = json.loads(line)
            pages = {e["evidence_page_num"] + 1 for e in r["evidence"] if e["doc_name"] == r["doc_name"]}
            out.append(FBQuestion(r["financebench_id"], r["question"], f"{r['doc_name']}.pdf", pages, r["answer"]))
    return out


def on_evidence(q: FBQuestion, r) -> bool:
    """Is result r (with .name, .page, .page_end) from q's filing, on one of its evidence pages?"""
    if r.name != q.file or r.page is None:
        return False
    return any(p in q.pages for p in range(r.page, (r.page_end or r.page) + 1))


def place(q: FBQuestion, ranked, where: dict) -> int | None:
    """Where a search's own list (ranked [(id, score)]) first has a passage on an evidence page (1 = first)."""
    return next((i + 1 for i, (cid, _) in enumerate(ranked) if cid in where and on_evidence(q, where[cid])), None)


def _where(db, ids) -> dict:
    from types import SimpleNamespace

    out = {}
    for at in range(0, len(ids), 500):
        part = list(ids)[at : at + 500]
        rows = db.execute(
            "SELECT c.id, f.name, c.page, c.page_end FROM chunks c JOIN files f ON f.id = c.file_id "
            f"WHERE c.id IN ({','.join('?' * len(part))})",
            part,
        )
        out.update((r[0], SimpleNamespace(name=r[1], page=r[2], page_end=r[3])) for r in rows)
    return out


def folder(questions: list[FBQuestion], all_files: bool) -> Path:
    if all_files:
        return SOURCE / "pdfs"
    dest = CACHE / "financebench-docs"
    dest.mkdir(parents=True, exist_ok=True)
    for name in {q.file for q in questions}:
        link = dest / name
        if not link.exists():
            os.symlink(SOURCE / "pdfs" / name, link)
    return dest


def index_dir(all_files: bool) -> Path:
    """Where its index is kept: one per way of splitting (the filings themselves never change)."""
    return CACHE / f"financebench-index{'-all' if all_files else ''}-{split_key()}"


def run(choice=None, all_files=False, verbose=False) -> str:
    questions = load()
    docs = folder(questions, all_files)
    data = index_dir(all_files)
    engine = Engine(data, [str(docs)], choice=choice)
    try:
        speeds = build(engine, data)
        engine.ask(questions[0].question)  # (warm-up, untimed)
        found = marked = quoted = 0
        times = []
        alone: dict[str, list] = {}
        for i, q in enumerate(questions, 1):
            a = engine.ask(q.question)
            times.append(a.timings["total"])
            results = a.found.results
            f = any(on_evidence(q, r) for r in results)
            m = any(on_evidence(q, r) for r in results[: config.MARK_PASSAGES])
            p = any(on_evidence(q, piece.result) for piece in a.pieces)
            found, marked, quoted = found + f, marked + m, quoted + p
            lists = a.found.lists
            where = _where(engine.lib.db, {c for ranked in lists.values() for c, _ in ranked})
            for name, ranked in lists.items():
                if ranked:
                    alone.setdefault(name, []).append(place(q, ranked, where))
            if verbose:
                print(f"{i}/{len(questions)} {q.id} found {f} marked {m} quoted {p} {times[-1]:.2f} s", flush=True)
        passages = engine.lib.db.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
        used = ", ".join(f"{r} {m.key if m else None}" for r, m in engine.models.items())
    finally:
        engine.close()
    n = len(questions)
    rates = ", ".join(f"{k} {v['passages'] / max(v['seconds'], 1e-9):.0f}/s" for k, v in speeds.items())
    n20 = config.RERANK_CANDIDATES
    labels = {"keyword": "Keyword", "dense": "Meaning", "sparse": "Expanded words"}
    alone_lines = [
        f"{labels[k]} alone: on an evidence page in its top {n20}: {sum(p is not None and p <= n20 for p in v)}/{n}"
        f", top 10: {sum(p is not None and p <= 10 for p in v)}/{n}"
        for k, v in alone.items()
    ]
    return "\n".join(
        [
            f"FinanceBench: {n} questions, {passages} passages ({'all filings' if all_files else 'their filings'})",
            f"Models: {used}",
            f"Found on an evidence page: {found}/{n}; among those marked: {marked}/{n}; quoted from one: {quoted}/{n}",
            *alone_lines,
            f"Time to the quote: median {statistics.median(times):.2f} s, slowest {max(times):.2f} s",
            f"Indexing: {rates or 'nothing new to index'}",
            f"Run at {time.strftime('%Y-%m-%d %H:%M')}",
        ]
    )
