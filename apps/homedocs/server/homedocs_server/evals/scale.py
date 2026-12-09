# SPDX-License-Identifier: AGPL-3.0-or-later
"""A large library, made up, to time search at size: n passages of generated English (words from the eval's
household documents, seeded, so every run builds the same one), each with a vector and expanded words for the
given models (random, of their sizes: what's timed is the searching, not what's found).

    build(data_dir, n, models)    # once; ~/.cache/homedocs-dev/scale-<n>-<models> in the eval
    time_it(data_dir, models, questions) -> str
"""

import random
import re
import resource
import statistics
import time
from pathlib import Path

import numpy as np

from .. import store
from ..db import Library
from ..engine import Engine

HERE = Path(__file__).resolve().parent
PER_FILE = 40  # passages a made-up file has
WORDS_PER_PASSAGE = 60
TERMS_PER_PASSAGE = 120  # expanded words a passage keeps (about what os-doc-v3-distill keeps for 60 words)


def _vocabulary() -> list[str]:
    words = set()
    for p in sorted((HERE / "household").glob("*.txt")):
        words.update(re.findall(r"[A-Za-z][a-z]{2,}", p.read_text(encoding="utf-8")))
    return sorted(words)


def build(data_dir: Path, n: int, models: dict, seed: int = 1) -> None:
    """Fill data_dir's library with n made-up passages, their vectors and expanded words (models: role ->
    model, as the Engine takes; dense needs .key and .dim, sparse .key and, if it has one, .tok)."""
    rng = random.Random(seed)
    nrng = np.random.default_rng(seed)
    vocab = _vocabulary()
    lib = Library(data_dir)
    db = lib.db
    dense, sparse = models.get("dense"), models.get("sparse")
    vocab_size = sparse.tok.get_vocab_size() if sparse is not None and hasattr(sparse, "tok") else 30000
    with db:
        for f in range(0, n, PER_FILE):
            fid = db.execute(
                "INSERT INTO files (path, name, size, mtime, status) VALUES (?, ?, 1, 1, 'indexed')",
                (f"/scale/file-{f // PER_FILE:06d}.pdf", f"file-{f // PER_FILE:06d}.pdf"),
            ).lastrowid
            rows, at = [], 0
            for i in range(min(PER_FILE, n - f)):
                text = " ".join(rng.choice(vocab) for _ in range(WORDS_PER_PASSAGE)) + "."
                rows.append((fid, i, i // 3 + 1, i // 3 + 1, None, at, at + len(text), text))
                at += len(text) + 1
            db.executemany(
                "INSERT INTO chunks (file_id, seq, page, page_end, heading, char_start, char_end, text) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                rows,
            )
        db.execute(
            "INSERT INTO chunks_fts(rowid, name, heading, text) SELECT id, name, heading, text FROM chunk_search"
        )
    ids = [r[0] for r in db.execute("SELECT id FROM chunks ORDER BY id")]
    for at in range(0, len(ids), 20000):
        part = ids[at : at + 20000]
        if dense is not None:
            vecs = nrng.normal(size=(len(part), dense.dim)).astype(np.float32)
            vecs /= np.linalg.norm(vecs, axis=1, keepdims=True)
            store.save_rows(
                db,
                "dense",
                "vec",
                dense.key,
                [(c, c.to_bytes(8), v.tobytes()) for c, v in zip(part, vecs, strict=True)],
            )
        if sparse is not None:
            rows = []
            for c in part:
                terms = nrng.choice(vocab_size, TERMS_PER_PASSAGE, replace=False)
                weights = nrng.random(TERMS_PER_PASSAGE) * 2
                rows.append(
                    (c, c.to_bytes(8), store.pack_terms(dict(zip(terms.tolist(), weights.tolist(), strict=True))))
                )
            store.save_rows(db, "sparse_terms", "terms", sparse.key, rows)
    lib.close()


def time_it(data_dir: Path, models: dict, questions: list[str]) -> str:
    start = time.perf_counter()
    engine = Engine(data_dir, [], models=models)
    loaded = time.perf_counter() - start
    try:
        engine.ask(questions[0])  # (warm-up, untimed)
        timings = [engine.ask(q).timings for q in questions]
        passages = engine.lib.db.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
    finally:
        engine.close()

    def line(key):
        v = [t.get(key, 0.0) for t in timings]
        return f"median {statistics.median(v):.3f} s, slowest {max(v):.3f} s"

    return "\n".join(
        [
            f"Scale: {passages:,} passages; indexes loaded in {loaded:.1f} s",
            *(f"{k}: {line(k)}" for k in ("keyword", "dense", "sparse", "rerank", "mark", "total")),
            f"Memory: {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024:.0f} MB at most",
        ]
    )
