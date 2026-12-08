# SPDX-License-Identifier: AGPL-3.0-or-later
"""`--self-test`: proves a built download has everything it needs (the downloads design). For the builds' checks
only, never shown to people. It uses a throwaway data folder, never the person's; no browser, no tray, no network
beyond 127.0.0.1 (unless HOMEPIX_SELFTEST_MODELS=1 asks it to download the models and check them too).
The report goes to the console, and to HOMEPIX_SELFTEST_LOG if set (a built Windows program has no console)."""

import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import urllib.request
from collections.abc import Callable
from pathlib import Path

PREFIX = "homepix-selftest-"


def run() -> int:
    """0 and `SELF-TEST OK` when every check passes; 1 and the first failure otherwise."""
    where = os.environ.get("HOMEPIX_SELFTEST_LOG")
    log = open(where, "w", encoding="utf-8") if where else None  # noqa: SIM115 - closed in the finally below

    def say(line: str) -> None:
        for out in (sys.stdout, log):
            if out is not None:
                print(line, file=out, flush=True)

    set_here = "HOME_DATA_DIR" not in os.environ
    folder = tempfile.mkdtemp(prefix=PREFIX) if set_here else None
    if set_here:
        os.environ["HOME_DATA_DIR"] = folder
    try:
        for name, check in _checks():
            try:
                check()
            except Exception as e:  # noqa: BLE001 - every failure is reported, then the test ends
                say(f"SELF-TEST FAILED: {name}: {e}")
                say(traceback.format_exc())
                return 1
            say(f"ok: {name}")
        say("SELF-TEST OK")
        return 0
    finally:
        if log is not None:
            log.close()
        if set_here:
            os.environ.pop("HOME_DATA_DIR", None)
            shutil.rmtree(folder, ignore_errors=True)


def _checks() -> list[tuple[str, Callable[[], None]]]:
    return [
        ("libraries", _libraries),
        ("helper", _helper),
        ("exiftool", _exiftool),
        ("server", _server),
        ("models", _models),
    ]


def _libraries() -> None:
    import cv2  # noqa: F401
    import numpy  # noqa: F401
    import onnxruntime  # noqa: F401
    import pillow_heif  # noqa: F401


def _helper() -> None:
    from home_core.helper import find_helper

    override = os.environ.get("HOME_HELPER_COMMAND")
    found = find_helper()
    if not override and found is None:
        raise RuntimeError("the Tailscale helper isn't there")
    command = [*(json.loads(override) if override else [str(found)]), "--version"]
    flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    done = subprocess.run(command, capture_output=True, timeout=30, creationflags=flags)
    if done.returncode != 0:
        raise RuntimeError(f"`--version` exited {done.returncode}: {done.stderr.decode(errors='replace')[-300:]}")


def _test_photo() -> Path:
    from PIL import Image

    folder = Path(os.environ["HOME_DATA_DIR"])
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "self test.jpg"  # (a space, as people's folders have)
    exif = Image.Exif()
    exif.get_ifd(0x8769)[0x9003] = "2024:05:01 10:00:00"  # DateTimeOriginal
    Image.new("RGB", (64, 48), (200, 120, 40)).save(path, exif=exif)
    return path


def _exiftool() -> None:
    from .media.exiftool import ExifTool

    tool = ExifTool()
    try:
        photo = _test_photo()
        found = tool.read([photo], ["DateTimeOriginal"], options=())
        values = next(iter(found.values()), {})
        if not any(str(v).startswith("2024:05:01") for v in values.values()):
            raise RuntimeError(f"read {values!r}, not the photo's date")
    finally:
        tool.close()


def _server() -> None:
    import uvicorn

    from home_core.helper import Helper
    from home_core.launch import LaunchContext
    from home_core.places import Places

    from . import bundle
    from .app import create_app
    from .db import Index
    from .indexer import Indexer

    if not (bundle.web_dir() / "index.html").is_file():
        raise RuntimeError(f"the web page isn't in {bundle.web_dir()}")
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    places = Places("homepix")
    ctx = LaunchContext(
        places=places, helper=Helper(None, {}, app_name="HomePix"), secret="self-test", port=port,
        tailnet_host=lambda: None,
    )  # fmt: skip
    index = Index(places.data_dir / "index.db")
    indexer = Indexer(index, places.data_dir / "thumbs")
    app = create_app(ctx, bundle.web_dir(), index=index, indexer=indexer, thumbs_dir=indexer.thumbs_dir)
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    try:
        end = time.monotonic() + 20
        while not server.started:
            if time.monotonic() > end or not thread.is_alive():
                raise RuntimeError("the server didn't start")
            time.sleep(0.05)
        base = f"http://localhost:{port}"
        with urllib.request.urlopen(base + "/", timeout=10) as r:
            if r.status != 200 or b'id="root"' not in r.read():
                raise RuntimeError("the page didn't come back")
        with urllib.request.urlopen(base + "/api/health", timeout=10) as r:
            if json.load(r) != {"app": "homepix"}:
                raise RuntimeError("/api/health didn't answer")
    finally:
        server.should_exit = True
        thread.join(timeout=10)
        index.db.close()


def _models() -> None:
    """The search and face models, when they're in the data folder (or HOMEPIX_SELFTEST_MODELS=1 fetches them)."""
    from PIL import Image

    from home_core.places import Places

    from .people.finder import Finder
    from .search.model import MODELS, ImageModel, TextModel

    folder = Places("homepix").data_dir / "models"
    have = all((folder / name).is_file() for name in MODELS)
    if not have and os.environ.get("HOMEPIX_SELFTEST_MODELS") != "1":
        return  # (no models here: nothing to check)
    photo = Image.new("RGB", (256, 256), (90, 140, 200))
    if ImageModel(folder).embed(photo).shape != TextModel(folder).embed("a blue sky").shape:
        raise RuntimeError("a photo's and a phrase's readings differ in size")
    Finder(folder).find(photo, None)
