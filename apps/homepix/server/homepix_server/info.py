# SPDX-License-Identifier: AGPL-3.0-or-later
# Adapted from homepix's core/info.py (GPL-3.0, same author).
"""What the viewer's info panel shows about one item (PIX-2.9), and where its file is right now.

A file is only ever reached through its index row: the library's current folder plus the row's path, never
leaving that folder and never through a link (Review Focus 1 of the viewer's plan).
"""

import os
from pathlib import Path

from PIL import ExifTags, Image

from . import drives
from .db import Index, ItemRef
from .media import exiftool
from .media.video import video_size

GPS_IFD = 0x8825
EXIF_IFD = 0x8769
DATE_SOURCES = {
    "exif": "written in the photo (EXIF)",
    "file-modified": "guessed from when the file was last changed",
    "video": "recorded in the video",
    "filename": "from the file's name",
    "placeholder": "a stand-in date (1 January at midnight, or the like): only the year may be right",
    None: "unknown",
}


def resolve(index: Index, item: ItemRef, rel_path: str | None = None) -> Path | None:
    """The item's file (or another file of its library, by path) as it is now; None when its drive is unplugged,
    the file is gone, or the path would leave the library or pass through a link."""
    lib = index.library(item.library_id)
    root = drives.locate(lib.drive_id, lib.rel_root) if lib else None
    if root is None:
        return None
    root = root.resolve()
    rel = rel_path if rel_path is not None else item.rel_path
    path = root
    for part in Path(rel).parts:
        if part in ("..", "/") or part.startswith("/"):
            return None
        path = path / part
        if path.is_symlink():
            return None
    if not path.resolve().is_relative_to(root) or not path.is_file():
        return None
    return path


def _gps_decimal(value, ref) -> float:
    """EXIF degrees/minutes/seconds to a signed decimal."""
    d, m, s = (float(x) for x in value)
    v = d + m / 60 + s / 3600
    return -v if ref in ("S", "W") else v


def read_exif(path: Path) -> dict:
    """Camera, lens, exposure, dimensions and GPS from the file. Missing values are simply left out."""
    out: dict = {}
    with Image.open(path) as img:
        w, h = img.size
        exif = img.getexif()
        if exif.get(ExifTags.Base.Orientation) in (5, 6, 7, 8):  # shown rotated a quarter turn
            w, h = h, w
        out["dimensions"] = [w, h]
        sub = exif.get_ifd(EXIF_IFD)
        make, model = (str(exif.get(t) or "").strip("\x00 ") for t in (ExifTags.Base.Make, ExifTags.Base.Model))
        if model:
            out["camera"] = model if model.lower().startswith(make.lower()) else f"{make} {model}".strip()
        lens = str(sub.get(ExifTags.Base.LensModel) or "").strip("\x00 ")
        if lens:
            out["lens"] = lens
        parts = []
        if f := sub.get(ExifTags.Base.FNumber):
            parts.append(f"f/{float(f):g}")
        if t := sub.get(ExifTags.Base.ExposureTime):
            t = float(t)
            parts.append(f"1/{round(1 / t)} s" if 0 < t < 1 else f"{t:g} s")
        if iso := sub.get(ExifTags.Base.ISOSpeedRatings):
            parts.append(f"ISO {iso[0] if isinstance(iso, tuple) else iso}")
        if fl := sub.get(ExifTags.Base.FocalLength):
            parts.append(f"{float(fl):g} mm")
        if parts:
            out["exposure"] = " · ".join(parts)
        gps = exif.get_ifd(GPS_IFD)
        try:
            lat = _gps_decimal(gps[ExifTags.GPS.GPSLatitude], gps.get(ExifTags.GPS.GPSLatitudeRef))
            lon = _gps_decimal(gps[ExifTags.GPS.GPSLongitude], gps.get(ExifTags.GPS.GPSLongitudeRef))
            if lat or lon:  # 0,0 is what some phones write when they had no fix
                out["gps"] = [round(lat, 6), round(lon, 6)]
        except (KeyError, TypeError, ValueError, ZeroDivisionError):
            pass
    return out


def human_size(n: int) -> str:
    for unit in ("bytes", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n} {unit}" if unit == "bytes" else f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} GB"


ROTATABLE = {
    ".jpg",
    ".jpeg",
    ".png",
    ".tif",
    ".tiff",
    ".webp",
    ".heic",
    ".heif",
    ".avif",
    ".dng",
    ".cr2",
    ".nef",
    ".arw",
    ".orf",
    ".rw2",
    ".pef",
}  # fmt: skip  (metadata.ROTATABLE's types, by name)


def can_rotate(kind: str, path) -> bool:
    """Is Rotate offered for it: a photo of a type ExifTool writes an orientation into, with ExifTool here."""
    return kind in ("photo", "live") and Path(path).suffix.lower() in ROTATABLE and exiftool.available()


def item_info(index: Index, item: ItemRef) -> dict:
    lib = index.library(item.library_id)
    out = {
        "id": item.id,
        "kind": item.kind,
        "taken": item.taken,
        "dateSource": DATE_SOURCES.get(item.taken_source, item.taken_source),
        "size": human_size(item.size),
        "library": lib.label if lib else "",
        "path": item.rel_path,
        "offline": False,
    }
    if item.width and item.height:  # the thumbnail's size: only the shape (real pixels come from the file)
        out["shape"] = [item.width, item.height]
    if item.duration:
        out["duration"] = item.duration
    path = resolve(index, item)
    if path is None:
        out["offline"] = True
        return out
    try:
        out["size"] = human_size(os.stat(path).st_size)
        out["canRotate"] = can_rotate(item.kind, path)
        if item.kind in ("photo", "live"):
            out.update(read_exif(path))
        elif dims := video_size(path):
            out["dimensions"] = list(dims)
    except OSError:
        out["offline"] = True
    except Exception:  # a damaged file still shows what the index knows
        pass
    return out
