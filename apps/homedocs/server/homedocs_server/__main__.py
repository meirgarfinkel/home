# SPDX-License-Identifier: AGPL-3.0-or-later
"""Starts homedocs: `python -m homedocs_server`, no options for people. The autostart entry adds `--at-login`,
so a start at login stays quietly in the tray."""

import sys
from pathlib import Path

from PIL import Image

from home_core.launch import AT_LOGIN, LaunchContext, run_app

from .app import create_app
from .engine import Engine
from .settings import Settings

PORT = 47260
SOURCE_ROOT = Path(__file__).resolve().parents[2]
BUNDLE_ROOT = Path(getattr(sys, "_MEIPASS", SOURCE_ROOT))
WEB_DIR = (BUNDLE_ROOT if getattr(sys, "frozen", False) else SOURCE_ROOT) / "web" / "dist"
ICON = Path(__file__).with_name("homedocs-icon.png")


def make_icon() -> Image.Image:
    with Image.open(ICON) as im:
        return im.convert("RGBA")


def make_server(ctx: LaunchContext):
    """The app for this run: the library and the settings live in homedocs' data folder."""
    settings = Settings.load(ctx.places.data_dir / "settings.json")
    engine = Engine(ctx.places.data_dir, settings.folders, settings.left_out)
    return create_app(ctx, WEB_DIR, engine=engine, settings=settings)


def main(argv: list[str] | None = None) -> None:
    args = sys.argv if argv is None else argv
    run_app("homedocs", PORT, make_server, make_icon(), at_login=AT_LOGIN in args[1:], display_name="HomeDocs")


if __name__ == "__main__":
    main()
