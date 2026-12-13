# SPDX-License-Identifier: AGPL-3.0-or-later
"""A camera's live stream for the page: the page's WebSocket, passed on to go2rtc's MSE WebSocket for that one
camera (ADR 0035). The page sends one request, {"type": "mse", "value": "<codecs it plays>"}, and gets back
{"type": "mse", "value": "<the stream's MIME type>"} and then the stream itself, fragmented MP4 in binary messages.
Nothing else goes up to go2rtc, and go2rtc's own messages come down only as "mse" or a plain {"type": "error"}
(its error text could name the camera's address)."""

import asyncio
import contextlib
import json
import re

import websockets
from starlette.websockets import WebSocket, WebSocketDisconnect

from .go2rtc import Go2rtc

CODECS = re.compile(r"[A-Za-z0-9.,]{0,300}")
FIRST_MESSAGE_WAIT = 10.0


async def _first_request(ws: WebSocket) -> str | None:
    try:
        raw = await asyncio.wait_for(ws.receive_text(), FIRST_MESSAGE_WAIT)
        msg = json.loads(raw)
    except (TimeoutError, ValueError, KeyError, WebSocketDisconnect):
        return None
    if not isinstance(msg, dict) or msg.get("type") != "mse" or not isinstance(msg.get("value", ""), str):
        return None
    value = msg.get("value", "")
    return value if CODECS.fullmatch(value) else None


async def _down(up, ws: WebSocket) -> None:
    async for msg in up:
        if isinstance(msg, bytes):
            await ws.send_bytes(msg)
            continue
        try:
            m = json.loads(msg)
        except ValueError:
            continue
        if m.get("type") == "mse" and isinstance(m.get("value"), str):
            await ws.send_text(json.dumps({"type": "mse", "value": m["value"]}))
        elif m.get("type") == "error":
            await ws.send_text(json.dumps({"type": "error"}))


async def _drain(ws: WebSocket) -> None:
    """Reads (and drops) what the page sends, so its leaving is noticed."""
    with contextlib.suppress(WebSocketDisconnect):
        while True:
            msg = await ws.receive()
            if msg["type"] == "websocket.disconnect":
                return


async def pass_on(ws: WebSocket, camera_id: str, go2rtc: Go2rtc) -> None:
    await ws.accept()
    codecs = await _first_request(ws)
    if codecs is None:
        await ws.close(1008, "Expected a stream request.")
        return
    if not go2rtc.running:
        await ws.send_text(json.dumps({"type": "error"}))
        await ws.close(1011, "The camera reader isn't running.")
        return
    try:
        url = go2rtc.ws_url(camera_id)
        async with websockets.connect(url, max_size=None, open_timeout=5, ping_interval=None) as up:
            await up.send(json.dumps({"type": "mse", "value": codecs}))
            down = asyncio.create_task(_down(up, ws))
            gone = asyncio.create_task(_drain(ws))
            done, pending = await asyncio.wait({down, gone}, return_when=asyncio.FIRST_COMPLETED)
            for t in pending:
                t.cancel()
            for t in pending:
                with contextlib.suppress(asyncio.CancelledError, Exception):
                    await t
            for t in done:
                t.exception()  # (retrieved: a closed page or a stopped go2rtc ends the stream either way)
    except (OSError, websockets.WebSocketException, TimeoutError):
        with contextlib.suppress(Exception):
            await ws.send_text(json.dumps({"type": "error"}))
    with contextlib.suppress(Exception):
        await ws.close()
