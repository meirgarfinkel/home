# SPDX-License-Identifier: AGPL-3.0-or-later
"""Starts homeview: `python -m homeview_server`, no options for people. The autostart entry adds `--at-login`, so a
start at login stays quietly in the tray."""

import sys
import threading
from pathlib import Path

from PIL import Image

from home_core.launch import AT_LOGIN, LaunchContext, run_app

from . import follow
from .app import create_app
from .go2rtc import Go2rtc
from .settings import Settings

PORT = 47270
SOURCE_ROOT = Path(__file__).resolve().parents[2]
BUNDLE_ROOT = Path(getattr(sys, "_MEIPASS", SOURCE_ROOT))
WEB_DIR = (BUNDLE_ROOT if getattr(sys, "frozen", False) else SOURCE_ROOT) / "web" / "dist"
ICON = Path(__file__).with_name("homeview-icon.png")


def make_icon() -> Image.Image:
    with Image.open(ICON) as im:
        return im.convert("RGBA")


def make_server(ctx: LaunchContext):
    """The app for this run: the cameras live in homeview's data folder; go2rtc's config beside them."""
    settings = Settings.load(ctx.places.data_dir / "settings.json")
    go2rtc = Go2rtc(ctx.places.data_dir)
    app = create_app(ctx, WEB_DIR, settings=settings, go2rtc=go2rtc)
    follow.start(settings, lambda: go2rtc.apply(settings.cameras), threading.Event())
    return app


def main(argv: list[str] | None = None) -> None:
    args = sys.argv if argv is None else argv
    run_app("homeview", PORT, make_server, make_icon(), at_login=AT_LOGIN in args[1:], display_name="HomeView")


if __name__ == "__main__":
    main()
