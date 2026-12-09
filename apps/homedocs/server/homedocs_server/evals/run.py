# SPDX-License-Identifier: AGPL-3.0-or-later
"""How accurate and how quick homedocs is, and which step loses the questions it gets wrong.

    uv run python -m homedocs_server.evals [--held-back] [--only TYPE] [--set NAME=VALUE ...]
        [--choose ROLE=KEY ...] [--search] [--fake] [--name NAME] [--verbose]

The documents (government PDFs downloaded once and checked; household PDFs made from the text in household/)
are indexed into ~/.cache/homedocs-dev/evals/index-<key>, kept while the documents and the splitting settings
and code are the same (each model's vectors and expanded words sit side by side in it, so switching models
only adds the new model's). Each question then goes through the steps; a wrong one is blamed on the first step
that lost it:

1. split: each passage the question needs (its quote) is whole inside one passage
2. found: all of them are among the N passages re-ranked (RERANK_CANDIDATES)
3. marked: all of them are among the K passages marked (MARK_PASSAGES)
4. quoted: the quote states every fact (a sum's: every part it's worked from); for a question the documents
   don't answer, "your documents don't say"

--set changes a setting of config.py for the run; --choose a model (ROLE=KEY from models.json, or none);
--search stops after search (no marker); --fake uses the tests' fake models (the plumbing only).
"""

import hashlib
import json
import os
import re
import resource
import sys
import time
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

from .. import config, indexer, quote, store
from ..engine import Engine
from ..parsers import read
from ..search import Found, _results

HERE = Path(__file__).resolve().parent
CACHE = Path(os.environ.get("HOMEDOCS_DEV", Path.home() / ".cache" / "homedocs-dev")) / "evals"
STEPS = ("split", "found", "marked", "quoted")
SPLIT_SETTINGS = ("PASSAGE_WORDS", "OVERLAP_WORDS", "MIN_PASSAGE_WORDS", "MIN_SECTION_WORDS", "MAX_PASSAGE_CHARS")
SPLIT_CODE = ("parsers.py", "pdf_layout.py", "passages.py", "indexer.py", "store.py")
FIXED_CANDIDATES = 20  # what the re-ranker gets in the fixed test: the right passage(s) and BM25's look-alikes
ORIGINAL = 185  # questions up to this id are 0.13's: its published held-back numbers are on those


def norm(text: str) -> str:
    """Text to compare: lower case, one kind of quote mark, spaces collapsed, no commas inside numbers."""
    text = text.lower().replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    text = re.sub(r"(?<=\d),(?=\d)", "", text)
    return " ".join(text.split())


# --- the questions ---------------------------------------------------------------------------------------


@dataclass
class Question:
    id: int
    question: str
    type: str
    needs: list[dict]  # {"file", "quote"}: a quote, or a list of quotes saying the same thing in different places
    facts: list[str]  # patterns a right answer matches (all of them)
    held_back: bool

    @property
    def answerable(self) -> bool:
        return self.type != "not-found"

    @property
    def exact(self) -> bool:
        """Does it name something that must match character for character: a number, or a code or acronym
        (E7, 401(k), PA-4471-0938, AGI)? Where keyword search should help most."""
        return bool(re.search(r"\d|\b[A-Z]{2,}\b", self.question))


def load_questions(path=HERE / "questions.jsonl", held_back=False, only=None) -> list[Question]:
    out = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if line.strip():
            q = Question(**json.loads(line))
            if q.held_back == held_back and (only is None or q.type == only):
                out.append(q)
    return out


def _quotes(need: dict) -> list[str]:
    return need["quote"] if isinstance(need["quote"], list) else [need["quote"]]


# --- the documents ---------------------------------------------------------------------------------------


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def fetch_government(dest: Path, sources=HERE / "sources.json") -> list[Path]:
    """The government PDFs, downloaded once and checked."""
    dest.mkdir(parents=True, exist_ok=True)
    out = []
    for s in json.loads(Path(sources).read_text())["files"]:
        path = dest / s["file"]
        if not path.exists():
            print(f"Downloading {s['url']}", flush=True)
            req = urllib.request.Request(s["url"], headers={"User-Agent": "homedocs-evals"})
            with urllib.request.urlopen(req, timeout=120) as r:
                data = r.read()
            path.with_suffix(".part").write_bytes(data)
            path.with_suffix(".part").replace(path)
        if _sha256(path) != s["sha256"]:
            raise SystemExit(f"{path} isn't the file the questions were written for (sha256 differs): {s['title']}")
        out.append(path)
    return out


def make_documents(dest: Path, government=True) -> Path:
    """All the eval's documents in dest (household made fresh each time; it's quick)."""
    from .make_docs import make_all

    make_all(dest / "household")
    if government:
        fetch_government(dest / "gov")
    return dest


def check_quotes(questions: list[Question], docs: Path) -> list[str]:
    """Quotes that aren't in their file at all (mistakes in the questions, not in homedocs)."""
    texts, problems = {}, []
    for q in questions:
        for n in q.needs:
            if n["file"] not in texts:
                path = next(docs.rglob(n["file"]), None)
                texts[n["file"]] = norm(read(path).text) if path else None
            text = texts[n["file"]]
            if text is None:
                problems.append(f"[{q.id}] there's no file {n['file']}")
            else:
                problems += [f"[{q.id}] {n['file']} doesn't say: {x}" for x in _quotes(n) if norm(x) not in text]
    return problems


def index_key(docs: Path) -> str:
    """What the passages depend on: the documents, and the splitting settings and code."""
    h = hashlib.sha256()
    for p in sorted(docs.rglob("*")):
        if p.is_file():
            h.update(f"{p.relative_to(docs)}:{_sha256(p)}".encode())
    h.update(split_key().encode())
    return h.hexdigest()[:12]


def split_key() -> str:
    """What the passages depend on besides the documents: the splitting settings and code."""
    h = hashlib.sha256()
    for name in SPLIT_SETTINGS:
        h.update(f"{name}={getattr(config, name)}".encode())
    for name in SPLIT_CODE:
        h.update((HERE.parent / name).read_bytes())
    return h.hexdigest()[:12]


# --- settings ----------------------------------------------------------------------------------------------


def set_setting(name: str, value):
    """Change a setting of config.py in config and in every module that imported it by name."""
    if not hasattr(config, name):
        raise SystemExit(f"There's no setting called {name} in config.py.")
    old = getattr(config, name)
    if isinstance(value, str) and not isinstance(old, str):
        value = None if value.lower() == "none" else type(old)(value) if old is not None else float(value)
    for mod in list(sys.modules.values()):
        ours = getattr(mod, "__name__", "").startswith("homedocs_server") and hasattr(mod, name)
        if ours and (mod is config or getattr(mod, name) is old):
            setattr(mod, name, value)
    return value


# --- one question -------------------------------------------------------------------------------------------


class Passages:
    """The passages holding each quote (normalised text, by file name), from the database."""

    def __init__(self, db):
        self.by_file: dict[str, list[tuple[int, str]]] = {}
        for r in db.execute("SELECT c.id, c.text, f.name FROM chunks c JOIN files f ON f.id = c.file_id"):
            self.by_file.setdefault(r["name"], []).append((r["id"], norm(r["text"])))

    def holding(self, need: dict) -> set[int]:
        quotes = [norm(x) for x in _quotes(need)]
        return {cid for cid, text in self.by_file.get(need["file"], []) if any(x in text for x in quotes)}


@dataclass
class Outcome:
    q: Question
    status: str  # the answer's: answered, maybe, not_found, empty (or "searched" with --search)
    lost_at: str | None = None  # the first step that lost it, or None (right)
    steps: dict = field(default_factory=dict)
    quote: str = ""  # the pieces' sentences, joined
    seconds: float = 0.0  # question to quote
    timings: dict = field(default_factory=dict)
    sureness: list = field(default_factory=list)  # each quoted piece's marker score, best first
    piece_right: list = field(default_factory=list)  # each quoted piece on its own: does it hold the answer?
    alone: dict = field(default_factory=dict)  # each search's own list: the needed passages' place in it, or None

    @property
    def right(self) -> bool:
        return self.lost_at is None

    @property
    def said_not_found(self) -> bool:
        return self.status in ("not_found", "empty")

    @property
    def wrong_answer(self) -> bool:
        """A quote given (as the answer, or as "this may answer it") that doesn't answer it."""
        return self.status in ("answered", "maybe") and not self.right


def _place(ranked, holding) -> int | None:
    """Where the last needed passage comes in a ranked list (1 = first), or None if one isn't in it."""
    ids = [c for c, _ in ranked]
    places = [next((i + 1 for i, c in enumerate(ids) if c in h), None) for h in holding]
    return None if not places or None in places else max(places)


def _quoted_ok(q: Question, quote_text: str) -> bool:
    text = norm(quote_text)
    if not text:
        return False
    if q.type == "calc":  # the total is the written answer's (slice 3): the quote must hold its parts
        return all(any(norm(x) in text for x in _quotes(n)) for n in q.needs)
    return all(re.search(f, text) for f in q.facts)


def score(q: Question, status: str, results, pieces, passages, lists=None) -> Outcome:
    """One question's outcome from what was found (results, best first), quoted (pieces with .text), and each
    search's own list (name -> [(id, score)])."""
    out = Outcome(q, status, quote=" … ".join(p.text for p in pieces))
    out.sureness = [round(float(getattr(p, "score", 0.0)), 4) for p in pieces]
    out.piece_right = [q.answerable and _quoted_ok(q, p.text) for p in pieces]
    ids = [r.chunk_id for r in results]
    if not q.answerable and status == "searched":
        return out
    if not q.answerable:
        out.steps = {"quoted": out.said_not_found}
        out.lost_at = None if out.said_not_found else "quoted"
        return out
    holding = [passages.holding(n) for n in q.needs]
    out.alone = {name: _place(ranked, holding) for name, ranked in (lists or {}).items()}
    marked = set(ids[: config.MARK_PASSAGES])
    out.steps = {
        "split": all(holding),
        "found": all(h & set(ids) for h in holding),
        "marked": all(h & marked for h in holding),
    }
    if status != "searched":
        out.steps["quoted"] = status in ("answered", "maybe") and _quoted_ok(q, out.quote)
    out.lost_at = next((s for s in STEPS if s in out.steps and not out.steps[s]), None)
    return out


# --- a run ---------------------------------------------------------------------------------------------------


def _speeds_file(data: Path) -> Path:
    return data / "speeds.json"


def build(engine: Engine, data: Path) -> dict:
    """Bring the eval's index up to date; how fast each step went (passages a second), kept per model so a
    later run that has nothing to do still reports them."""
    speeds = json.loads(_speeds_file(data).read_text()) if _speeds_file(data).exists() else {}
    t = time.perf_counter()
    info = indexer.index_pass(engine.lib, engine.folders, engine.left_out)
    if info.get("read"):
        passages = engine.lib.db.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
        speeds["read"] = {"passages": passages, "seconds": time.perf_counter() - t}
    for role, run_pass in (("dense", indexer.dense_pass), ("sparse", indexer.sparse_pass)):
        model = engine.models[role]
        if model is None:
            continue
        t = time.perf_counter()
        done = run_pass(engine.lib, model)
        if done:
            speeds[f"{role}:{model.key}"] = {"passages": done, "seconds": time.perf_counter() - t}
    engine.searcher.refresh()
    _speeds_file(data).write_text(json.dumps(speeds, indent=1))
    return speeds


def run(questions, docs: Path, data: Path, choice=None, models=None, search_only=False, verbose=False):
    """Every question through the steps. Returns (outcomes, stats)."""
    engine = Engine(data, [str(docs)], choice=choice, models=models)
    try:
        speeds = build(engine, data)
        passages = Passages(engine.lib.db)
        used = {role: (m.key if m is not None else None) for role, m in engine.models.items()}
        if questions:  # one question first, untimed: the first run of each model is slower
            engine.ask(questions[0].question)
        outcomes = []
        for i, q in enumerate(questions, 1):
            if search_only:
                found = engine.searcher.search(q.question)
                o = score(q, "searched", found.results, [], passages, found.lists)
                o.timings = found.timings
                o.seconds = sum(found.timings.values())
            else:
                a = engine.ask(q.question)
                pieces = [_Piece(p) for p in a.pieces]
                o = score(q, a.status, a.found.results, pieces, passages, a.found.lists)
                o.timings, o.seconds = a.timings, a.timings["total"]
            outcomes.append(o)
            if verbose:
                print(f"{i}/{len(questions)} [{q.id}] {o.lost_at or 'ok'} {o.seconds:.2f} s", flush=True)
        stats = {
            "models": used,
            "speeds": speeds,
            "memory_mb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
            "passages": engine.lib.db.execute("SELECT COUNT(*) FROM chunks").fetchone()[0],
            "search_only": search_only,
        }
        return outcomes, stats
    finally:
        engine.close()


def parts(questions, docs: Path, data: Path, choice=None, models=None) -> dict:
    """The re-ranker and the marker each on inputs that don't depend on search or on each other:

    - re-ranker: the right passage(s) and the same BM25 look-alikes (FIXED_CANDIDATES in all), every time;
      is the right one first, and among the MARK_PASSAGES marked?
    - marker, right passage: given only the passage(s) holding the answer, does it quote the answer?
    - marker, look-alikes: for a question the documents don't answer, given BM25's best MARK_PASSAGES, does
      it quote something anyway (a false answer)?"""
    engine = Engine(data, [str(docs)], choice=choice, models=models)
    out = dict.fromkeys(("answerable", "not_found", "rerank_first", "rerank_marked", "marker_right", "marker_false"), 0)
    out.update(rerank_s=[], mark_s=[], models={r: (m.key if m else None) for r, m in engine.models.items()})
    try:
        build(engine, data)
        db, passages = engine.lib.db, Passages(engine.lib.db)
        reranker, marker = engine.models["rerank"], engine.models["marker"]
        for q in questions:
            if not q.answerable:
                look = [r["id"] for r in store.keyword_search(db, q.question, config.MARK_PASSAGES, every=False)]
                t = time.perf_counter()
                a = quote.answer(Found(q.question, _results(db, look), {}), marker, q.question)
                out["mark_s"].append(time.perf_counter() - t)
                out["not_found"] += 1
                out["marker_false"] += a.status in ("answered", "maybe")
                continue
            holding = [passages.holding(n) for n in q.needs]
            if not all(holding):
                continue  # (lost at split: no passage holds it)
            out["answerable"] += 1
            gold = list(dict.fromkeys(min(h) for h in holding))
            every = set().union(*holding)
            rows = store.keyword_search(db, q.question, FIXED_CANDIDATES * 3, every=False)
            look = [r["id"] for r in rows if r["id"] not in every]
            if len(look) < FIXED_CANDIDATES - len(
                gold
            ):  # (too few matches: the rest from the same file, nearest first)
                fid = db.execute("SELECT file_id, seq FROM chunks WHERE id = ?", (gold[0],)).fetchone()
                more = db.execute(
                    "SELECT id FROM chunks ORDER BY file_id != ?, ABS(seq - ?), id", (fid[0], fid[1])
                ).fetchall()
                look += [r[0] for r in more if r[0] not in every and r[0] not in look]
            look = look[: FIXED_CANDIDATES - len(gold)]
            if reranker is not None:
                cands = _results(db, gold + look)
                t = time.perf_counter()
                scores = reranker.score(q.question, [store.model_text(r.name, r.heading, r.text) for r in cands])
                out["rerank_s"].append(time.perf_counter() - t)
                order = [r.chunk_id for _, r in sorted(zip(scores, cands, strict=True), key=lambda x: -x[0])]
                place = _place([(c, 0) for c in order], holding)
                out["rerank_first"] += place is not None and place <= len(holding)
                out["rerank_marked"] += place is not None and place <= config.MARK_PASSAGES
            t = time.perf_counter()
            a = quote.answer(Found(q.question, _results(db, gold), {}), marker, q.question)
            out["mark_s"].append(time.perf_counter() - t)
            out["marker_right"] += a.status in ("answered", "maybe") and _quoted_ok(
                q, " … ".join(_Piece(p).text for p in a.pieces)
            )
    finally:
        engine.close()
    return out


class _Piece:
    def __init__(self, p):
        r = p.result
        self.score = p.score
        self.text = r.text[p.sentence[0] - r.start : p.sentence[1] - r.start]
