# SPDX-License-Identifier: AGPL-3.0-or-later
"""Download llama.cpp's pinned ready-made build (llama.json) and unpack it, checked against its sha256.

    uv run python apps/homedocs/server/tools/fetch_llama.py [--platform P] [--into DIR]
    uv run python apps/homedocs/server/tools/fetch_llama.py --pin       # record every build's sha256

DIR defaults to ~/.cache/homedocs-dev/llama/<platform>/, where the app looks when run from source; the packaging
passes its own. A development and packaging tool, not part of the app.
"""

import argparse
import hashlib
import json
import shutil
import sys
import tarfile
import tempfile
import urllib.request
import zipfile
from pathlib import Path

from homedocs_server import chat

SPEC = Path(chat.__file__).with_name("llama.json")
URL = "https://github.com/ggml-org/llama.cpp/releases/download/{tag}/{file}"


def _download(url: str, dest: Path) -> str:
    h = hashlib.sha256()
    with urllib.request.urlopen(url) as r, open(dest, "wb") as f:
        while block := r.read(1 << 20):
            h.update(block)
            f.write(block)
    return h.hexdigest()


def _unpack(archive: Path, into: Path) -> None:
    if into.exists():
        shutil.rmtree(into)
    into.mkdir(parents=True)
    if archive.name.endswith(".zip"):
        with zipfile.ZipFile(archive) as z:
            for name in z.namelist():
                if name.startswith("/") or ".." in Path(name).parts:
                    raise SystemExit(f"unsafe path in {archive.name}: {name}")
            z.extractall(into)
    else:
        with tarfile.open(archive) as t:
            t.extractall(into, filter="data")


def main(argv: list[str]) -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--platform", default=chat.platform_name())
    p.add_argument("--into", type=Path)
    p.add_argument("--pin", action="store_true")
    a = p.parse_args(argv)
    spec = json.loads(SPEC.read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory() as tmp:
        if a.pin:
            for name, build in spec["builds"].items():
                print(f"{name}: {build['file']}", flush=True)
                build["sha256"] = _download(URL.format(tag=spec["tag"], file=build["file"]), Path(tmp) / build["file"])
            SPEC.write_text(json.dumps(spec, indent=2) + "\n", encoding="utf-8")
            return
        build = spec["builds"][a.platform]
        archive = Path(tmp) / build["file"]
        print(f"{a.platform}: {build['file']}", flush=True)
        got = _download(URL.format(tag=spec["tag"], file=build["file"]), archive)
        if got != build["sha256"]:
            raise SystemExit(f"{build['file']}: sha256 {got}, expected {build['sha256']}")
        into = a.into or Path.home() / ".cache" / "homedocs-dev" / "llama" / a.platform
        _unpack(archive, into)
        exe = next(into.rglob("llama-server.exe" if a.platform.startswith("win") else "llama-server"), None)
        if exe is None:
            raise SystemExit(f"no llama-server in {build['file']}")
        print(exe)


if __name__ == "__main__":
    main(sys.argv[1:])
