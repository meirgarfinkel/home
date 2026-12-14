# SPDX-License-Identifier: AGPL-3.0-or-later
"""The engine: a library, its models and its searcher together. index() brings the library up to date with
the folders; ask() answers a question with quotes (under 2 s, never waiting on the chat model); more() gives
the rest after them: each part's quotes, a "tell me about" list, and the written answer as it's written."""

import queue
import threading
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path

from . import about, config, indexer, models, quote, store, understand, written
from .chat import ChatOff, LlamaServer
from .db import Library
from .search import Searcher, _results

NOT_SET_UP = "The written answer isn't set up yet."


@dataclass
class Turn:
    """An earlier question in the conversation, and the passages its quotes came from."""

    question: str
    passage_ids: list[int] = field(default_factory=list)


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
        self._chat = self._given.get("chat")
        self._chat_lock = threading.Lock()
        self._writing = 0  # bumped by stop_writing(): a more() started before it stops
        self._index_lock = threading.Lock()  # one indexing run at a time in this process
        self._last: tuple[tuple, list[int]] | None = None  # the last question's search: (its key, best ids)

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

    def ask(self, question: str, history: list[Turn] | None = None) -> quote.QuotedAnswer:
        """The quoted answer. history: the conversation's earlier turns (the last config.HISTORY are used). A
        "tell me about" question in a common phrasing gets its list at once (status "about")."""
        self.stop_writing()
        turns = (history or [])[-config.HISTORY :]
        with self._lock:
            start = time.perf_counter()
            found = self._search(question, turns)
            self._last = (_key(question, turns), [r.chunk_id for r in found.results])
            t = time.perf_counter()
            has = found.results or self.lib.db.execute("SELECT 1 FROM chunks LIMIT 1").fetchone() is not None
            answer = quote.answer(found, self.models["marker"], question, bool(has))
            subject = understand.about_by_rule(question)
            if subject and has:
                answer.about = self._about(subject)
                if answer.about.files:
                    answer.status, answer.pieces, answer.closest = "about", [], []
            answer.timings = {**found.timings, "mark": time.perf_counter() - t, "total": time.perf_counter() - start}
            return answer

    def _search(self, question: str, turns: list[Turn]):
        """(Under self._lock.) The question's search, a follow-up's with the conversation before it."""
        if turns and config.FOLLOWUP == "join":
            return self.searcher.search(" ".join([*(t.question for t in turns), question]))
        if turns:
            return self.searcher.search(question, extra=[i for t in turns for i in t.passage_ids])
        return self.searcher.search(question)

    def _with_top(self, question: str, history: list[Turn], passages: list, wide: bool) -> list:
        """passages, then, for a question about several things (wide), the search's best not among them (read
        if there's room)."""
        if not wide:
            return passages
        seen, top = {r.chunk_id for r in passages}, self._top(question, history)
        with self._lock:
            return passages + _results(self.lib.db, [i for i in top if i not in seen])

    def _top(self, question: str, history: list[Turn]) -> list[int]:
        """The search's best config.WRITE_TOP passage ids for the question (ask()'s, or searched again)."""
        if not config.WRITE_TOP:
            return []
        turns = history[-config.HISTORY :]
        with self._lock:
            last = self._last
            if last is None or last[0] != _key(question, turns):
                last = (None, [r.chunk_id for r in self._search(question, turns).results])
        return last[1][: config.WRITE_TOP]

    def _about(self, subject: str) -> about.AboutList:
        """(Under self._lock.) What the documents say about subject, by file."""
        words = " ".join(store.query_words(subject)) or subject
        return about.build(subject, self.searcher.search(words, keep=config.ABOUT_PASSAGES).results)

    def chat(self):
        """The chat model (started on first use), or None if it isn't downloaded."""
        with self._chat_lock:
            if self._chat is None and "chat" not in self._given:
                key = self._keys.get("chat")
                spec = models.CANDIDATES.get(key) if key else None
                if spec is not None and spec.ready():
                    self._chat = LlamaServer(spec.folder / spec.onnx)
            return self._chat

    def stop_writing(self) -> None:
        """Stops the rest of an answer being worked out (a new question comes first)."""
        self._writing += 1
        if self._chat is not None:
            self._chat.stop()

    def more(
        self, question: str, history: list[Turn], quoted: list[int], should_stop: Callable[[], bool]
    ) -> Iterator[dict]:
        """The rest of the answer after ask()'s quotes (quoted: their passage ids), as events:
        {"type": "part", "part", "pieces"} for each part of the question not quoted yet;
        {"type": "about", "list"} when the model finds a "tell me about" the rule didn't;
        {"type": "text", "text"} as the written answer comes, then one of
        {"type": "done", "written"} (None: nothing quoted to write from), {"type": "nothing", "subject"} (a
        "tell me about" with nothing found), {"type": "off", "why"} (the chat model can't write).
        It ends early, with no last event, when stopped or when another question comes."""
        self.stop_writing()
        mine = self._writing

        def stopped() -> bool:
            return self._writing != mine or should_stop()

        chat = self.chat()
        if chat is None:
            yield {"type": "off", "why": NOT_SET_UP}
            return
        earlier = [t.question for t in history[-config.HISTORY :]]
        try:
            gather = understand.gathers(question)
            nothing_to_add = not (
                understand.about_by_rule(question) or earlier or understand.may_have_parts(question) or gather
            )
            if not quoted and nothing_to_add:  # (nothing quoted, and no part, subject or gathering to search for)
                yield {"type": "done", "written": None}
                return
            u = understand.understand(chat, question, earlier, stopped)
            if stopped():
                return
            listed = None
            if u.about:
                with self._lock:
                    listed = self._about(u.about)
                if not listed.files and not quoted:
                    yield {"type": "nothing", "subject": u.about}
                    return
            if listed is not None and listed.files:
                if not understand.about_by_rule(question):
                    yield {"type": "about", "list": listed}
                passages, summary, parts = listed.passages, True, []
            else:  # (a "tell me about" with nothing listed, but quotes: answered from them)
                with self._lock:
                    passages = _results(self.lib.db, list(dict.fromkeys(quoted)))
                parts = u.parts if len(u.parts) > 1 else []
                for part in parts:
                    if stopped():
                        return
                    with self._lock:
                        found = self.searcher.search(part)
                        a = quote.answer(found, self.models["marker"], part, True)
                    if not a.pieces or a.pieces[0].result.chunk_id in quoted:
                        continue
                    yield {"type": "part", "part": part, "pieces": a.pieces}
                    seen = {r.chunk_id for r in passages}
                    passages += [p.result for p in a.pieces if p.result.chunk_id not in seen]
                passages = self._with_top(question, history, passages, wide=gather or bool(parts))
                summary = False
            if not passages:
                yield {"type": "done", "written": None}
                return
            yield from self._write(chat, question, passages, earlier, parts, summary, gather, stopped)
        except ChatOff as e:
            if not stopped():
                yield {"type": "off", "why": str(e)}

    def _write(self, chat, question, passages, earlier, parts, summary, gather, stopped) -> Iterator[dict]:
        """The written answer's events, written on a thread of its own so each piece is sent as it comes."""
        out: queue.Queue = queue.Queue()

        def run():
            try:
                w = written.write(
                    chat, question, passages, history=earlier, parts=parts, summary=summary, gather=gather,
                    embedder=self.models["dense"], should_stop=stopped,
                    on_text=lambda text: out.put({"type": "text", "text": text}),
                )  # fmt: skip
                out.put(None if w is None or stopped() else {"type": "done", "written": w})
            except ChatOff as e:
                out.put({"type": "off", "why": str(e)})
            except Exception as e:  # (the quotes stand; the page says the written answer stopped)
                out.put({"type": "off", "why": "The written answer stopped. Ask again to try once more."})
                raise e
            finally:
                out.put(StopIteration)

        threading.Thread(target=run, daemon=True, name="written-answer").start()
        while (ev := out.get()) is not StopIteration:
            if ev is not None and not stopped():
                yield ev

    def close(self):
        self.stop_writing()
        if self._chat is not None:
            self._chat.close()
        self.lib.close()


def _key(question: str, turns: list[Turn]) -> tuple:
    return (question, tuple((t.question, tuple(t.passage_ids)) for t in turns))


def _load(key: str | None):
    if key is None:
        return None
    try:
        return models.load(models.CANDIDATES[key])
    except models.ModelMissing:
        return None
