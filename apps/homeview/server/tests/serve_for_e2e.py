# SPDX-License-Identifier: AGPL-3.0-or-later
"""Serves homeview for the browser tests (apps/homeview/web/playwright.config.ts): the real app with a fake go2rtc,
a throwaway data folder, no tray, no Tailscale. HOMEVIEW_E2E_CAMERA=1 saves one camera that moves (its moves are
written to moves.txt in the data folder); without it, the first run's setup shows."""

import os
import sys
from pathlib import Path

import uvicorn

from home_core.launch import LaunchContext
from home_core.places import Places
from homeview_server.__main__ import WEB_DIR
from homeview_server.app import create_app
from homeview_server.cameras import Holds
from homeview_server.go2rtc import Go2rtc
from homeview_server.settings import Camera, Settings

PORT = int(os.environ.get("HOMEVIEW_E2E_PORT", "47272"))
FAKE = [sys.executable, str(Path(__file__).with_name("fake_go2rtc.py"))]


class WrittenMoves:
    def __init__(self, path: Path):
        self.path = path

    def _say(self, what: str) -> None:
        with self.path.open("a") as f:
            f.write(what + "\n")

    def start(self, d):
        self._say(f"start {d}")

    def renew(self, d):
        self._say(f"renew {d}")

    def stop(self):
        self._say("stop")


def main() -> None:
    places = Places("homeview")
    ctx = LaunchContext(places=places, helper=None, secret="e2e", port=PORT, tailnet_host=lambda: None)
    settings = Settings.load(places.data_dir / "settings.json")
    if os.environ.get("HOMEVIEW_E2E_CAMERA") and not settings.cameras:
        settings.add(Camera(id="cam-1", name="Nursery", kind="rtsp", host="192.168.1.9", username="admin",
                            password="pw", rtsp_url="rtsp://192.168.1.9:554/live", ptz=True))  # fmt: skip
    moves = WrittenMoves(places.data_dir / "moves.txt")
    app = create_app(ctx, WEB_DIR, settings=settings, go2rtc=Go2rtc(places.data_dir, command=FAKE),
                     holds=Holds(lambda cam: moves))  # fmt: skip
    uvicorn.run(app, host="127.0.0.1", port=PORT, log_level="warning")


if __name__ == "__main__":
    main()
