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

from .. import config, indexer
from ..engine import Engine
from ..parsers import read

HERE = Path(__file__).resolve().parent
CACHE = Path(os.environ.get("HOMEDOCS_DEV", Path.home() / ".cache" / "homedocs-dev")) / "evals"
STEPS = ("split", "found", "marked", "quoted")
SPLIT_SETTINGS = ("PASSAGE_WORDS", "OVERLAP_WORDS", "MIN_PASSAGE_WORDS", "MIN_SECTION_WORDS", "MAX_PASSAGE_CHARS")
SPLIT_CODE = ("parsers.py", "pdf_layout.py", "passages.py", "indexer.py", "store.py")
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
    status: str  # the answer's: answered, not_found, empty (or "searched" with --search)
    lost_at: str | None = None  # the first step that lost it, or None (right)
    steps: dict = field(default_factory=dict)
    quote: str = ""  # the pieces' sentences, joined
    seconds: float = 0.0  # question to quote
    timings: dict = field(default_factory=dict)

    @property
    def right(self) -> bool:
        return self.lost_at is None

    @property
    def said_not_found(self) -> bool:
        return self.status in ("not_found", "empty")

    @property
    def wrong_answer(self) -> bool:
        """A quote given as the answer that doesn't answer it (the worst kind of wrong)."""
        return self.status == "answered" and not self.right


def score(q: Question, status: str, results, pieces, passages) -> Outcome:
    """One question's outcome from what was found (results, best first) and quoted (pieces with .text)."""
    out = Outcome(q, status, quote=" … ".join(p.text for p in pieces))
    ids = [r.chunk_id for r in results]
    if not q.answerable:
        out.steps = {"quoted": out.said_not_found}
        out.lost_at = None if out.said_not_found else "quoted"
        return out
    holding = [passages.holding(n) for n in q.needs]
    marked = set(ids[: config.MARK_PASSAGES])
    out.steps = {
        "split": all(holding),
        "found": all(h & set(ids) for h in holding),
        "marked": all(h & marked for h in holding),
    }
    if status != "searched":
        text = norm(out.quote)
        if q.type == "calc":  # the total is the written answer's (slice 3): the quote must hold its parts
            ok = all(any(norm(x) in text for x in _quotes(n)) for n in q.needs)
        else:
            ok = all(re.search(f, text) for f in q.facts)
        out.steps["quoted"] = status == "answered" and bool(text) and ok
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
                o = score(q, "searched", found.results, [], passages)
                o.timings = found.timings
                o.seconds = sum(found.timings.values())
            else:
                a = engine.ask(q.question)
                pieces = [_Piece(p) for p in a.pieces]
                o = score(q, a.status, a.found.results, pieces, passages)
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


class _Piece:
    def __init__(self, p):
        r = p.result
        self.text = r.text[p.sentence[0] - r.start : p.sentence[1] - r.start]
