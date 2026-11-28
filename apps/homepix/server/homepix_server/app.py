# SPDX-License-Identifier: AGPL-3.0-or-later
"""homepix's server, phase 2: who is here, and setting up the phone (ADR 0011, 0017)."""

import io
from pathlib import Path
from typing import Literal

import segno
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, PlainTextResponse, Response
from starlette.types import ASGIApp

from home_core.gatekeeper import Gatekeeper, visitor
from home_core.launch import LaunchContext

TAILSCALE_DOWNLOAD = "https://tailscale.com/download"


def create_app(ctx: LaunchContext, web_dir: Path | None) -> ASGIApp:
    api = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    def owner_only(request: Request) -> None:
        if visitor(request).kind != "owner":
            raise HTTPException(403, "Only on the computer homepix runs on.")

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
                raise HTTPException(409, "homepix isn't on Tailscale yet.")
            target = s.url
        out = io.BytesIO()  # a standalone SVG file (with xmlns), so <img> can show it
        segno.make(target, error="m").save(out, kind="svg", scale=6, border=2)
        return Response(out.getvalue(), media_type="image/svg+xml")

    @api.get("/{path:path}")
    def page(path: str) -> Response:
        if web_dir is None or not (web_dir / "index.html").is_file():
            return PlainTextResponse("homepix's web page isn't built yet.", status_code=503)
        root = web_dir.resolve()
        wanted = (root / path).resolve()
        if path and wanted.is_file() and wanted.is_relative_to(root):
            return FileResponse(wanted)
        return FileResponse(root / "index.html")

    return Gatekeeper(api, secret=ctx.secret, port=lambda: ctx.port, tailnet_host=ctx.tailnet_host)
