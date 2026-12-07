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
import zlib
from pathlib import Path

import numpy as np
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
from homepix_server.people.reader import FaceReader  # noqa: E402
from homepix_server.search.engine import Search  # noqa: E402
from homepix_server.search.reader import Reader  # noqa: E402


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


# Search, without the real model (CI hasn't its files): a phrase's reading is one number set, chosen by the
# phrase; a photo's is random, a little like nothing in particular. Two photos are planted as "boat".
def _slot(text: str) -> int:
    return zlib.crc32(text.encode()) % 512


class NoFaces:
    """The face finder for synthetic photos: no faces (no model downloads in tests)."""

    def find(self, img, path):
        return []


class FakeText:
    def phrase(self, text):
        v = np.zeros(512, np.float32)
        v[_slot(text)] = 1
        return v


class FakeImage:
    def embed(self, img):
        rng = np.random.default_rng(zlib.crc32(img.tobytes()[:4096]))
        v = rng.standard_normal(512).astype(np.float32) * 0.03
        v[_slot("boat")] = rng.uniform(-0.01, 0.01)
        return v


def _seed_search(index: Index) -> dict:
    """Ann Lee in three photos, two photos of a "boat" (one of them with Ann); every other photo read."""
    from homepix_server.db import FaceRow

    cands = [c for c in index.search_candidates([], "kind = 'photo'", []) if c.taken_source == "exif"]
    ann = index.person_id("Ann Lee")

    def face_print(n: int, k: int) -> bytes:  # someone's own direction (n), a little different each time (k)
        v = np.zeros(128, np.float32)
        v[n], v[40 + k] = 1, 0.05
        return (v / np.linalg.norm(v)).astype(np.float16).tobytes()

    # Ann Lee named by hand; three look-alikes of someone not named yet, to ask about on Who is this?
    index.add_faces([
        FaceRow(c.fingerprint, 0.3, 0.3, 0.3, 0.3, 0.99, face_print(1, k), ann, 1, 0, None, 120.0)
        for k, c in enumerate(cands[2:5])
    ])  # fmt: skip
    index.add_faces([
        FaceRow(c.fingerprint, 0.3, 0.3, 0.3, 0.3, 0.99, face_print(2, k), None, 0, 0, None, 120.0)
        for k, c in enumerate(cands[10:13])
    ])  # fmt: skip
    boats = {cands[2].fingerprint, cands[8].fingerprint}
    shots = {cands[14].fingerprint, cands[15].fingerprint}  # (Declutter: plainly screenshots)
    rng = np.random.default_rng(5)
    pairs = []
    for c in index.search_candidates([], "1", []):
        v = rng.standard_normal(512).astype(np.float32) * 0.03
        v[_slot("boat")] = 0.5 if c.fingerprint in boats else rng.uniform(-0.01, 0.01)
        if c.fingerprint in shots:
            v[_slot("a screenshot of a chat")] = 0.5
        pairs.append((c.fingerprint, v.astype(np.float16).tobytes()))
    index.put_vectors(pairs)
    day = cands[3].taken[:10]
    return {
        "person": "Ann Lee",
        "ann": [c.id for c in cands[2:5]],
        "boats": [cands[2].id, cands[8].id],
        "ann_boat": cands[2].id,
        "day": day,
        "on_day": [c.id for c in index.search_candidates([], "substr(taken, 1, 10) = ?", [day])],
        "unnamed": [c.id for c in cands[10:13]],
        "clutter": [c.id for c in cands[14:16]],
    }


def _plant_duplicates(index: Index, indexer: Indexer, library: Path, avoid: set[int]) -> dict:
    """Two groups of duplicates: a photo copied as it is into Copies/, and a photo with a smaller copy in Small/
    that has a location it lacks (marked as looking the same: the hash and reading the reader would find)."""
    import datetime as dt
    import random

    from synthetic import write_photo

    cands = [c for c in index.search_candidates([], "kind = 'photo'", []) if c.taken_source == "exif"]
    rel = {c.id: index.item(c.id).rel_path for c in cands[20:]}
    exact, near = [c for c in cands[20:] if c.id not in avoid and rel[c.id].lower().endswith(".jpg")][:2]
    copy = library / "Copies" / Path(rel[exact.id]).name
    copy.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(library / rel[exact.id], copy)
    small = library / "Small" / Path(rel[near.id]).name
    write_photo(small, dt.datetime.fromisoformat(near.taken), random.Random(7), size=(80, 60), gps=(51.5, -0.12))
    indexer.run_pass()
    lid = index.libraries()[0].id
    extra = index.item_at(lid, f"Small/{small.name}")
    index.put_phashes([(near.fingerprint, 77), (extra.fingerprint, 77)])
    v = (np.ones(512, np.float32) / np.sqrt(512)).astype(np.float16).tobytes()
    index.put_vectors([(near.fingerprint, v), (extra.fingerprint, v)])
    return {
        "exact": [exact.id, index.item_at(lid, f"Copies/{copy.name}").id],
        "near": [near.id, extra.id],
        "small": small.name,
        "copy": f"Copies/{copy.name}",
    }


helper = Helper([sys.executable, str(FAKE), "emit:" + NEEDS_LOGIN, "wait"], {}, app_name="homepix")


class RecordedAutostart:
    """Start with this computer, only remembered (the real one would write the tester's own login entry)."""

    def __init__(self):
        self.on = False

    def enabled(self) -> bool:
        return self.on

    def set(self, on: bool) -> None:  # noqa: A003
        self.on = on


ctx = LaunchContext(
    places=Places("homepix"),
    helper=helper,
    secret="e2e-secret",
    port=PORT,
    tailnet_host=lambda: None,
    quit=lambda: print("e2e: Quit asked (ignored, the server keeps running)", flush=True),
    autostart=RecordedAutostart(),
)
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
    search_info = _seed_search(index)
    used = {*search_info["ann"], *search_info["boats"], *search_info["unnamed"], *search_info["on_day"]}
    used |= set(search_info["clutter"])
    dups_info = _plant_duplicates(index, indexer, library, used)
    ids = {index.item(i).rel_path: (i, index.item(i).kind) for m, _ in index.months() for i in index.month_items(m).ids}
    if out := os.environ.get("E2E_INFO"):
        Path(out).write_text(
            json.dumps(
                {
                    "items": info.items + 6 + 2,
                    "hidden": [p.name for p in info.hidden],
                    "months": index.months(),
                    "big": [ids[f"Big/BIG_{i}.jpg"][0] for i in range(6)],
                    "videos": [i for i, k in ids.values() if k == "video"],
                    "library": str(library),
                    "trash": str(Path(os.environ["XDG_DATA_HOME"]) / "Trash" / "files"),
                    "search": search_info,
                    "dups": dups_info,
                }
            )
        )

app = create_app(
    ctx, WEB_DIR, index=index, indexer=indexer, thumbs_dir=indexer.thumbs_dir, run_indexer=True,
    search=Search(index, FakeText), reader=Reader(index, indexer.thumbs_dir, FakeImage),
    faces=FaceReader(index, NoFaces),
)  # fmt: skip
helper.start()
try:
    uvicorn.run(app, host="127.0.0.1", port=PORT, log_level="warning")  # returns when stopped (SIGTERM, Ctrl+C)
finally:
    helper.stop()
