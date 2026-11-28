# SPDX-License-Identifier: AGPL-3.0-or-later
# Adapted from homepix's core/library.py scan_folder (GPL-3.0, same author).
"""Finding a library's photos and videos, and which files belong together.

Never entered or read: anything whose name starts with `.` (hidden folders such as private ones, and the
app's own data), folders holding `.homepix-ignore`, and links (a linked folder is not followed, a linked file
is not read). Besides the files, the scan says what it couldn't read and which folders it looked through and
found empty, so the indexer can tell deleted photos from a drive that isn't there (PIX-G4).
"""

import os
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from .photos import IMAGE_EXTS
from .video import VIDEO_EXTS

IGNORE_MARKER = ".homepix-ignore"
MEDIA_EXTS = IMAGE_EXTS | VIDEO_EXTS
SIDECAR_EXTS = (".aae", ".xmp", ".json")


@dataclass
class ScanResult:
    files: dict[str, os.stat_result] = field(default_factory=dict)
    sidecars: set[str] = field(default_factory=set)
    unreadable: set[str] = field(default_factory=set)
    seen: set[str] = field(default_factory=set)
    empty: set[str] = field(default_factory=set)


@dataclass
class Group:
    main: str
    kind: Literal["photo", "video", "live"]
    movie: str | None = None
    sidecars: list[str] = field(default_factory=list)


def scan(root: Path, should_stop: Callable[[], bool] = lambda: False) -> ScanResult | None:
    """Every photo and video under root, or None if should_stop() said to stop (checked in every folder)."""
    result = ScanResult()
    stack = [str(root)]
    while stack:
        if should_stop():
            return None
        folder = stack.pop()
        try:
            with os.scandir(folder) as it:
                entries = sorted(it, key=lambda e: e.name)
        except OSError:
            result.unreadable.add(folder)
            continue
        names = {e.name for e in entries}
        if IGNORE_MARKER in names:
            continue
        result.seen.add(folder)
        if not entries:
            result.empty.add(folder)
        for entry in entries:
            if entry.name.startswith(".") or entry.is_symlink():
                continue
            try:
                if entry.is_dir(follow_symlinks=False):
                    stack.append(entry.path)
                    continue
                ext = os.path.splitext(entry.name)[1].lower()
                if ext in MEDIA_EXTS:
                    result.files[entry.path] = entry.stat(follow_symlinks=False)
                elif ext in SIDECAR_EXTS:
                    result.sidecars.add(entry.path)
            except OSError:
                result.unreadable.add(entry.path)
    return result


# A Live Photo's photo and movie: which of several same-name files pair up (the rest are items of their own).
PHOTO_PREFERENCE = (".heic", ".heif", ".jpg", ".jpeg")
MOVIE_PREFERENCE = (".mov", ".mp4", ".m4v")


def _preferred(paths: list[str], order: tuple[str, ...]) -> str:
    def rank(p: str) -> tuple[int, str]:
        ext = os.path.splitext(p)[1].lower()
        return (order.index(ext) if ext in order else len(order), p)

    return min(paths, key=rank)


def group(paths: list[str], sidecars: set[str] | frozenset[str] = frozenset()) -> list[Group]:
    """Photos and videos as the timeline shows them. Every file is an item, except that a photo and a movie
    with the same name in the same folder are one Live Photo (HEIC preferred, then JPEG; MOV preferred). A
    sidecar (IMG_1.AAE, IMG_1.xmp, or IMG_1.JPG.json) belongs to its photo. No file is ever dropped."""
    photos: dict[tuple[str, str], list[str]] = {}
    videos: dict[tuple[str, str], list[str]] = {}
    for p in paths:
        folder, name = os.path.split(p)
        stem, ext = os.path.splitext(name)
        key = (folder, stem.lower())
        (videos if ext.lower() in VIDEO_EXTS else photos).setdefault(key, []).append(p)

    groups: dict[str, Group] = {}
    for key, same in photos.items():
        movies = videos.get(key, [])
        live_photo = _preferred(same, PHOTO_PREFERENCE) if movies else None
        movie = _preferred(movies, MOVIE_PREFERENCE) if movies else None
        for p in same:
            groups[p] = Group(main=p, kind="live", movie=movie) if p == live_photo else Group(main=p, kind="photo")
        if movie:
            movies.remove(movie)
    for movies in videos.values():
        for p in movies:
            groups[p] = Group(main=p, kind="video")

    by_name = {(os.path.dirname(p), os.path.basename(p).lower()): g for p, g in groups.items()}
    by_stem: dict[tuple[str, str], Group] = {}
    for p, g in sorted(groups.items()):
        if g.kind != "video":
            by_stem.setdefault((os.path.dirname(p), os.path.splitext(os.path.basename(p))[0].lower()), g)
    for side in sorted(sidecars):
        folder, name = os.path.split(side)
        stem = os.path.splitext(name)[0].lower()
        owner = by_name.get((folder, stem)) or by_stem.get((folder, stem))
        if owner:
            owner.sidecars.append(side)
    return sorted(groups.values(), key=lambda g: g.main)
