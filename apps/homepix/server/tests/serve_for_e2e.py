# SPDX-License-Identifier: AGPL-3.0-or-later
"""Serves homepix for the browser tests: the real app, gatekeeper and helper supervisor, with the fake helper
and no tray or browser window (CI has no desktop). `run_app` itself is covered by packages/core's tests."""

import json
import os
import sys
import tempfile
from pathlib import Path

import uvicorn

from home_core.helper import Helper
from home_core.launch import LaunchContext
from home_core.places import Places
from homepix_server.__main__ import WEB_DIR
from homepix_server.app import create_app
from homepix_server.db import Index
from homepix_server.indexer import Indexer

PORT = int(os.environ.get("E2E_PORT", "47290"))
FAKE = Path(__file__).resolve().parents[4] / "packages" / "core" / "tests" / "fake_helper.py"
NEEDS_LOGIN = json.dumps({"type": "needs-login", "url": "https://login.tailscale.com/a/e2e"})

os.environ.setdefault("HOME_DATA_DIR", tempfile.mkdtemp(prefix="homepix-e2e-"))
helper = Helper([sys.executable, str(FAKE), "emit:" + NEEDS_LOGIN, "wait"], {}, app_name="homepix")
ctx = LaunchContext(places=Places("homepix"), helper=helper, secret="e2e-secret", port=PORT, tailnet_host=lambda: None)
index = Index(ctx.places.data_dir / "index.db")
indexer = Indexer(index, ctx.places.data_dir / "thumbs")
app = create_app(ctx, WEB_DIR, index=index, indexer=indexer, thumbs_dir=indexer.thumbs_dir, run_indexer=True)
helper.start()
try:
    uvicorn.run(app, host="127.0.0.1", port=PORT, log_level="warning")
finally:
    helper.stop()
