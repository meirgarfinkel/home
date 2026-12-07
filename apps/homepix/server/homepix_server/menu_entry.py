# SPDX-License-Identifier: AGPL-3.0-or-later
"""The AppImage puts HomePix in the person's applications menu (the downloads design): a .desktop entry in their
own folders, pointing at the AppImage wherever it is now (moving it rewrites the entry at the next start)."""

import logging
import os
import shutil
from pathlib import Path

from home_core.autostart import desktop_exec

log = logging.getLogger(__name__)


def write(appimage: str, icon_src: Path, data_dir: Path) -> None:
    """Write (or rewrite) the entry; a failure is logged and never stops the start."""
    try:
        share = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
        entry = share / "applications" / "homepix.desktop"
        icon = data_dir / "homepix-icon.png"  # (beside the data, which outlives any one AppImage)
        text = (
            "[Desktop Entry]\nType=Application\nName=HomePix\nComment=Your photos and videos, in your browser\n"
            f"Exec={desktop_exec([appimage])}\nTryExec={appimage}\nIcon={icon}\nTerminal=false\n"
            "Categories=Graphics;Photography;Viewer;\n"
        )
        if not icon.is_file():
            data_dir.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(icon_src, icon)
        if entry.is_file() and entry.read_text() == text:
            return
        entry.parent.mkdir(parents=True, exist_ok=True)
        entry.write_text(text)
    except OSError as e:
        log.warning("couldn't add HomePix to the applications menu: %s", e)
