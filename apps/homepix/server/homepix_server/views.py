# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the viewer shows: a photo at screen size, the full photo, and the computer's own apps for a file.

Made on first ask from the library file and kept in HomePix's data folder by fingerprint (an edited photo gets
new ones); the library's files are only ever read (PIX-G2). Formats a browser can't show (HEIC, DNG, TIFF,
BMP) are shown as JPEG (PIX-1.2). Videos are served as they are, never converted (the owner).
"""

import os
import subprocess
import sys
from pathlib import Path

from PIL import Image

from .media.photos import load_photo
from .media.video import video_frame

SCREEN = 2048
BROWSER_IMAGES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp",
                  ".gif": "image/gif"}  # fmt: skip
VIDEO_TYPES = {".mp4": "video/mp4", ".m4v": "video/mp4", ".mov": "video/quicktime"}


def _atomic_save(img: Image.Image, target: Path, fmt: str, **opts) -> Path:
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(target.suffix + ".tmp")
    img.save(tmp, format=fmt, **opts)
    tmp.replace(target)
    return target


def screen_path(folder: Path, fingerprint: str) -> Path:
    return folder / "screen" / fingerprint[:2] / f"{fingerprint}.webp"


def screen(path: Path, fingerprint: str, folder: Path, video: bool = False) -> Path:
    """The photo (or a video's frame) fitted within SCREEN px, the right way up, as WebP."""
    target = screen_path(folder, fingerprint)
    if target.is_file():
        return target
    img = video_frame(path, SCREEN) if video else load_photo(path, SCREEN)
    if img is None:
        raise ValueError("no picture in it")
    # method 0: WebP's quickest (~50 ms for 2,048 px against ~250 ms), for a file about 5% bigger
    return _atomic_save(img.convert("RGB"), target, "WEBP", quality=80, method=0)


def full(path: Path, fingerprint: str, folder: Path) -> tuple[Path, str]:
    """The full photo: the original when a browser can show it, else a full-size JPEG kept by fingerprint."""
    media = BROWSER_IMAGES.get(path.suffix.lower())
    if media:
        return path, media
    target = folder / "full" / fingerprint[:2] / f"{fingerprint}.jpg"
    if not target.is_file():
        _atomic_save(load_photo(path, 1 << 15), target, "JPEG", quality=90)
    return target, "image/jpeg"


def video_type(path: Path) -> str:
    return VIDEO_TYPES.get(path.suffix.lower(), "application/octet-stream")


class Launcher:
    """The computer's own apps (ADR 0013): open a file in its default app, show it in the file manager."""

    def open(self, path: Path) -> None:
        if sys.platform == "win32":
            os.startfile(path)  # noqa: S606 - a file in the owner's own library, opened on the owner's request
        else:
            subprocess.Popen(["xdg-open", str(path)], start_new_session=True)

    def show(self, path: Path) -> None:
        if sys.platform == "win32":
            subprocess.Popen(["explorer", f"/select,{path}"])
            return
        uri = path.as_uri()
        shown = subprocess.run(
            ["dbus-send", "--session", "--dest=org.freedesktop.FileManager1", "--type=method_call",
             "/org/freedesktop/FileManager1", "org.freedesktop.FileManager1.ShowItems",
             f"array:string:{uri}", "string:"],
            capture_output=True,
        )  # fmt: skip
        if shown.returncode != 0:  # no file manager that can select a file: open its folder
            subprocess.Popen(["xdg-open", str(path.parent)], start_new_session=True)
