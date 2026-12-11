# SPDX-License-Identifier: AGPL-3.0-or-later
"""homedocs' API: POST /api/ask {question} -> the quoted answer, every quote a slice of its file's text.
status: answered (the answer), maybe ("this may answer it"), not_found ("your documents don't say", with the
closest passages) or empty (nothing indexed)."""

from typing import Annotated

from fastapi import FastAPI
from pydantic import BaseModel, StringConstraints

from .engine import Engine
from .quote import Piece
from .search import Result


class Ask(BaseModel):
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


def _place(r: Result) -> dict:
    return {"file": r.name, "file_id": r.file_id, "path": r.path, "page": r.page, "where": r.where(),
            "heading": r.heading, "passage": r.text, "passage_at": [r.start, r.end], "offline": r.offline}  # fmt: skip


def _piece(p: Piece) -> dict:
    r = p.result

    def cut(span):
        return r.text[span[0] - r.start : span[1] - r.start]

    return _place(r) | {
        "phrase": cut(p.phrase),
        "sentence": cut(p.sentence),
        "phrase_at": list(p.phrase),
        "sentence_at": list(p.sentence),
        "context": cut(p.context),
        "context_at": list(p.context),
        "score": p.score,
        "sure": p.sure,
    }


def create_app(engine: Engine) -> FastAPI:
    app = FastAPI(title="homedocs")

    @app.post("/api/ask")
    def ask(body: Ask) -> dict:  # (a plain def: FastAPI runs it on a worker thread, off the event loop)
        a = engine.ask(body.question)
        return {
            "status": a.status,
            "pieces": [_piece(p) for p in a.pieces],
            "closest": [_place(r) for r in a.closest],
            "timings": a.timings,
        }

    return app
