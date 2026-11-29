# SPDX-License-Identifier: AGPL-3.0-or-later
"""Serves homepix for the browser tests: the real app, gatekeeper, indexer and helper supervisor, with a fake
Tailscale helper and no tray or browser window (CI has no desktop). `run_app` itself is covered by
packages/core's tests.

E2E_MODE=small (default): a synthetic library (with a hidden folder) is made afresh in tests/e2e-library/
(git-ignored; the last run's copy is deleted first, since the test runner stops this server without letting it
clean up; not in a hidden cache folder, since HomePix never adds a folder inside a hidden one), and indexed
before serving; what it holds is written to E2E_INFO as JSON.
E2E_MODE=250k: the 250,000-photo speed fixture, built once into E2E_FIXTURE_DIR, by default a cache folder on
disk: its 500,000 thumbnail links would use up a memory-backed /tmp's entries (that happened once).
"""

import json
import os
import shutil
import sys
from pathlib import Path

import uvicorn
from platformdirs import user_cache_dir

sys.path.insert(0, str(Path(__file__).parent))
from home_core.helper import Helper  # noqa: E402
from home_core.launch import LaunchContext  # noqa: E402
from home_core.places import Places  # noqa: E402
from homepix_server.__main__ import WEB_DIR  # noqa: E402
from homepix_server.app import create_app  # noqa: E402
from homepix_server.db import Index  # noqa: E402
from homepix_server.indexer import Indexer  # noqa: E402


def _photolike(path, seed):
    """E2E_PHOTOLIKE=1: the big photos weigh like a camera's JPEG (fine detail), to measure a slow link."""
    import numpy as np
    from PIL import Image

    keep = Image.open(path).getexif()
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[0:3024, 0:4032]
    base = np.stack([(x / 16 + seed * 40) % 255, (y / 12) % 255, ((x + y) / 20) % 255], -1)
    img = (base * 0.7 + rng.normal(0, 10, (3024, 4032, 3)) + 40).clip(0, 255).astype(np.uint8)
    Image.fromarray(img).save(path, quality=90, exif=keep)


PORT = int(os.environ.get("E2E_PORT", "47290"))
MODE = os.environ.get("E2E_MODE", "small")
FAKE = Path(__file__).resolve().parents[4] / "packages" / "core" / "tests" / "fake_helper.py"
NEEDS_LOGIN = json.dumps({"type": "needs-login", "url": "https://login.tailscale.com/a/e2e"})

if MODE == "250k":
    import fixture_250k

    root = Path(os.environ.get("E2E_FIXTURE_DIR") or Path(user_cache_dir("homepix-dev")) / "speed-fixture")
    fixture_250k.build(root)
    os.environ["HOME_DATA_DIR"] = str(root)
else:
    small = Path(__file__).parent / "e2e-library"
    shutil.rmtree(small, ignore_errors=True)
    small.mkdir(parents=True)
    os.environ.setdefault("HOME_DATA_DIR", str(small))

# its own Trash, in its data folder: a test's Delete never reaches the owner's Trash
os.environ["XDG_DATA_HOME"] = str(Path(os.environ["HOME_DATA_DIR"]) / "share")

helper = Helper([sys.executable, str(FAKE), "emit:" + NEEDS_LOGIN, "wait"], {}, app_name="homepix")
ctx = LaunchContext(places=Places("homepix"), helper=helper, secret="e2e-secret", port=PORT, tailnet_host=lambda: None)
index = Index(ctx.places.data_dir / "index.db")
indexer = Indexer(index, ctx.places.data_dir / "thumbs")

if MODE == "small":
    import datetime as dt
    import random

    from synthetic import make_library, write_photo

    library = Path(os.environ["HOME_DATA_DIR"]) / "Pictures"
    info = make_library(library, 150, seed=21)
    big_rng = random.Random(99)
    # an hour ahead: newest of all (videos are dated by file time), together, on the first screen; the clock
    # read once, so they're always a second apart and in order (BIG_0 first)
    start = dt.datetime.now().replace(microsecond=0) + dt.timedelta(hours=1)
    for i in range(6):  # camera-sized photos, for the viewer's speed
        when = start - dt.timedelta(seconds=i)
        write_photo(library / "Big" / f"BIG_{i}.jpg", when, big_rng, size=(4032, 3024))
        if os.environ.get("E2E_PHOTOLIKE"):  # weigh like a camera's JPEG (fine detail), for speed on a slow link
            _photolike(library / "Big" / f"BIG_{i}.jpg", i)
    indexer.add_folder(library)
    indexer.run_pass()
    ids = {index.item(i).rel_path: (i, index.item(i).kind) for m, _ in index.months() for i in index.month_items(m).ids}
    if out := os.environ.get("E2E_INFO"):
        Path(out).write_text(
            json.dumps(
                {
                    "items": info.items + 6,
                    "hidden": [p.name for p in info.hidden],
                    "months": index.months(),
                    "big": [ids[f"Big/BIG_{i}.jpg"][0] for i in range(6)],
                    "videos": [i for i, k in ids.values() if k == "video"],
                    "library": str(library),
                    "trash": str(Path(os.environ["XDG_DATA_HOME"]) / "Trash" / "files"),
                }
            )
        )

app = create_app(ctx, WEB_DIR, index=index, indexer=indexer, thumbs_dir=indexer.thumbs_dir, run_indexer=True)
helper.start()
try:
    uvicorn.run(app, host="127.0.0.1", port=PORT, log_level="warning")  # returns when stopped (SIGTERM, Ctrl+C)
finally:
    helper.stop()
