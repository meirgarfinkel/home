# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the viewer shows: a photo at screen size, the full photo, and the computer's own apps for a file.

Made on first ask from the library file and kept in HomePix's data folder by fingerprint (an edited photo gets
new ones); the library's files are only ever read (PIX-G2). Formats a browser can't show (HEIC, DNG, TIFF,
BMP) are shown as JPEG (PIX-1.2). Videos are served as they are, never converted (the owner).
"""

import os
import subprocess
import sys
import threading
import uuid
from collections.abc import Callable
from pathlib import Path

from PIL import Image

from .media.photos import load_photo
from .media.video import video_frame

SCREEN = 2048
PHONE = 1440  # enough for a phone's screen (a camera photo fitted there is at most ~1,440 device px)
PREVIEW = 480  # shown at once while the sharp one comes (made while indexing)
SIZES = (PREVIEW, PHONE, SCREEN)
BROWSER_IMAGES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp",
                  ".gif": "image/gif"}  # fmt: skip
VIDEO_TYPES = {".mp4": "video/mp4", ".m4v": "video/mp4", ".mov": "video/quicktime"}


def _atomic_save(img: Image.Image, target: Path, fmt: str, **opts) -> Path:
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_name(f"{target.name}.{uuid.uuid4().hex}.tmp")  # its own name: never another's half-file
    try:
        img.save(tmp, format=fmt, **opts)
        tmp.replace(target)
    finally:
        tmp.unlink(missing_ok=True)
    return target


# One maker per image: the viewer asks for the same image from several places at once (the photo beside it,
# loaded ahead, the stage); the first makes it, the rest wait for it and get the same file.
_making: dict[Path, threading.Lock] = {}
_making_guard = threading.Lock()


def _made_once(target: Path, make: Callable[[], Path]) -> Path:
    if target.is_file():
        return target
    with _making_guard:
        lock = _making.setdefault(target, threading.Lock())
    try:
        with lock:
            return target if target.is_file() else make()
    finally:
        with _making_guard:
            if _making.get(target) is lock and not lock.locked():
                del _making[target]


def screen_path(folder: Path, fingerprint: str, size: int = SCREEN) -> Path:
    name = f"{fingerprint}.webp" if size == SCREEN else f"{fingerprint}-{size}.webp"
    return folder / "screen" / fingerprint[:2] / name


def screen(path: Path, fingerprint: str, folder: Path, video: bool = False, size: int = SCREEN) -> Path:
    """The photo (or a video's frame) fitted within `size` px (one of SIZES), the right way up, as WebP."""
    target = screen_path(folder, fingerprint, size)
    return _made_once(target, lambda: _make_screen(path, target, video, size))


def _make_screen(path: Path, target: Path, video: bool, size: int) -> Path:
    img = video_frame(path, size) if video else load_photo(path, size)
    if img is None:
        raise ValueError("no picture in it")
    return _save_webp(img, target, size)


def _save_webp(img: Image.Image, target: Path, size: int) -> Path:
    # method 0: WebP's quickest (~50 ms for 2,048 px against ~250 ms), for a file about 5% bigger
    return _atomic_save(img.convert("RGB"), target, "WEBP", quality=70 if size == PREVIEW else 80, method=0)


def save_preview(image: Image.Image, fingerprint: str, folder: Path) -> None:
    """The preview, from a picture already decoded (the indexer's, for the thumbnails): no second read."""
    target = screen_path(folder, fingerprint, PREVIEW)
    if target.is_file():
        return
    img = image.copy()
    img.thumbnail((PREVIEW, PREVIEW), Image.LANCZOS)
    _save_webp(img, target, PREVIEW)


def full(path: Path, fingerprint: str, folder: Path) -> tuple[Path, str]:
    """The full photo: the original when a browser can show it, else a full-size JPEG kept by fingerprint."""
    media = BROWSER_IMAGES.get(path.suffix.lower())
    if media:
        return path, media
    target = folder / "full" / fingerprint[:2] / f"{fingerprint}.jpg"
    _made_once(target, lambda: _atomic_save(load_photo(path, 1 << 15), target, "JPEG", quality=90))
    return target, "image/jpeg"


SHARE_SIZE = 2048  # Share's "Smaller, quicker to send": the long side, as a JPEG


def share_copy(path: Path, fingerprint: str, folder: Path) -> Path:
    """A photo made smaller to share: 2,048 pixels on its long side, upright, a JPEG with the original's details
    (its date and place) kept. Made once, kept by fingerprint."""
    target = folder / "share" / fingerprint[:2] / f"{fingerprint}-{SHARE_SIZE}.jpg"

    def make() -> Path:
        with Image.open(path) as src:
            exif = src.getexif()
            for ifd in (0x8769, 0x8825):  # (the date's and the place's own parts, so they're written too)
                exif.get_ifd(ifd)
        exif.pop(0x0112, None)  # turned upright already
        img = load_photo(path, SHARE_SIZE).convert("RGB")
        img.thumbnail((SHARE_SIZE, SHARE_SIZE))
        return _atomic_save(img, target, "JPEG", quality=85, exif=exif.tobytes())

    return _made_once(target, make)


def video_type(path: Path) -> str:
    return VIDEO_TYPES.get(path.suffix.lower(), "application/octet-stream")


class Launcher:
    """The computer's own apps (ADR 0013): open a file in its default app, show it in the file manager."""

    def open(self, path: Path) -> None:
        if sys.platform == "win32":
            os.startfile(path)  # noqa: S606 - a file in the owner's own library, opened on the owner's request
        elif sys.platform == "darwin":
            subprocess.Popen(["/usr/bin/open", str(path)], start_new_session=True)
        else:
            subprocess.Popen(["xdg-open", str(path)], start_new_session=True)

    def show(self, path: Path) -> None:
        if sys.platform == "win32":
            subprocess.Popen(["explorer", f"/select,{path}"])
            return
        if sys.platform == "darwin":  # (the Finder, with the file selected)
            subprocess.Popen(["/usr/bin/open", "-R", str(path)], start_new_session=True)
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
