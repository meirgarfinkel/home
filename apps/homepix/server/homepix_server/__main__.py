# SPDX-License-Identifier: AGPL-3.0-or-later
"""Starts homepix: `python -m homepix_server`, no options for people (CLAUDE.md). The autostart entry adds
`--at-login`, so a start at login stays quietly in the tray."""

import sys
from pathlib import Path

from PIL import Image, ImageDraw

from home_core.launch import AT_LOGIN, run_app

from . import oldapp
from .app import create_app
from .db import Index
from .indexer import Indexer

PORT = 47250
WEB_DIR = Path(__file__).resolve().parents[2] / "web" / "dist"
ACCENT = (173, 85, 43, 255)  # accent.fill, docs/DESIGN-SYSTEM.md


def make_icon() -> Image.Image:
    """The tray icon: a terracotta pebble."""
    icon = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    ImageDraw.Draw(icon).ellipse((4, 4, 60, 60), fill=ACCENT)
    return icon


def make_server(ctx):
    """The app for this run: the index and its indexer live in homepix's data folder."""
    index = Index(ctx.places.data_dir / "index.db")
    thumbs_dir = ctx.places.data_dir / "thumbs"
    old_settings = ctx.places.data_dir / "settings.json"  # the old homepix's (same data folder): only read
    oldapp.carry_over_left_out(index, old_settings)
    oldapp.carry_over_imports(index, old_settings, ctx.places.data_dir / "homepix.db")
    indexer = Indexer(index, thumbs_dir, old_settings=old_settings)
    return create_app(ctx, WEB_DIR, index=index, indexer=indexer, thumbs_dir=thumbs_dir, run_indexer=True)


def main(argv: list[str] | None = None) -> None:
    args = sys.argv if argv is None else argv
    run_app("homepix", PORT, make_server, make_icon(), at_login=AT_LOGIN in args[1:], display_name="HomePix")


if __name__ == "__main__":
    main()
