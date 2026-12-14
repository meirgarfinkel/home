# SPDX-License-Identifier: AGPL-3.0-or-later
"""Download go2rtc's pinned build (homeview_server/go2rtc.json), checked against its sha256, as one file
`go2rtc` (`go2rtc.exe` on Windows) in DIR.

    uv run python apps/homeview/server/tools/fetch_go2rtc.py [--platform P] [--into DIR]

DIR defaults to ~/.cache/homeview-dev/go2rtc/<platform>/, where the app looks when run from source; the packaging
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

from homeview_server import go2rtc

URL = "https://github.com/AlexxIT/go2rtc/releases/download/{tag}/{file}"


def _download(url: str, dest: Path) -> str:
    h = hashlib.sha256()
    size = 0
    with urllib.request.urlopen(url, timeout=60) as r, open(dest, "wb") as f:
        expected = int(r.headers.get("Content-Length") or 0)
        while block := r.read(1 << 20):
            h.update(block)
            f.write(block)
            size += len(block)
    if expected and size != expected:
        return f"(cut short: {size} of {expected} bytes)"
    return h.hexdigest()


def _fetch(url: str, dest: Path, sha256: str, tries: int = 3) -> None:
    """The file, checked; a download cut short or changed on the way is tried again (it happens)."""
    for attempt in range(1, tries + 1):
        got = _download(url, dest)
        if got == sha256:
            return
        print(f"{dest.name}: sha256 {got}, expected {sha256} (try {attempt} of {tries})", file=sys.stderr, flush=True)
    raise SystemExit(f"{dest.name} didn't download intact")


def _member(archive: Path) -> bytes:
    """The archive's one program (named for its platform inside, e.g. go2rtc_windows_amd64.exe)."""
    if archive.name.endswith(".zip"):
        with zipfile.ZipFile(archive) as z:
            names = [n for n in z.namelist() if Path(n).name.startswith("go2rtc") and not n.endswith("/")]
            return z.read(names[0])
    with tarfile.open(archive) as t:
        member = next(m for m in t.getmembers() if m.isfile() and Path(m.name).name.startswith("go2rtc"))
        return t.extractfile(member).read()


def main(argv: list[str]) -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--platform", default=go2rtc.platform_name())
    p.add_argument("--into", type=Path)
    a = p.parse_args(argv)
    spec = json.loads(go2rtc.SPEC.read_text(encoding="utf-8"))
    build = spec["builds"][a.platform]
    exe = "go2rtc.exe" if a.platform.startswith("win") else "go2rtc"
    into = a.into or Path.home() / ".cache" / "homeview-dev" / "go2rtc" / a.platform
    with tempfile.TemporaryDirectory() as tmp:
        got_file = Path(tmp) / build["file"]
        print(f"{a.platform}: {build['file']}", flush=True)
        _fetch(URL.format(tag=spec["tag"], file=build["file"]), got_file, build["sha256"])
        into.mkdir(parents=True, exist_ok=True)
        target = into / exe
        if build["file"].endswith((".zip", ".tar.gz")):
            target.write_bytes(_member(got_file))
        else:
            shutil.copyfile(got_file, target)
        target.chmod(0o755)
    print(target)


if __name__ == "__main__":
    main(sys.argv[1:])
