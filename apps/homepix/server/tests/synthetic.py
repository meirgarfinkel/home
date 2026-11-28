# SPDX-License-Identifier: AGPL-3.0-or-later
"""Synthetic photo libraries for tests: generated images and videos, never real photos (CLAUDE.md).

`make_library` writes JPEGs (some rotated, some named like a Pixel's), HEICs, short MP4s, Live Photo pairs
(a HEIC and a MOV with the same name, taken at the same moment), sidecars, one unreadable file, and a hidden
`.private/` folder whose photos must never be found.
"""

import datetime as dt
import random
import struct
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

EXIF_IFD = 0x8769
DATE_ORIGINAL = 36867
ORIENTATION = 0x0112


@dataclass
class SyntheticInfo:
    photos: list[Path] = field(default_factory=list)
    videos: list[Path] = field(default_factory=list)
    live: list[tuple[Path, Path]] = field(default_factory=list)  # (photo, movie)
    sidecars: list[Path] = field(default_factory=list)
    unreadable: list[Path] = field(default_factory=list)
    hidden: list[Path] = field(default_factory=list)
    taken: dict[Path, dt.datetime] = field(default_factory=dict)

    @property
    def items(self) -> int:
        """What the timeline should show: photos, videos and Live Photos (one each)."""
        return len(self.photos) + len(self.videos) + len(self.live)


def _picture(rng: random.Random, w: int, h: int) -> Image.Image:
    a = np.array([rng.randrange(256) for _ in range(3)], np.float32)
    b = np.array([rng.randrange(256) for _ in range(3)], np.float32)
    t = np.linspace(0, 1, w, dtype=np.float32)[None, :, None]
    row = (a * (1 - t) + b * t).astype(np.uint8)
    img = np.repeat(row, h, axis=0)
    x, y = rng.randrange(w // 2), rng.randrange(h // 2)
    img[y : y + h // 3, x : x + w // 3] = [rng.randrange(256) for _ in range(3)]
    return Image.fromarray(img, "RGB")


GPS_IFD = 0x8825
CAMERA_MODEL = 0x0110


def _dms(value: float) -> tuple[float, float, float]:
    value = abs(value)
    d = int(value)
    m = int((value - d) * 60)
    return (float(d), float(m), round(((value - d) * 60 - m) * 60, 4))


def write_photo(
    path: Path,
    when: dt.datetime | None,
    rng: random.Random,
    *,
    size=(96, 72),
    orientation=None,
    gps: tuple[float, float] | None = None,
    camera: str | None = None,
):
    img = _picture(rng, *size)
    exif = Image.Exif()
    if when:
        exif.get_ifd(EXIF_IFD)[DATE_ORIGINAL] = when.strftime("%Y:%m:%d %H:%M:%S")
    if camera:
        exif[CAMERA_MODEL] = camera
    if gps:
        g = exif.get_ifd(GPS_IFD)
        g[1], g[2] = ("N" if gps[0] >= 0 else "S"), _dms(gps[0])
        g[3], g[4] = ("E" if gps[1] >= 0 else "W"), _dms(gps[1])
    if orientation:
        exif[ORIENTATION] = orientation
    path.parent.mkdir(parents=True, exist_ok=True)
    fmt = "HEIF" if path.suffix.lower() in (".heic", ".heif") else "JPEG"
    img.save(path, format=fmt, exif=exif.tobytes())


def write_video(path: Path, rng: random.Random, frames: int = 10, size=(64, 48)):
    path.parent.mkdir(parents=True, exist_ok=True)
    w = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 10, size)
    colour = [rng.randrange(256) for _ in range(3)]
    for i in range(frames):
        frame = np.full((size[1], size[0], 3), colour, np.uint8)
        frame[:, : (i * size[0]) // frames] = 255 - np.array(colour, np.uint8)
        w.write(frame)
    w.release()


def set_video_clock(path: Path, utc: dt.datetime) -> None:
    """Write a recording time into a generated MP4's header (OpenCV leaves it unset), as a phone would."""
    data = bytearray(path.read_bytes())
    at = data.index(b"mvhd") + 4  # version (1 byte), flags (3), then the creation time
    assert data[at] == 0, "expected a version 0 header"
    seconds = int((utc - dt.datetime(1904, 1, 1)).total_seconds())
    data[at + 4 : at + 8] = struct.pack(">I", seconds)
    path.write_bytes(bytes(data))


def make_library(
    root: Path, n: int, *, start_year=2011, seed=1, videos=0.05, live=0.03, heic=0.05, hidden=True
) -> SyntheticInfo:
    import pillow_heif

    pillow_heif.register_heif_opener()
    rng = random.Random(seed)
    info = SyntheticInfo()
    span = (dt.datetime(start_year + 15, 1, 1) - dt.datetime(start_year, 1, 1)).total_seconds()
    for i in range(n):
        when = dt.datetime(start_year, 1, 1) + dt.timedelta(seconds=rng.randrange(int(span)))
        folder = root / str(when.year)
        roll = rng.random()
        if roll < videos:
            p = folder / f"VID_{i:06d}.mp4"
            write_video(p, rng)
            info.videos.append(p)
        elif roll < videos + live:
            p, m = folder / f"IMG_{i:06d}.HEIC", folder / f"IMG_{i:06d}.MOV"
            write_photo(p, when, rng)
            write_video(m, rng, frames=15)
            info.live.append((p, m))
            info.taken[p] = when
        elif roll < videos + live + heic:
            p = folder / f"IMG_{i:06d}.heic"
            write_photo(p, when, rng)
            info.photos.append(p)
            info.taken[p] = when
        elif roll < videos + live + heic + 0.05:
            p = folder / f"PXL_{when:%Y%m%d_%H%M%S}000.jpg"  # no EXIF: dated by its (UTC) name
            write_photo(p, None, rng)
            info.photos.append(p)
        else:
            p = folder / f"IMG_{i:06d}.jpg"
            write_photo(p, when, rng, orientation=6 if rng.random() < 0.1 else None)
            info.photos.append(p)
            info.taken[p] = when
            if rng.random() < 0.05:
                side = p.with_suffix(".xmp")
                side.write_text("<x:xmpmeta xmlns:x='adobe:ns:meta/'/>")
                info.sidecars.append(side)
    broken = root / "broken.jpg"
    broken.write_bytes(bytes(rng.randrange(256) for _ in range(500)))
    info.unreadable.append(broken)
    if hidden:
        for j in range(3):
            p = root / ".private" / f"IMG_hidden_{j}.jpg"
            write_photo(p, dt.datetime(2020, 1, 1), rng)
            info.hidden.append(p)
    return info
