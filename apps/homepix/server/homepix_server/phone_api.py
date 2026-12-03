# SPDX-License-Identifier: AGPL-3.0-or-later
"""The paired phone's routes (spec 17, 18): which files are wanted, and sending one in chunks. Only a paired
phone: a tailnet visitor with its token, from the device it was paired from (the gatekeeper lets these routes
through without the page's Origin, since the phone app has no page; ADR 0021). Nothing else can send, and a
phone sends only into its own folder (receive.py)."""

import re

from anyio import from_thread
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool
from starlette.requests import ClientDisconnect

from home_core.gatekeeper import visitor

from . import phones
from .db import Index, Phone
from .importer import Importer
from .receive import Receiver, Refused

PATHS = "/api/phone/"  # (the gatekeeper's token_paths)
MAX_ASKED = 10_000
NOT_PAIRED = "Only a paired phone can send photos."
_RANGE = re.compile(r"^bytes (\d+)-(\d+)/(\d+)$")


class Asked(BaseModel):
    sha256: str
    fingerprint: str | None = None
    size: int
    path: str
    time: float


class Have(BaseModel):
    files: list[Asked] = Field(max_length=MAX_ASKED)


def paired(index: Index, request: Request) -> Phone:
    """The phone sending this request, or 403 (the same words whatever is wrong)."""
    v = visitor(request)
    auth = request.headers.get("authorization", "")
    phone = phones.by_token(index, auth[7:]) if v.kind == "tailnet" and auth.startswith("Bearer ") else None
    if phone is None or (phone.login, phone.device) != (v.login, v.device):
        raise HTTPException(403, NOT_PAIRED)
    return phone


def register(api: FastAPI, index: Index, receiver: Receiver, importer: Importer) -> None:
    @api.post("/api/phone/have")
    def have(request: Request, body: Have) -> dict:
        phone = paired(index, request)
        return {"want": receiver.wanted(phone, [f.model_dump() for f in body.files])}

    @api.put("/api/phone/file/{sha256}")
    async def send(request: Request, sha256: str, path: str, time: float):
        phone = paired(index, request)
        m = _RANGE.match(request.headers.get("content-range", ""))
        if not m or int(m[2]) < int(m[1]) or int(m[2]) >= int(m[3]):
            raise HTTPException(400, "Say which bytes these are (Content-Range).")
        start, total = int(m[1]), int(m[3])
        body = request.stream().__aiter__()

        def chunks():  # (the body, read in the event loop, handed to the thread writing it)
            while True:
                try:
                    yield from_thread.run(body.__anext__)
                except StopAsyncIteration:
                    return

        try:
            received, done = await run_in_threadpool(receiver.write, phone, sha256, path, time, start, total, chunks())
        except Refused as e:
            return JSONResponse({"detail": e.message, "received": e.received}, status_code=e.status)
        except ClientDisconnect:  # (cut off: what arrived is kept, to resume from)
            return JSONResponse({"detail": "Cut off."}, status_code=400)
        if done:
            importer.check_now()
        return {"received": received, "done": done}
