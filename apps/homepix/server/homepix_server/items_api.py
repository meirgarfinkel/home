# SPDX-License-Identifier: AGPL-3.0-or-later
"""Acting on the photos selected in the timeline (the multi-select design): Delete, as one change with one Undo;
Download, one photo as itself or several as one zip, streamed and stored as they are (photos don't shrink).
Everyone the gatekeeper lets in (ADR 0015); a POST only from the page itself."""

import io
from collections.abc import Iterator
from pathlib import Path
from urllib.parse import parse_qs

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, StreamingResponse

from . import fileops, info
from .changes import Changes
from .db import Index
from .picked import Picked

WAIT = 10  # seconds a request waits for its change


def _photos(n: int) -> str:
    return f"{n:,} photo{'' if n == 1 else 's'}"


def _files(index: Index, body: Picked) -> tuple[list[Path], int]:
    """The picked photos' files (each still showing what it showed when picked), and how many are unplugged."""
    paths, unplugged = [], 0
    for ref in body.refs(index):
        path = info.resolve(index, ref)
        if path is None:
            unplugged += 1
        else:
            paths.append(path)
    return paths, unplugged


class _Sink(io.RawIOBase):
    """Where the zip is written as it's sent: what's written is taken out piece by piece."""

    def __init__(self):
        self._parts: list[bytes] = []

    def writable(self) -> bool:
        return True

    def write(self, b) -> int:
        self._parts.append(bytes(b))
        return len(b)

    def take(self) -> bytes:
        out, self._parts = b"".join(self._parts), []
        return out


def _member_names(paths: list[Path]) -> list[str]:
    """Each file's name in the zip: its own, a repeat getting " (2)", " (3)" ..."""
    seen: dict[str, int] = {}
    out = []
    for p in paths:
        key = p.name.casefold()
        seen[key] = seen.get(key, 0) + 1
        n = seen[key]
        out.append(p.name if n == 1 else f"{p.stem} ({n}){p.suffix}")
    return out


def _zip(paths: list[Path]) -> Iterator[bytes]:
    import zipfile

    sink = _Sink()
    with zipfile.ZipFile(sink, "w", zipfile.ZIP_STORED) as z:
        for name, path in zip(_member_names(paths), paths, strict=True):
            with open(path, "rb") as src, z.open(name, "w", force_zip64=True) as dst:
                while chunk := src.read(1 << 20):
                    dst.write(chunk)
                    yield sink.take()
    yield sink.take()


def register(api: FastAPI, index: Index, changes: Changes) -> None:
    @api.post("/api/items/delete")
    def delete(body: Picked) -> dict:
        paths, unplugged = _files(index, body)
        if not paths:
            return {"ok": True, "done": True, "unplugged": unplugged}
        summary = f"Deleted {paths[0].name}" if len(paths) == 1 else f"Deleted {_photos(len(paths))}"
        ticket = changes.submit("trash", summary, lambda: fileops.plan_trash(fileops.with_companions(index, paths)))
        changes.wait(ticket, WAIT)
        if why := changes.failure(ticket):
            raise HTTPException(409, f"Couldn't delete: {why}")
        return {"ok": True, "done": changes.done(ticket), "unplugged": unplugged}

    @api.post("/api/items/download")
    async def download(request: Request):
        # JSON, or a form's "picked" field holding it (the page's form, so the browser saves the file itself)
        raw = await request.body()
        if request.headers.get("content-type", "").startswith("application/x-www-form-urlencoded"):
            raw = (parse_qs(raw.decode()).get("picked") or ["{}"])[0].encode()
        try:
            body = Picked.model_validate_json(raw)
        except ValueError as e:
            raise HTTPException(422, "Which photos?") from e
        paths, _ = _files(index, body)
        if not paths:
            raise HTTPException(404, "Those photos aren't here now.")
        if len(paths) == 1:
            return FileResponse(paths[0], filename=paths[0].name)
        name = f"HomePix {len(paths)} photos.zip"
        headers = {"Content-Disposition": f'attachment; filename="{name}"'}
        return StreamingResponse(_zip(paths), media_type="application/zip", headers=headers)
