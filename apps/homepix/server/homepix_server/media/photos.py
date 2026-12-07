# SPDX-License-Identifier: AGPL-3.0-or-later
# Adapted from homepix's core/media.py (GPL-3.0, same author).
"""Reading photos: which files count, and decoding them. When they were taken is in dates.py."""

from pathlib import Path

from PIL import Image, ImageFile, ImageOps

try:  # iPhone .heic photos
    from pillow_heif import register_heif_opener

    register_heif_opener()
    HEIF = True
except ImportError:
    HEIF = False

Image.MAX_IMAGE_PIXELS = 300_000_000  # allow big panoramas
ImageFile.LOAD_TRUNCATED_IMAGES = True  # a photo cut short (e.g. by an interrupted copy) still shows what's there

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff", ".gif", ".dng"}  # DNG: its preview
if HEIF:
    IMAGE_EXTS |= {".heic", ".heif"}

WORK_SIZE = 1024  # photos are decoded at most this big (faster, less memory)


def photo_size(path: Path) -> tuple[int, int]:
    """The photo's own width and height, upright (read from its header: nothing is decoded)."""
    with Image.open(path) as img:
        w, h = img.size
        orientation = img.getexif().get(0x0112, 1)
    return (h, w) if orientation in (5, 6, 7, 8) else (w, h)


def load_photo(path: Path, max_side: int = WORK_SIZE) -> Image.Image:
    img = Image.open(path)
    # JPEGs decode straight to a smaller size: much faster. A little under max_side is allowed, so a camera's
    # 4,032 px halves to 2,016 for a 2,048 screen image (a quarter of the pixels) instead of decoding it whole.
    # (The draft box follows the photo's shape: Pillow halves only while both sides still fill it.)
    w, h = img.size
    k = max_side * 0.95 / max(w, h, 1)
    if k < 1:
        img.draft("RGB", (max(1, int(w * k)), max(1, int(h * k))))
    img = ImageOps.exif_transpose(img)
    img = img.convert("RGB")
    if max(img.size) > max_side:
        img.thumbnail((max_side, max_side), Image.BILINEAR)
    return img
