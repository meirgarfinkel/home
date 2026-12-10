# SPDX-License-Identifier: AGPL-3.0-or-later
"""The engine: a library, its models and its searcher together. index() brings the library up to date with
the folders; ask() answers a question with quotes."""

import threading
import time
from pathlib import Path

from . import config, indexer, models, quote
from .db import Library
from .search import Searcher

ROLES = ("dense", "sparse", "rerank", "rerank2", "marker")


class Engine:
    """data_dir: where the library's database lives. folders, left_out: what's searched. choice: role ->
    candidate key (models.json), the rest from config.CHOSEN. models: role -> a model object, used as is (the
    tests' fakes). A role whose model isn't downloaded is left out: search does without it."""

    def __init__(
        self,
        data_dir: Path,
        folders: list[str],
        left_out: list[str] | None = None,
        choice: dict[str, str | None] | None = None,
        models: dict[str, object] | None = None,
    ):
        self.lib = Library(data_dir)
        self.folders, self.left_out = list(folders), list(left_out or [])
        self._keys = {**config.CHOSEN, **(choice or {})}
        self._given = models or {}
        self.models = {
            role: self._given[role] if role in self._given else _load(self._keys.get(role)) for role in ROLES
        }
        self.searcher = None
        self._build_searcher()
        self._lock = threading.Lock()  # one question at a time: they share the database connection and the cores
        self._index_lock = threading.Lock()  # one indexing run at a time in this process

    def chosen_specs(self) -> list:
        """The model specs this engine uses (the ones the first run downloads)."""
        return [models.CANDIDATES[k] for k in self._keys.values() if k]

    def _build_searcher(self) -> None:
        self.searcher = Searcher(
            self.lib, self.models["dense"], self.models["sparse"], self.models["rerank"], self.models["rerank2"]
        )
        self.searcher.refresh()

    def load_missing_models(self) -> None:
        """Loads the models that weren't there when the engine started (after the first run's download)."""
        with self._index_lock, self._lock:
            changed = False
            for role in ROLES:
                if self.models[role] is None and role not in self._given:
                    self.models[role] = _load(self._keys.get(role))
                    changed = changed or self.models[role] is not None
            if changed:
                self._build_searcher()

    def index(self, should_stop=lambda: False, report=lambda **info: None) -> dict:
        """Read what changed in the folders, then give new passages their vectors and expanded words."""
        with self._index_lock:
            info = indexer.index_pass(self.lib, self.folders, self.left_out, should_stop, report)
            if info.get("elsewhere"):  # another process holds the library: it gives the vectors too
                return info
            if self.models["dense"] is not None:
                info["dense"] = indexer.dense_pass(self.lib, self.models["dense"], should_stop, report)
            if self.models["sparse"] is not None:
                info["sparse"] = indexer.sparse_pass(self.lib, self.models["sparse"], should_stop, report)
            self.searcher.refresh()
            return info

    def ask(self, question: str) -> quote.QuotedAnswer:
        with self._lock:
            start = time.perf_counter()
            found = self.searcher.search(question)
            t = time.perf_counter()
            has = found.results or self.lib.db.execute("SELECT 1 FROM chunks LIMIT 1").fetchone() is not None
            answer = quote.answer(found, self.models["marker"], question, bool(has))
            answer.timings = {**found.timings, "mark": time.perf_counter() - t, "total": time.perf_counter() - start}
            return answer

    def close(self):
        self.lib.close()


def _load(key: str | None):
    if key is None:
        return None
    try:
        return models.load(models.CANDIDATES[key])
    except models.ModelMissing:
        return None
