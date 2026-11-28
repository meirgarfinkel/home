# SPDX-License-Identifier: AGPL-3.0-or-later
"""A 250,000-photo homepix for speed tests (ADR 0008): the index and thumbnails are written directly, since
what's measured is the timeline, not indexing. Its library is on a drive that's never plugged in, so the
indexer leaves it alone (offline). 400 generated thumbnails are hard-linked under every fingerprint, so each
photo has its own thumbnail address while the disk holds 400 pictures.

`build(data_root)` makes it once (a marker file says it's done) and returns the homepix data folder.
"""

import datetime as dt
import hashlib
import os
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from synthetic import _picture  # noqa: E402

from homepix_server import thumbs  # noqa: E402
from homepix_server.db import Index, ItemRow  # noqa: E402

COUNT = 250_000
VERSION = "2"  # 2: thumbnails as big and detailed as real photos' (16 KB / 90 KB), not flat gradients
DISTINCT = 400


def _detailed(rng: random.Random):
    """A picture with a real photo's amount of detail, so thumbnails weigh what real ones do."""
    import numpy as np
    from PIL import Image, ImageFilter

    noise = np.random.default_rng(rng.randrange(1 << 30)).integers(0, 256, (640, 640, 3), dtype=np.uint8)
    detail = Image.fromarray(noise).filter(ImageFilter.GaussianBlur(1.0))
    return Image.blend(_picture(rng, 640, 640), detail, 0.5)


def build(data_root: Path, count: int = COUNT) -> Path:
    home = data_root / "homepix"
    marker = home / f".fixture-{VERSION}-{count}"
    if marker.exists():
        return home
    if home.exists():
        import shutil

        shutil.rmtree(home)  # an older fixture: start again
    home.mkdir(parents=True, exist_ok=True)
    rng = random.Random(250)
    index = Index(home / "index.db")
    lib = index.add_library("uuid:homepix-speed-fixture-never-plugged-in", "", "Speed fixture")

    base_dir = home / "fixture-thumbs"
    bases = []
    for b in range(DISTINCT):
        fp = f"{b:040x}"
        if not thumbs.exists(base_dir, fp):
            thumbs.make(_detailed(rng), fp, base_dir)
        bases.append(fp)

    start = dt.datetime(2011, 1, 1)
    span = (dt.datetime(2026, 1, 1) - start).total_seconds()
    batch: list[ItemRow] = []
    for i in range(count):
        # more photos in recent years, as in a real library
        when = start + dt.timedelta(seconds=span * (rng.random() ** 0.6))
        fp = hashlib.sha1(f"fixture-{i}".encode()).hexdigest()
        kind = "video" if rng.random() < 0.05 else ("live" if rng.random() < 0.05 else "photo")
        taken = when.strftime("%Y-%m-%d %H:%M:%S")
        batch.append(
            ItemRow(
                rel_path=f"{when.year}/IMG_{i:06d}.jpg",
                kind=kind,
                size=3_000_000,
                mtime=when.timestamp(),
                fingerprint=fp,
                taken=taken,
                taken_source="exif",
                month=when.year * 100 + when.month,
                duration=rng.uniform(2, 300) if kind == "video" else None,
                width=4032,
                height=3024,
                movie_rel_path=None,
                error=None,
            )  # fmt: skip
        )
        base = bases[i % DISTINCT]
        for size in thumbs.SIZES:
            target = thumbs.path(home / "thumbs", fp, size)
            target.parent.mkdir(parents=True, exist_ok=True)
            if not target.exists():
                os.link(thumbs.path(base_dir, base, size), target)
        if len(batch) == 10_000:
            index.upsert(lib, batch)
            batch = []
    index.upsert(lib, batch)
    marker.write_text("done\n")
    return home


if __name__ == "__main__":
    import time

    t = time.perf_counter()
    home = build(Path(sys.argv[1]))
    print(f"fixture at {home} in {time.perf_counter() - t:.0f} s")
