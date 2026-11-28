# SPDX-License-Identifier: AGPL-3.0-or-later
"""Starts homepix: `python -m homepix_server`, no options (CLAUDE.md)."""

from pathlib import Path

from PIL import Image, ImageDraw

from home_core.launch import run_app

from .app import create_app

PORT = 47250
WEB_DIR = Path(__file__).resolve().parents[2] / "web" / "dist"
ACCENT = (173, 85, 43, 255)  # accent.fill, docs/DESIGN-SYSTEM.md


def make_icon() -> Image.Image:
    """The tray icon: a terracotta pebble."""
    icon = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    ImageDraw.Draw(icon).ellipse((4, 4, 60, 60), fill=ACCENT)
    return icon


def main() -> None:
    run_app("homepix", PORT, lambda ctx: create_app(ctx, WEB_DIR), make_icon())


if __name__ == "__main__":
    main()
