# SPDX-License-Identifier: AGPL-3.0-or-later
# Adapted from homepix's core/thumbs.py (GPL-3.0, same author): face pictures.
"""Face pictures: a square around a face, cut once from its photo and kept by fingerprint and box (so a moved
photo keeps them). The timeline's thumbnails are crops of a photo's middle, so a face is cut from the photo
itself."""

import hashlib
from pathlib import Path

from .. import info
from ..db import Index
from ..media.photos import load_photo

SIZE = 160  # face pictures are made (and kept) at this size
FROM = 1600  # ...cut from the photo decoded this big
FORMAT = "webp"


def _square(x, y, w, h, W, H):
    """The square around the face in a W x H picture of the photo, kept inside it (moved, or made smaller, at its
    edges): (left, top, side) in pixels."""
    cx, cy = (x + w / 2) * W, (y + h / 2) * H
    half = min(max(w * W, h * H) * 0.8, W / 2, H / 2)
    return min(max(cx - half, 0), W - 2 * half), min(max(cy - half, 0), H - 2 * half), 2 * half


def path(thumbs_dir: Path, fingerprint: str, box) -> Path:
    tag = hashlib.sha1(",".join(map(str, box)).encode()).hexdigest()[:10]
    return thumbs_dir / "faces" / fingerprint[:2] / f"{fingerprint}-{tag}-{SIZE}.{FORMAT}"


def face_picture(index: Index, thumbs_dir: Path, face_id: int) -> Path | None:
    """The face's picture, made if it isn't yet. None when there's no such face or its photo can't be reached
    (unplugged, gone, can't be decoded)."""
    with index.lock:
        r = index.db.execute("SELECT fingerprint, x, y, w, h FROM faces WHERE id = ?", (face_id,)).fetchone()
        item = (
            index.db.execute(
                "SELECT MIN(id) FROM items WHERE fingerprint = ? AND error IS NULL AND hidden = 0", (r[0],)
            ).fetchone()[0]
            if r
            else None
        )
    if r is None:
        return None
    out = path(thumbs_dir, r[0], r[1:])
    if out.is_file():
        return out
    ref = index.item(item) if item is not None else None
    src = info.resolve(index, ref) if ref is not None else None
    if src is None:
        return None
    try:
        img = load_photo(src, FROM)
        left, top, side = _square(*r[1:], *img.size)
        face = img.crop((int(left), int(top), int(left + side), int(top + side))).resize((SIZE, SIZE))
        out.parent.mkdir(parents=True, exist_ok=True)
        tmp = out.with_suffix(".tmp")
        face.convert("RGB").save(tmp, format=FORMAT.upper(), quality=80)
        tmp.replace(out)
    except (OSError, ValueError, SyntaxError):
        return None
    return out
