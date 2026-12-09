# SPDX-License-Identifier: AGPL-3.0-or-later
"""The passages in the database: saving a file's passages, removing them, and reading them back.

The keyword index (chunks_fts) keeps no copy of the text: it reads it from the chunks. So its rows are
added and removed here, alongside the passages, never left to triggers: removing a row needs exactly the
text it was added with, which must still be there when it's removed.
"""

import re
import sqlite3

import numpy as np

from . import config
from .passages import Passage


def _unindex(db: sqlite3.Connection, file_id: int):
    """Take a file's passages out of the keyword index (before the passages themselves go)."""
    db.execute(
        "INSERT INTO chunks_fts(chunks_fts, rowid, name, heading, text) "
        "SELECT 'delete', id, name, heading, text FROM chunk_search WHERE file_id = ?",
        (file_id,),
    )


def drop_passages(db: sqlite3.Connection, file_id: int):
    _unindex(db, file_id)
    for table in ("dense", "sparse_terms"):
        db.execute(f"DELETE FROM {table} WHERE chunk_id IN (SELECT id FROM chunks WHERE file_id = ?)", (file_id,))
    db.execute("DELETE FROM chunks WHERE file_id = ?", (file_id,))


def save_passages(db: sqlite3.Connection, file_id: int, passages: list[Passage]):
    """Replace a file's passages (call inside the transaction that marks the file indexed)."""
    drop_passages(db, file_id)
    db.executemany(
        "INSERT INTO chunks (file_id, seq, page, page_end, heading, char_start, char_end, text) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        [(file_id, i, p.page, p.page_end, p.heading, p.start, p.end, p.text) for i, p in enumerate(passages)],
    )
    db.execute(
        "INSERT INTO chunks_fts(rowid, name, heading, text) "
        "SELECT id, name, heading, text FROM chunk_search WHERE file_id = ?",
        (file_id,),
    )


def drop_file(db: sqlite3.Connection, file_id: int):
    drop_passages(db, file_id)
    db.execute("DELETE FROM files WHERE id = ?", (file_id,))


def rename_file(db: sqlite3.Connection, file_id: int, path: str, name: str):
    """A file's new path. Its name is in the keyword index, so its passages are indexed again under it."""
    _unindex(db, file_id)
    db.execute("UPDATE files SET path = ?, name = ? WHERE id = ?", (path, name, file_id))
    db.execute(
        "INSERT INTO chunks_fts(rowid, name, heading, text) "
        "SELECT id, name, heading, text FROM chunk_search WHERE file_id = ?",
        (file_id,),
    )


def passages_of(db: sqlite3.Connection, file_id: int) -> list[sqlite3.Row]:
    return db.execute(
        "SELECT id, seq, page, page_end, heading, char_start, char_end, text FROM chunks "
        "WHERE file_id = ? ORDER BY seq",
        (file_id,),
    ).fetchall()


def _match(words: list[str], every: bool) -> str:
    """An FTS5 query for words: each quoted (so nothing in them reads as query syntax), joined by AND or OR."""
    quoted = [f'"{w}"' for w in (w.replace('"', "") for w in words) if w]
    return (" AND " if every else " OR ").join(quoted)


# Words too common to search for or highlight ("what is the deductible" looks for "deductible"). Search by
# meaning still reads the whole question.
_COMMON_WORDS = """a about above after again all am an and any are as at be because been before being below
between both but by can could did do does doing down during each few for from further had has have having he
her here hers him his how i if in into is it its itself just me more most my no nor not now of off on once only
or other our ours out over own same she should so some such than that the their theirs them then there these
they this those through to too under until up very was we were what when where which while who whom why will
with would you your yours"""
COMMON = frozenset(_COMMON_WORDS.split())


def query_words(text: str) -> list[str]:
    """The words of text to search for: all but the common ones (all of them, if that's all there is)."""
    words = re.findall(r"\w+", text.lower())
    return [w for w in words if w not in COMMON] or words


def keyword_search(db: sqlite3.Connection, text: str, limit: int = 20, every: bool = True) -> list[sqlite3.Row]:
    """Passages matching text's words (every one, or any: a question's), best first by BM25 (its score, higher
    is better), a word in the file name, heading and text weighted by KEYWORD_WEIGHTS."""
    match = _match(query_words(text), every)
    if not match:
        return []
    return db.execute(
        "SELECT c.id, c.file_id, c.page, c.heading, c.text, -bm25(chunks_fts, ?, ?, ?) AS score FROM chunks_fts "
        "JOIN chunks c ON c.id = chunks_fts.rowid WHERE chunks_fts MATCH ? ORDER BY score DESC LIMIT ?",
        (*config.KEYWORD_WEIGHTS, match, limit),
    ).fetchall()


def highlights(db: sqlite3.Connection, text: str, chunk_ids: list[int]) -> dict[int, list[tuple[int, int]]]:
    """Where text's words (in any of their forms: the keyword index's own matching) are in each passage:
    chunk id -> [(start, end)] in its text."""
    match = _match(query_words(text), every=False)
    if not match or not chunk_ids:
        return {}
    out = {}
    rows = db.execute(
        f"SELECT rowid, highlight(chunks_fts, 2, char(1), char(2)) FROM chunks_fts WHERE chunks_fts MATCH ? "
        f"AND rowid IN ({','.join('?' * len(chunk_ids))})",
        (match, *chunk_ids),
    )
    for rowid, marked in rows:
        spans, pos, start = [], 0, None
        for ch in marked:
            if ch == "\x01":
                start = pos
            elif ch == "\x02":
                spans.append((start, pos))
            else:
                pos += 1
        if spans:
            out[rowid] = spans
    return out


# --- what the models read -------------------------------------------------------------------------


def digest(text: str) -> bytes:
    """A fingerprint of the text a passage's vector is made from: the same text, the same vector."""
    import hashlib

    return hashlib.blake2b(text.encode("utf-8"), digest_size=16).digest()


def model_text(name: str, heading: str | None, text: str) -> str:
    """What a model reads for a passage: where it's from, then the passage, so a passage knows what it's
    about even when its own words don't say ("the deductible is $500")."""
    where = f"{name} > {heading}" if heading else name
    return f"{where}\n{text}"


def without(db: sqlite3.Connection, table: str, model: str, limit: int) -> list[sqlite3.Row]:
    """Passages without a row in table (dense or sparse_terms) for model, newest files first."""
    return db.execute(
        f"SELECT c.id, c.heading, c.text, f.name FROM chunks c JOIN files f ON f.id = c.file_id "
        f"WHERE NOT EXISTS (SELECT 1 FROM {table} t WHERE t.chunk_id = c.id AND t.model = ?) "
        f"ORDER BY f.mtime DESC, c.file_id, c.seq LIMIT ?",
        (model, limit),
    ).fetchall()


def known(db: sqlite3.Connection, table: str, column: str, model: str, digests) -> dict[bytes, bytes]:
    """What model already made for these texts (by digest): digest -> its blob."""
    digests = list(set(digests))
    out = {}
    for at in range(0, len(digests), 500):
        part = digests[at : at + 500]
        marks = ",".join("?" * len(part))
        rows = db.execute(
            f"SELECT digest, {column} FROM {table} WHERE model = ? AND digest IN ({marks})", (model, *part)
        )
        out.update((bytes(d), bytes(b)) for d, b in rows)
    return out


def save_rows(db: sqlite3.Connection, table: str, column: str, model: str, rows: list[tuple[int, bytes, bytes]]):
    """Save (chunk id, digest, blob) rows for model; passages removed meanwhile are skipped."""
    with db:
        db.executemany(
            f"INSERT OR REPLACE INTO {table} (chunk_id, model, digest, {column}) SELECT ?, ?, ?, ? "
            f"WHERE EXISTS (SELECT 1 FROM chunks WHERE id = ?)",
            [(cid, model, d, blob, cid) for cid, d, blob in rows],
        )


def pack_terms(terms: dict[int, float]) -> bytes:
    """A passage's expanded words as a blob: n uint32 token ids, then n float16 weights."""
    ids = np.fromiter(terms.keys(), np.uint32, len(terms))
    weights = np.fromiter(terms.values(), np.float16, len(terms))
    return ids.tobytes() + weights.tobytes()


def unpack_terms(blob: bytes) -> tuple[np.ndarray, np.ndarray]:
    n = len(blob) // 6
    return np.frombuffer(blob, np.uint32, n), np.frombuffer(blob, np.float16, n, offset=4 * n)


class DenseIndex:
    """Every passage's vector in one matrix in memory; search is one matrix product. int8: each row kept as
    8-bit numbers with its own scale (a quarter of the memory), scored in float32 a block at a time."""

    BLOCK = 65536

    def __init__(self, dim: int, int8: bool = False):
        self.dim, self.int8 = dim, int8
        self.ids = np.zeros(0, np.int64)
        self.rows = np.zeros((0, dim), np.int8 if int8 else np.float32)
        self.scales = np.zeros(0, np.float32)

    @classmethod
    def load(cls, db: sqlite3.Connection, model: str, dim: int, int8: bool = False) -> "DenseIndex":
        """(Filled in place, a row at a time: a list of rows and then a copy of them all would need two or three
        times the index's memory at a large library.)"""
        index = cls(dim, int8)
        n = db.execute("SELECT COUNT(*) FROM dense WHERE model = ?", (model,)).fetchone()[0]
        ids = np.zeros(n, np.int64)
        rows = np.zeros((n, dim), np.int8 if int8 else np.float32)
        scales = np.zeros(n if int8 else 0, np.float32)
        i = 0
        for cid, vec in db.execute("SELECT chunk_id, vec FROM dense WHERE model = ? ORDER BY chunk_id", (model,)):
            if i == n:  # (added to while being read)
                break
            v = np.frombuffer(vec, np.float32)
            ids[i] = cid
            if int8:
                scales[i] = max(float(np.abs(v).max()), 1e-12) / 127
                rows[i] = np.round(v / scales[i])
            else:
                rows[i] = v
            i += 1
        index.ids, index.rows, index.scales = ids[:i], rows[:i], scales[:i]
        return index

    def append(self, ids, vecs: np.ndarray):
        vecs = np.asarray(vecs, np.float32).reshape(-1, self.dim)
        self.ids = np.concatenate([self.ids, np.asarray(ids, np.int64)])
        if self.int8:
            scale = np.maximum(np.abs(vecs).max(1), 1e-12) / 127
            self.rows = np.concatenate([self.rows, np.round(vecs / scale[:, None]).astype(np.int8)])
            self.scales = np.concatenate([self.scales, scale.astype(np.float32)])
        else:
            self.rows = np.concatenate([self.rows, vecs])

    def __len__(self):
        return len(self.ids)

    def search(self, vec: np.ndarray, k: int) -> list[tuple[int, float]]:
        if not len(self.ids):
            return []
        q = np.asarray(vec, np.float32)
        if self.int8:
            scores = np.concatenate(
                [self.rows[at : at + self.BLOCK].astype(np.float32) @ q for at in range(0, len(self.ids), self.BLOCK)]
            )
            scores *= self.scales
        else:
            scores = self.rows @ q
        k = min(k, len(scores))
        best = np.argpartition(-scores, k - 1)[:k]
        best = best[np.argsort(-scores[best])]
        return [(int(self.ids[i]), float(scores[i])) for i in best]


class SparseIndex:
    """Every passage's expanded words as an inverted index in memory: for each token, the passages that have
    it (positions) and its weight in each. A question's score for a passage is the sum, over the question's
    tokens, of question weight × passage weight."""

    def __init__(self, ids: np.ndarray, terms: np.ndarray, offsets: np.ndarray, posts: np.ndarray, weights):
        self.ids, self.terms, self.offsets, self.posts, self.weights = ids, terms, offsets, posts, weights

    @classmethod
    def load(cls, db: sqlite3.Connection, model: str) -> "SparseIndex":
        ids, all_terms, all_pos, all_w = [], [], [], []
        rows = db.execute("SELECT chunk_id, terms FROM sparse_terms WHERE model = ? ORDER BY chunk_id", (model,))
        for pos, (cid, blob) in enumerate(rows):
            t, w = unpack_terms(blob)
            ids.append(cid)
            all_terms.append(t)
            all_w.append(w)
            all_pos.append(np.full(len(t), pos, np.int32))
        if not ids:
            z = np.zeros(0, np.int32)
            return cls(np.zeros(0, np.int64), np.zeros(0, np.uint32), np.zeros(1, np.int64), z, np.zeros(0, np.float16))
        terms, pos, w = np.concatenate(all_terms), np.concatenate(all_pos), np.concatenate(all_w)
        order = np.argsort(terms, kind="stable")
        terms, pos, w = terms[order], pos[order], w[order]
        unique, starts = np.unique(terms, return_index=True)
        offsets = np.append(starts, len(terms)).astype(np.int64)
        return cls(np.asarray(ids, np.int64), unique, offsets, pos, w)

    def __len__(self):
        return len(self.ids)

    def search(self, query: dict[int, float], k: int) -> list[tuple[int, float]]:
        if not len(self.ids) or not query:
            return []
        scores = np.zeros(len(self.ids), np.float32)
        for term, qw in query.items():
            at = np.searchsorted(self.terms, term)
            if at < len(self.terms) and self.terms[at] == term:
                a, b = self.offsets[at], self.offsets[at + 1]
                np.add.at(scores, self.posts[a:b], self.weights[a:b].astype(np.float32) * qw)
        hits = np.nonzero(scores)[0]
        if not len(hits):
            return []
        k = min(k, len(hits))
        best = hits[np.argpartition(-scores[hits], k - 1)[:k]]
        best = best[np.argsort(-scores[best])]
        return [(int(self.ids[i]), float(scores[i])) for i in best]
