# SPDX-License-Identifier: AGPL-3.0-or-later
"""homedocs' API.

POST /api/ask {question, history?} -> the quoted answer, every quote a slice of its file's text. status:
answered (the answer), maybe ("this may answer it"), not_found ("your documents don't say", with the closest
passages), empty (nothing indexed) or about (a "tell me about" list, in about). history: the conversation's
earlier questions with their passage_ids (each answer gives its own, for the next turn).

POST /api/more {question, history?, quoted} -> the rest, streamed as server-sent events (each "data: <json>"):
part, about, text, then done, nothing or off (engine.Engine.more). A new question, or the page going away,
stops it."""

import asyncio
import json
import threading
from typing import Annotated

from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, StringConstraints

from .about import AboutList
from .engine import Engine, Turn
from .quote import Piece
from .search import Result

Question = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class TurnBody(BaseModel):
    question: Question
    passage_ids: Annotated[list[int], Field(max_length=200)] = []


class Ask(BaseModel):
    question: Question
    history: Annotated[list[TurnBody], Field(max_length=20)] = []


class More(Ask):
    quoted: Annotated[list[int], Field(max_length=200)] = []


def _turns(body: Ask) -> list[Turn]:
    return [Turn(t.question, list(t.passage_ids)) for t in body.history]


def _place(r: Result) -> dict:
    return {"file": r.name, "file_id": r.file_id, "path": r.path, "page": r.page, "where": r.where(),
            "heading": r.heading, "passage": r.text, "passage_at": [r.start, r.end], "offline": r.offline}  # fmt: skip


def _piece(p: Piece) -> dict:
    r = p.result

    def cut(span):
        return r.text[span[0] - r.start : span[1] - r.start]

    return _place(r) | {
        "passage_id": r.chunk_id,
        "phrase": cut(p.phrase),
        "sentence": cut(p.sentence),
        "phrase_at": list(p.phrase),
        "sentence_at": list(p.sentence),
        "context": cut(p.context),
        "context_at": list(p.context),
        "score": p.score,
        "sure": p.sure,
    }


def _about(a: AboutList | None) -> dict | None:
    if a is None:
        return None
    return {
        "subject": a.subject,
        "files": [_place(f.result) | {"lines": [_piece(p) for p in f.lines]} for f in a.files],
    }


def _event(ev: dict) -> dict:
    """An engine.more() event as the page reads it."""
    kind = ev["type"]
    if kind == "part":
        return {"type": "part", "part": ev["part"], "pieces": [_piece(p) for p in ev["pieces"]]}
    if kind == "about":
        return {"type": "about", "list": _about(ev["list"])}
    if kind == "done":
        w = ev["written"]
        if w is None:
            return {"type": "done", "text": None, "sentences": []}
        sentences = [
            {"start": b.start, "end": b.end, "checked": b.checked, "backed": b.passage is not None,
             "passage_id": w.passages[b.passage].chunk_id if b.passage is not None else None}
            for b in w.sentences
        ]  # fmt: skip
        return {"type": "done", "text": w.text, "sentences": sentences, "seconds": w.seconds,
                "first_word": w.first_word}  # fmt: skip
    return ev


def create_app(engine: Engine) -> FastAPI:
    app = FastAPI(title="homedocs")

    @app.post("/api/ask")
    def ask(body: Ask) -> dict:  # (a plain def: FastAPI runs it on a worker thread, off the event loop)
        a = engine.ask(body.question, _turns(body))
        return {
            "status": a.status,
            "pieces": [_piece(p) for p in a.pieces],
            "closest": [_place(r) for r in a.closest],
            "about": _about(a.about),
            "passage_ids": a.passage_ids,
            "timings": a.timings,
        }

    @app.post("/api/more")
    async def more(body: More, request: Request) -> StreamingResponse:
        loop = asyncio.get_running_loop()
        events: asyncio.Queue = asyncio.Queue()
        stop = threading.Event()

        def work():  # (on a thread: the chat model and searches block)
            try:
                for ev in engine.more(body.question, _turns(body), body.quoted, stop.is_set):
                    loop.call_soon_threadsafe(events.put_nowait, _event(ev))
            finally:
                loop.call_soon_threadsafe(events.put_nowait, None)

        async def stream():
            threading.Thread(target=work, daemon=True, name="more").start()
            try:
                while (ev := await events.get()) is not None:
                    yield f"data: {json.dumps(ev)}\n\n"
            finally:
                stop.set()  # (the page went away, or it's done)

        return StreamingResponse(stream(), media_type="text/event-stream", headers={"Cache-Control": "no-store"})

    return app
