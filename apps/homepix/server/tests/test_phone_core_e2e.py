# SPDX-License-Identifier: AGPL-3.0-or-later
# The phone app's Go core against the real homepix (part 2, Task 8): pairing with a code from Use on your phone,
# sending photos, the page through the core's forwarder (a POST passes the Origin check), and Share's fetch.
# Tailscale is stood in for by a transport adding the helper's headers (apps/homepix/phone/core/e2e_test.go).
import datetime as dt
import json
import os
import random
import shutil
import socket
import subprocess
import threading
import time
from pathlib import Path

import pytest
import uvicorn
from synthetic import write_photo
from test_api_timeline import TAILNET, StubHelper

from home_core.helper import HelperStatus
from home_core.launch import LaunchContext
from home_core.places import Places
from homepix_server import phones
from homepix_server.__main__ import WEB_DIR
from homepix_server.app import create_app
from homepix_server.db import Index
from homepix_server.indexer import Indexer

CORE = Path(__file__).resolve().parents[2] / "phone" / "core"
pytestmark = pytest.mark.skipif(
    shutil.which("go") is None and not os.environ.get("CI"), reason="needs Go"
)  # (CI has it)


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def test_the_core_pairs_sends_shows_the_page_and_shares(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME_DATA_DIR", str(tmp_path / "appdata"))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))
    lib = tmp_path / "Pictures"
    lib.mkdir()
    write_photo(lib / "old.jpg", dt.datetime(2023, 1, 1, 9, 0), random.Random(1), size=(320, 240))
    index = Index(tmp_path / "data" / "index.db")
    indexer = Indexer(index, tmp_path / "data" / "thumbs")
    indexer.add_folder(lib)
    indexer.run_pass()
    with index.lock:
        item_id = index.db.execute("SELECT id FROM items LIMIT 1").fetchone()[0]

    port = free_port()
    ctx = LaunchContext(
        places=Places("homepix"), helper=StubHelper(HelperStatus("ready", url=f"https://{TAILNET}")),
        secret="s", port=port, tailnet_host=lambda: TAILNET,
    )  # fmt: skip
    page = (WEB_DIR / "index.html").is_file()  # (built: the page itself is loaded through the core too)
    app = create_app(ctx, WEB_DIR if page else None, index=index, indexer=indexer, thumbs_dir=indexer.thumbs_dir)
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    threading.Thread(target=server.run, daemon=True).start()
    while not server.started:
        time.sleep(0.05)
    try:
        import httpx

        owner = {"Host": f"localhost:{port}"}
        code = httpx.get(f"http://127.0.0.1:{port}/api/phone/pair-code", headers=owner).json()["code"]
        shots = []
        for i in range(2):
            shot = tmp_path / "camera" / f"IMG_{i}.jpg"
            shot.parent.mkdir(exist_ok=True)
            write_photo(shot, dt.datetime(2024, 5, 1, 10, i), random.Random(10 + i), size=(320, 240))
            shots.append(str(shot))
        env = os.environ | {
            "E2E_PORT": str(port), "E2E_HOST": TAILNET, "E2E_SECRET": "s", "E2E_ITEM": str(item_id),
            "E2E_QR": phones.pair_link(TAILNET, code), "E2E_PHOTOS": json.dumps(shots),
            "E2E_PAGE": "1" if page else "0",
        }  # fmt: skip
        run = subprocess.run(
            ["go", "test", "-tags", "homepix_e2e", "-run", "TestAgainstHomepix", "-count=1", "."],
            cwd=CORE, env=env, capture_output=True, text=True, timeout=600,
        )  # fmt: skip
        assert run.returncode == 0, run.stdout + run.stderr
    finally:
        server.should_exit = True

    phone = index.newest_phone()
    assert phone is not None and phone.name == "pixel"
    arrived = phones.folder(Places("homepix").data_dir, phone.id) / "Camera"
    assert sorted(p.name for p in arrived.iterdir()) == ["IMG_0.jpg", "IMG_1.jpg"]
