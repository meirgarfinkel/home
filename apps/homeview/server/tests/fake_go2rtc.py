# SPDX-License-Identifier: AGPL-3.0-or-later
"""A stand-in for go2rtc, run as the real one is (`fake_go2rtc.py -config <file>`): GET /api answers 200, and
/api/ws?src=<camera> answers an "mse" request with a MIME type and three binary pieces (src "cam-broken" gets
go2rtc's error instead, naming a made-up address with a login). It writes what it was asked into <config>.asked."""

import asyncio
import json
import re
import sys
from http import HTTPStatus
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from websockets.asyncio.server import serve


def main() -> None:
    config = Path(sys.argv[sys.argv.index("-config") + 1])
    port = int(re.search(r"127\.0\.0\.1:(\d+)", config.read_text()).group(1))
    asked = config.with_suffix(".asked")

    def process_request(connection, request):
        if request.path == "/api":
            return connection.respond(HTTPStatus.OK, "{}")
        if not request.path.startswith("/api/ws"):
            return connection.respond(HTTPStatus.NOT_FOUND, "")
        return None

    async def handler(ws):
        src = parse_qs(urlsplit(ws.request.path).query).get("src", [""])[0]
        async for raw in ws:
            msg = json.loads(raw)
            with asked.open("a") as f:
                f.write(json.dumps({"src": src, **msg}) + "\n")
            if src == "cam-broken":
                await ws.send(json.dumps({"type": "error", "value": "dial rtsp://ann:pw@10.1.1.1 failed"}))
                continue
            await ws.send(json.dumps({"type": "mse", "value": 'video/mp4; codecs="avc1.640029,flac"'}))
            for i in range(3):
                await ws.send(bytes([i]) * 16)

    async def run():
        async with serve(handler, "127.0.0.1", port, process_request=process_request):
            await asyncio.Future()

    asyncio.run(run())


if __name__ == "__main__":
    main()
