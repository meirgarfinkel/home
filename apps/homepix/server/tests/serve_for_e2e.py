# SPDX-License-Identifier: AGPL-3.0-or-later
"""Serves homepix for the browser tests: the real app, gatekeeper, indexer and helper supervisor, with a fake
Tailscale helper and no tray or browser window (CI has no desktop). `run_app` itself is covered by
packages/core's tests.

E2E_MODE=small (default): a synthetic library (with a hidden folder) is made and indexed before serving;
what it holds is written to E2E_INFO as JSON. E2E_MODE=250k: the 250,000-photo speed fixture, built once
into E2E_FIXTURE_DIR.
"""

import json
import os
import sys
import tempfile
from pathlib import Path

import uvicorn

sys.path.insert(0, str(Path(__file__).parent))
from home_core.helper import Helper  # noqa: E402
from home_core.launch import LaunchContext  # noqa: E402
from home_core.places import Places  # noqa: E402
from homepix_server.__main__ import WEB_DIR  # noqa: E402
from homepix_server.app import create_app  # noqa: E402
from homepix_server.db import Index  # noqa: E402
from homepix_server.indexer import Indexer  # noqa: E402

PORT = int(os.environ.get("E2E_PORT", "47290"))
MODE = os.environ.get("E2E_MODE", "small")
FAKE = Path(__file__).resolve().parents[4] / "packages" / "core" / "tests" / "fake_helper.py"
NEEDS_LOGIN = json.dumps({"type": "needs-login", "url": "https://login.tailscale.com/a/e2e"})

if MODE == "250k":
    import fixture_250k

    root = Path(os.environ.get("E2E_FIXTURE_DIR", Path(tempfile.gettempdir()) / "homepix-speed-fixture"))
    fixture_250k.build(root)
    os.environ["HOME_DATA_DIR"] = str(root)
else:
    os.environ.setdefault("HOME_DATA_DIR", tempfile.mkdtemp(prefix="homepix-e2e-"))

helper = Helper([sys.executable, str(FAKE), "emit:" + NEEDS_LOGIN, "wait"], {}, app_name="homepix")
ctx = LaunchContext(places=Places("homepix"), helper=helper, secret="e2e-secret", port=PORT, tailnet_host=lambda: None)
index = Index(ctx.places.data_dir / "index.db")
indexer = Indexer(index, ctx.places.data_dir / "thumbs")

if MODE == "small":
    from synthetic import make_library

    library = Path(os.environ["HOME_DATA_DIR"]) / "Pictures"
    info = make_library(library, 150, seed=21)
    indexer.add_folder(library)
    indexer.run_pass()
    if out := os.environ.get("E2E_INFO"):
        Path(out).write_text(
            json.dumps({"items": info.items, "hidden": [p.name for p in info.hidden], "months": index.months()})
        )

app = create_app(ctx, WEB_DIR, index=index, indexer=indexer, thumbs_dir=indexer.thumbs_dir, run_indexer=True)
helper.start()
try:
    uvicorn.run(app, host="127.0.0.1", port=PORT, log_level="warning")
finally:
    helper.stop()
