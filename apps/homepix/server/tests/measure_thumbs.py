# SPDX-License-Identifier: AGPL-3.0-or-later
"""WebP or AVIF for thumbnails: bytes and encoding time on synthetic photos (plan Task 8). A tool for
choosing thumbs.FORMAT, not a test; run with `uv run python apps/homepix/server/tests/measure_thumbs.py`."""

import io
import random
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from PIL import Image  # noqa: E402
from synthetic import _picture  # noqa: E402

rng = random.Random(42)
sources = []
for _ in range(200):
    w, h = rng.choice([(4032, 3024), (3024, 4032), (1920, 1080), (2048, 1536)])
    img = _picture(rng, w // 4, h // 4).resize((w, h))  # photo-sized, with soft edges like a real photo
    side = min(img.size)
    left, top = (img.width - side) // 2, (img.height - side) // 2
    sources.append(img.crop((left, top, left + side, top + side)))

print(f"{'format':6} {'size':>5} {'KB avg':>7} {'ms avg':>7}")
for fmt, opts in (("WEBP", {"quality": 75, "method": 4}), ("AVIF", {"quality": 60, "speed": 6})):
    for size in (256, 640):
        kb, ms = [], []
        for src in sources:
            small = src.resize((size, size), Image.LANCZOS)
            buf = io.BytesIO()
            t = time.perf_counter()
            small.save(buf, format=fmt, **opts)
            ms.append((time.perf_counter() - t) * 1000)
            kb.append(len(buf.getvalue()) / 1024)
        print(f"{fmt:6} {size:5} {statistics.mean(kb):7.1f} {statistics.mean(ms):7.2f}")
