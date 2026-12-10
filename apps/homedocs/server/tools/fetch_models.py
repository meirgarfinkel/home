# SPDX-License-Identifier: AGPL-3.0-or-later
"""Download candidate models' files into models_dir(), each checked against its sha256 in models.json.

    uv run python apps/homedocs/server/tools/fetch_models.py [KEY ...]         # all candidates when no key
    uv run python apps/homedocs/server/tools/fetch_models.py --pin [KEY ...]   # record the sha256 of what's downloaded

A development tool (the app's own download comes with its first-run flow). Downloads resume from a .part file.
"""

import json
import sys

from homedocs_server import download, models


def main(argv: list[str]) -> None:
    pin = "--pin" in argv
    keys = [a for a in argv if not a.startswith("--")] or list(models.CANDIDATES)
    data = json.loads(models.SPEC_FILE.read_text(encoding="utf-8"))
    for entry in data["candidates"]:
        if entry["key"] not in keys:
            continue
        spec = models.ModelSpec(**entry)
        hub = download.hub_files(spec)
        for name, want in entry["files"].items():
            print(f"{spec.key}: {name}", flush=True)
            size, hub_sha = hub[name]
            path = download.fetch(spec, name, hub_sha or ("" if pin else want), size)
            if pin:  # the Hub's own sha256 where it keeps one (large files), else the whole file's, checked by size
                entry["files"][name] = hub_sha or download.sha256(path)
    if pin:
        models.SPEC_FILE.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except download.DownloadError as e:
        raise SystemExit(str(e)) from None
