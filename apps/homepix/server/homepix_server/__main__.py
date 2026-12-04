# SPDX-License-Identifier: AGPL-3.0-or-later
"""Starts homepix: `python -m homepix_server`, no options for people (CLAUDE.md). The autostart entry adds
`--at-login`, so a start at login stays quietly in the tray."""

import sys
import threading
from pathlib import Path

from PIL import Image

from home_core.launch import AT_LOGIN, run_app

from . import oldapp
from .app import create_app
from .db import Index
from .indexer import Indexer
from .search import oldlibrary

PORT = 47250
WEB_DIR = Path(__file__).resolve().parents[2] / "web" / "dist"
ICON = Path(__file__).with_name("homepix-icon.png")  # the old homepix's logo, copied unchanged


def make_icon() -> Image.Image:
    """The tray icon: HomePix's logo (a roof with a chimney over a camera lens, on a dark circle)."""
    with Image.open(ICON) as im:
        return im.convert("RGBA")


def make_server(ctx):
    """The app for this run: the index and its indexer live in homepix's data folder."""
    index = Index(ctx.places.data_dir / "index.db")
    thumbs_dir = ctx.places.data_dir / "thumbs"
    old_settings = ctx.places.data_dir / "settings.json"  # the old homepix's (same data folder): only read
    oldapp.carry_over_left_out(index, old_settings)
    oldapp.carry_over_imports(index, old_settings, ctx.places.data_dir / "homepix.db")
    indexer = Indexer(index, thumbs_dir, old_settings=old_settings)
    # what the old homepix knew about each library folder (people, faces, search readings): once, in the background
    threading.Thread(target=oldlibrary.bring_in, args=(index,), name="old-search", daemon=True).start()
    return create_app(ctx, WEB_DIR, index=index, indexer=indexer, thumbs_dir=thumbs_dir, run_indexer=True)


def main(argv: list[str] | None = None) -> None:
    args = sys.argv if argv is None else argv
    run_app("homepix", PORT, make_server, make_icon(), at_login=AT_LOGIN in args[1:], display_name="HomePix")


if __name__ == "__main__":
    main()
