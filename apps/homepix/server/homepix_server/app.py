# SPDX-License-Identifier: AGPL-3.0-or-later
"""homepix's server: who is here, setting up the phone (ADR 0011, 0017), and the timeline (phase 3)."""

import io
import json
import re
import time
from collections.abc import Callable
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

import segno
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, PlainTextResponse, Response
from starlette.types import ASGIApp

from home_core.folders import PickerUnavailable, pick_folder
from home_core.gatekeeper import Gatekeeper, visitor
from home_core.launch import LaunchContext

from . import drives, info, thumbs, views
from .db import Index
from .indexer import Indexer

TAILSCALE_DOWNLOAD = "https://tailscale.com/download"
MONTH = re.compile(r"^(\d{4})-(\d{2})$")
THUMB = re.compile(r"^([0-9a-f]{40})-(\d+)\.([a-z]+)$")
FOREVER = "public, max-age=31536000, immutable"

Picker = Callable[[str], Path | None | PickerUnavailable]


def owner_only(request: Request) -> None:
    if visitor(request).kind != "owner":
        raise HTTPException(403, "Only on the computer HomePix runs on.")


def create_app(
    ctx: LaunchContext,
    web_dir: Path | None,
    *,
    index: Index,
    indexer: Indexer,
    thumbs_dir: Path,
    pick: Picker = pick_folder,
    run_indexer: bool = False,
    views_dir: Path | None = None,
    launcher: views.Launcher | None = None,
) -> ASGIApp:
    @asynccontextmanager
    async def lifespan(_app):
        if run_indexer:
            indexer.start()
        try:
            yield
        finally:
            if run_indexer:
                indexer.stop()

    api = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
    _who_and_phone(api, ctx)
    _timeline(api, index, indexer, thumbs_dir)
    _libraries(api, index, indexer, pick)
    _items(api, index)
    _media(api, index, views_dir or thumbs_dir.parent / "views", launcher or views.Launcher())
    _page(api, web_dir)
    return Gatekeeper(api, secret=ctx.secret, port=lambda: ctx.port, tailnet_host=ctx.tailnet_host)


def _who_and_phone(api: FastAPI, ctx: LaunchContext) -> None:
    @api.get("/api/health")
    def health() -> dict:
        return {"app": "homepix"}

    @api.get("/api/me")
    def me(request: Request) -> dict:
        v = visitor(request)
        if v.kind == "owner":
            return {"kind": "owner"}
        return {"kind": "tailnet", "login": v.login, "name": v.name, "device": v.device}

    @api.get("/api/phone")
    def phone(request: Request) -> dict:
        owner_only(request)
        s = ctx.helper.status
        return {
            "state": s.state,
            "signInUrl": s.url if s.state == "needs-login" else None,
            "address": s.url if s.state == "ready" else None,
            "message": s.message if s.state == "error" else None,
        }

    @api.get("/api/qr")
    def qr(request: Request, which: Literal["tailscale", "address"] = Query(alias="for")) -> Response:
        owner_only(request)
        if which == "tailscale":
            target = TAILSCALE_DOWNLOAD
        else:
            s = ctx.helper.status
            if s.state != "ready" or not s.url:
                raise HTTPException(409, "HomePix isn't on Tailscale yet.")
            target = s.url
        out = io.BytesIO()  # a standalone SVG file (with xmlns), so <img> can show it
        segno.make(target, error="m").save(out, kind="svg", scale=6, border=2)
        return Response(out.getvalue(), media_type="image/svg+xml")


def _timeline(api: FastAPI, index: Index, indexer: Indexer, thumbs_dir: Path) -> None:
    @api.get("/api/timeline")
    def timeline() -> dict:
        st = indexer.status
        return {
            "months": [{"month": f"{m // 100:04d}-{m % 100:02d}", "count": c} for m, c in index.months()],
            "status": {
                "state": st.state,
                "done": st.done,
                "total": st.total,
                "scanning": st.scanning,
                "offline": [{"label": o.label, "count": o.count} for o in st.offline],
                "unreadable": st.unreadable,
                "message": st.message,
            },
            "thumbs": {"format": thumbs.FORMAT, "sizes": list(thumbs.SIZES)},
        }

    @api.get("/api/timeline/{month}")
    def month_items(month: str) -> dict:
        m = MONTH.match(month)
        if not m:
            raise HTTPException(404, "No such month.")
        items = index.month_items(int(m[1]) * 100 + int(m[2]))
        if not items.ids:
            raise HTTPException(404, "Nothing in that month.")
        return {
            "ids": items.ids,
            "kinds": items.kinds,
            "durations": {str(k): v for k, v in items.durations.items()},
            "fingerprints": items.fingerprints,
        }

    @api.get("/thumbs/{name}")
    def thumbnail(name: str) -> Response:
        m = THUMB.match(name)
        if not m or int(m[2]) not in thumbs.SIZES or m[3] != thumbs.FORMAT:
            raise HTTPException(404, "No such thumbnail.")
        path = thumbs.path(thumbs_dir, m[1], int(m[2]))
        if not path.is_file():
            raise HTTPException(404, "No such thumbnail.")
        return FileResponse(path, media_type=f"image/{thumbs.FORMAT}", headers={"Cache-Control": FOREVER})


def _libraries(api: FastAPI, index: Index, indexer: Indexer, pick: Picker) -> None:
    @api.post("/api/libraries/pick")
    def add_library(request: Request) -> dict:
        owner_only(request)
        chosen = pick("Add a folder to HomePix")  # blocks while the window is open (FastAPI runs this in a thread)
        if isinstance(chosen, PickerUnavailable):
            return {"result": "unavailable", "message": chosen.reason}
        if chosen is None:
            return {"result": "cancelled"}
        added = indexer.add_folder(chosen)
        return {"result": added.result, "label": added.label}

    @api.get("/api/libraries")
    def libraries() -> list[dict]:
        return [
            {
                "label": lib.label,
                "online": drives.locate(lib.drive_id, lib.rel_root) is not None,
                "count": index.count(lib.id),
            }
            for lib in index.libraries()
        ]


def _items(api: FastAPI, index: Index) -> None:
    @api.get("/api/item/{item_id}")
    def item(item_id: int, response: Response) -> dict:
        start = time.perf_counter()
        ref = index.item(item_id)
        if ref is None:
            raise HTTPException(404, "No such photo.")
        out = info.item_info(index, ref)
        response.headers["Server-Timing"] = f"info;dur={(time.perf_counter() - start) * 1000:.0f}"
        return out


UNPLUGGED = "This photo's drive is unplugged."


class _Finder:
    """An item and its file now, or the right 404."""

    def __init__(self, index: Index):
        self.index = index

    def __call__(self, item_id: int, fingerprint: str | None = None):
        ref = self.index.item(item_id)
        if ref is None:
            raise HTTPException(404, "No such photo.")
        if fingerprint is not None and fingerprint != ref.fingerprint:
            raise HTTPException(404, "That version of the photo is gone.")
        return ref, info.resolve(self.index, ref)

    def file(self, item_id: int) -> Path:
        _, path = self(item_id)
        if path is None:
            raise HTTPException(404, UNPLUGGED)
        return path


def _media(api: FastAPI, index: Index, views_dir: Path, launcher: views.Launcher) -> None:
    find = _Finder(index)

    @api.get("/media/{item_id}/screen/{fingerprint}")
    def screen(item_id: int, fingerprint: str) -> Response:
        start = time.perf_counter()
        ref, path = find(item_id, fingerprint)
        kept = views.screen_path(views_dir, ref.fingerprint)
        if not kept.is_file():
            if path is None:
                raise HTTPException(404, UNPLUGGED)
            views.screen(path, ref.fingerprint, views_dir, ref.kind == "video")
        made = f"make;dur={(time.perf_counter() - start) * 1000:.0f}"  # 0 when it was kept from before
        return FileResponse(kept, media_type="image/webp", headers={"Cache-Control": FOREVER, "Server-Timing": made})

    # TEMPORARY (the viewer's speed on the owner's phone, 2026-11-29): the page reports how long opening a photo
    # took, step by step; one line of numbers per photo in the data folder. No names, no photo content.
    timing_log = views_dir.parent / "viewer-timing.log"

    @api.post("/api/timing")
    async def timing(request: Request) -> dict:
        body = await request.body()
        if len(body) > 4000:
            raise HTTPException(413, "Too long.")
        try:
            data = json.loads(body)
        except ValueError:
            raise HTTPException(400, "Not JSON.") from None
        line = {k: v for k, v in data.items() if isinstance(v, int | float) or (isinstance(v, str) and len(v) < 40)}
        line["at"] = time.strftime("%H:%M:%S")
        with timing_log.open("a") as f:
            f.write(json.dumps(line) + "\n")
        return {"ok": True}

    @api.get("/media/{item_id}/full/{fingerprint}")
    def full(item_id: int, fingerprint: str) -> Response:
        ref, path = find(item_id, fingerprint)
        if ref.kind == "video":
            raise HTTPException(404, "A video has no full photo.")
        if path is None:
            raise HTTPException(404, UNPLUGGED)
        made, media = views.full(path, ref.fingerprint, views_dir)
        return FileResponse(made, media_type=media, headers={"Cache-Control": FOREVER})

    _files(api, find, launcher)


def _files(api: FastAPI, find: _Finder, launcher: views.Launcher) -> None:
    @api.get("/media/{item_id}/video")
    def video(item_id: int) -> Response:
        path = find.file(item_id)
        return FileResponse(path, media_type=views.video_type(path))

    @api.get("/media/{item_id}/download")
    def download(item_id: int) -> Response:
        path = find.file(item_id)
        return FileResponse(path, filename=path.name)

    @api.post("/api/item/{item_id}/open")
    def open_item(request: Request, item_id: int) -> dict:
        owner_only(request)
        launcher.open(find.file(item_id))
        return {"ok": True}

    @api.post("/api/item/{item_id}/show")
    def show_item(request: Request, item_id: int) -> dict:
        owner_only(request)
        launcher.show(find.file(item_id))
        return {"ok": True}


def _page(api: FastAPI, web_dir: Path | None) -> None:
    @api.get("/{path:path}")
    def page(path: str) -> Response:
        if path.startswith(("api/", "thumbs/", "media/")):
            raise HTTPException(404, "No such address.")
        if web_dir is None or not (web_dir / "index.html").is_file():
            return PlainTextResponse("HomePix's web page isn't built yet.", status_code=503)
        root = web_dir.resolve()
        wanted = (root / path).resolve()
        if path and wanted.is_file() and wanted.is_relative_to(root):
            return FileResponse(wanted)
        return FileResponse(root / "index.html")
