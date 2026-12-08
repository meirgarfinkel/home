# SPDX-License-Identifier: AGPL-3.0-or-later
"""Download candidate models' files into models_dir(), each checked against its sha256 in models.json.

    uv run python apps/homedocs/server/tools/fetch_models.py [KEY ...]         # all candidates when no key
    uv run python apps/homedocs/server/tools/fetch_models.py --pin [KEY ...]   # record the sha256 of what's downloaded

A development tool (the app's own download comes with its first-run flow). Downloads resume from a .part file.
"""

import hashlib
import json
import sys
import urllib.request
from pathlib import Path

from homedocs_server import models


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def hub_files(spec: models.ModelSpec) -> dict[str, tuple[int, str | None]]:
    """The repository's files at the pinned revision: name -> (size, sha256 if the Hub keeps one)."""
    url = f"https://huggingface.co/api/models/{spec.repo}/revision/{spec.revision}?blobs=true"
    with urllib.request.urlopen(url, timeout=60) as r:
        data = json.load(r)
    return {s["rfilename"]: (s.get("size"), (s.get("lfs") or {}).get("sha256")) for s in data["siblings"]}


def fetch(spec: models.ModelSpec, name: str, want: str, size: int | None) -> Path:
    """A file of spec's, downloaded whole (size bytes) and, if want is given, matching that sha256."""
    dest = spec.folder / name
    if dest.is_file() and (size is None or dest.stat().st_size == size) and (not want or sha256(dest) == want):
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    have = part.stat().st_size if part.exists() else 0
    url = f"https://huggingface.co/{spec.repo}/resolve/{spec.revision}/{name}"
    req = urllib.request.Request(url, headers={"Range": f"bytes={have}-"} if have else {})
    with urllib.request.urlopen(req, timeout=60) as r, open(part, "ab" if r.status == 206 else "wb") as f:
        while block := r.read(1 << 20):
            f.write(block)
    if size is not None and part.stat().st_size != size:  # the connection ended early: resume next time
        raise SystemExit(f"{spec.key}: {name} stopped at {part.stat().st_size:,} of {size:,} bytes; run again")
    if want and sha256(part) != want:
        part.unlink()
        raise SystemExit(f"{spec.key}: {name} doesn't match its sha256; deleted, run again")
    part.rename(dest)
    return dest


def main(argv: list[str]) -> None:
    pin = "--pin" in argv
    keys = [a for a in argv if not a.startswith("--")] or list(models.CANDIDATES)
    data = json.loads(models.SPEC_FILE.read_text(encoding="utf-8"))
    for entry in data["candidates"]:
        if entry["key"] not in keys:
            continue
        spec = models.ModelSpec(**entry)
        hub = hub_files(spec)
        for name, want in entry["files"].items():
            print(f"{spec.key}: {name}", flush=True)
            size, hub_sha = hub[name]
            path = fetch(spec, name, hub_sha or ("" if pin else want), size)
            if pin:  # the Hub's own sha256 where it keeps one (large files), else the whole file's, checked by size
                entry["files"][name] = hub_sha or sha256(path)
    if pin:
        models.SPEC_FILE.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1:])
