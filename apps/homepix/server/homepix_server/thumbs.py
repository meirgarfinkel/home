# SPDX-License-Identifier: AGPL-3.0-or-later
"""Thumbnails: made once per photo, square crops of its middle, at two sizes (ADR 0008).

Named by the photo's fingerprint, so a moved or renamed photo keeps its thumbnails and an edited one gets new
ones; served with immutable caching, so a browser never fetches one twice.
"""

from pathlib import Path

from PIL import Image

SIZES = (256, 640)
FORMAT = "webp"  # chosen against AVIF by measurement (plan Task 8)
QUALITY = 75


def path(folder: Path, fingerprint: str, size: int) -> Path:
    return folder / fingerprint[:2] / f"{fingerprint}-{size}.{FORMAT}"


def exists(folder: Path, fingerprint: str) -> bool:
    return all(path(folder, fingerprint, s).is_file() for s in SIZES)


def make(image: Image.Image, fingerprint: str, folder: Path) -> None:
    side = min(image.size)
    left, top = (image.width - side) // 2, (image.height - side) // 2
    square = image.crop((left, top, left + side, top + side))
    for size in sorted(SIZES, reverse=True):
        out = square if side <= size else square.resize((size, size), Image.LANCZOS)
        target = path(folder, fingerprint, size)
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = target.with_suffix(".tmp")
        out.save(tmp, format=FORMAT.upper(), quality=QUALITY, method=4)
        tmp.replace(target)
