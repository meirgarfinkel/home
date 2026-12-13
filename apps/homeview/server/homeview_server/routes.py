# SPDX-License-Identifier: AGPL-3.0-or-later
"""homeview's routes: its status, the cameras (as the page may see them), the live stream, pan and tilt, and the
computer's own settings (Change camera, Start with this computer, Use on your phone). Watching and moving the camera
is for anyone the gatekeeper lets in (this computer, and the person's devices over Tailscale); changing the cameras
is the computer's own."""

import logging
from typing import Literal

from fastapi import FastAPI, HTTPException, Query, Request, WebSocket
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool
from starlette.responses import Response

from home_core import autostart
from home_core.gatekeeper import require_owner, visitor_view
from home_core.helper import phone_view
from home_core.launch import LaunchContext, start_command
from home_core.qr import qr_svg

from . import live
from .cameras import Holds
from .go2rtc import Go2rtc
from .kasa.linkie import CameraAuthError, CameraUnreachable, LinkieError
from .onvif.soap import OnvifAuthError, OnvifFault, OnvifUnreachable
from .settings import Settings

log = logging.getLogger("homeview.routes")
APP_NAME = "homeview"
MODULE = "homeview_server"
APP_DOWNLOAD = "https://github.com/meirgarfinkel/home/releases?q=homeview-android"
MOVE_FAILED = (CameraAuthError, CameraUnreachable, LinkieError, OnvifAuthError, OnvifFault, OnvifUnreachable, OSError)


class OnBody(BaseModel):
    on: bool


class MoveBody(BaseModel):
    direction: Literal["up", "down", "left", "right"]


def owner_only(request: Request) -> None:
    require_owner(request, "Only on the computer HomeView runs on.")


def _view(settings: Settings, go2rtc: Go2rtc) -> dict:
    return {
        "cameras": [c.public() for c in settings.cameras],
        "start_with_computer": autostart.enabled(APP_NAME),
        "reader_problem": go2rtc.problem,
    }


def _camera(settings: Settings, camera_id: str):
    cam = settings.camera(camera_id)
    if cam is None:
        raise HTTPException(404, "There's no such camera.")
    return cam


def register(api: FastAPI, ctx: LaunchContext, settings: Settings, go2rtc: Go2rtc, holds: Holds, changed) -> None:
    """Status, who's asking, the cameras; and (below) watching and moving them, and this computer's settings."""
    register_watching(api, settings, go2rtc, holds)
    register_device(api, ctx, settings, go2rtc)

    @api.get("/api/status")
    def status() -> dict:
        host = ctx.tailnet_host()
        return {"first_run_done": bool(settings.cameras), "tailnet_url": f"https://{host}/" if host else None}

    @api.get("/api/me")
    def me(request: Request) -> dict:
        return visitor_view(request)

    @api.get("/api/settings")
    def get_settings() -> dict:
        return _view(settings, go2rtc)

    @api.delete("/api/cameras/{camera_id}")
    def remove_camera(camera_id: str, request: Request) -> dict:
        owner_only(request)
        _camera(settings, camera_id)
        settings.remove(camera_id)
        changed()
        return _view(settings, go2rtc)


def register_watching(api: FastAPI, settings: Settings, go2rtc: Go2rtc, holds: Holds) -> None:
    @api.post("/api/cameras/{camera_id}/move")
    def move(camera_id: str, body: MoveBody) -> dict:
        """Held: sent again every few hundred ms; the camera stops by itself when they stop coming."""
        hold = holds.for_camera(_camera(settings, camera_id))
        if hold is None:
            raise HTTPException(409, "This camera doesn't move.")
        try:
            hold.move(body.direction)
        except MOVE_FAILED as e:
            log.info("pan and tilt failed: %s", type(e).__name__)
            raise HTTPException(502, "The camera didn't move. It may not be answering just now.") from e
        return {"moving": body.direction}

    @api.post("/api/cameras/{camera_id}/stop")
    def stop(camera_id: str) -> dict:
        hold = holds.for_camera(_camera(settings, camera_id))
        if hold is None:
            raise HTTPException(409, "This camera doesn't move.")
        try:
            hold.stop()
        except MOVE_FAILED as e:
            raise HTTPException(502, "The camera didn't answer the stop.") from e
        return {"moving": None}

    @api.websocket("/api/cameras/{camera_id}/live")
    async def live_stream(ws: WebSocket, camera_id: str) -> None:
        if settings.camera(camera_id) is None:
            await ws.close(1008, "There's no such camera.")
            return
        await live.pass_on(ws, camera_id, go2rtc)


def register_device(api: FastAPI, ctx: LaunchContext, settings: Settings, go2rtc: Go2rtc) -> None:
    @api.get("/api/phone")
    def phone(request: Request) -> dict:
        owner_only(request)
        if ctx.helper is None:
            return {"state": "error", "signInUrl": None, "address": None,
                    "message": "Tailscale isn't part of this copy of HomeView."}  # fmt: skip
        return phone_view(ctx.helper.status)

    @api.get("/api/qr")
    def qr(which: Literal["address", "connect", "app"] = Query("address", alias="for")) -> Response:
        """The HomeView app's download (app), the code the app scans to connect (connect,
        homeview://connect?host=…), or the tailnet address for a phone's browser (address)."""
        if which == "app":
            return Response(qr_svg(APP_DOWNLOAD), media_type="image/svg+xml")
        host = ctx.tailnet_host()
        if not host:
            raise HTTPException(409, "HomeView isn't on Tailscale yet.")
        target = f"homeview://connect?host={host}" if which == "connect" else f"https://{host}/"
        return Response(qr_svg(target), media_type="image/svg+xml")

    @api.put("/api/start-with-computer")
    async def start_with_computer(body: OnBody, request: Request) -> dict:
        owner_only(request)
        await run_in_threadpool(autostart.set, APP_NAME, start_command(MODULE), body.on)
        return _view(settings, go2rtc)
