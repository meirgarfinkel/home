# SPDX-License-Identifier: AGPL-3.0-or-later
"""Starts homepix: `python -m homepix_server`, no options for people (CLAUDE.md). The autostart entry adds
`--at-login`, so a start at login stays quietly in the tray."""

import os
import sys
from pathlib import Path

from PIL import Image

from home_core.launch import AT_LOGIN, run_app
from home_core.places import Places

from . import bundle, menu_entry
from .app import create_app
from .db import Index
from .indexer import Indexer

PORT = 47250
WEB_DIR = bundle.web_dir()
ICON = Path(__file__).with_name("homepix-icon.png")  # the old homepix's logo, copied unchanged


def make_icon() -> Image.Image:
    """The tray icon: HomePix's logo (a roof with a chimney over a camera lens, on a dark circle)."""
    with Image.open(ICON) as im:
        return im.convert("RGBA")


def make_server(ctx):
    """The app for this run: the index and its indexer live in homepix's data folder."""
    index = Index(ctx.places.data_dir / "index.db")
    thumbs_dir = ctx.places.data_dir / "thumbs"
    indexer = Indexer(index, thumbs_dir)
    return create_app(ctx, WEB_DIR, index=index, indexer=indexer, thumbs_dir=thumbs_dir, run_indexer=True)


def main(argv: list[str] | None = None) -> None:
    args = sys.argv if argv is None else argv
    bundle.give_output_a_place(Places("homepix").data_dir)
    if "--self-test" in args[1:]:  # (the downloads' checks: never something people type)
        from . import selftest

        sys.exit(selftest.run())
    if os.environ.get("APPIMAGE"):  # the Linux download: HomePix in the applications menu
        menu_entry.write(os.environ["APPIMAGE"], ICON, Places("homepix").data_dir)
    run_app("homepix", PORT, make_server, make_icon(), at_login=AT_LOGIN in args[1:], display_name="HomePix")


if __name__ == "__main__":
    main()
