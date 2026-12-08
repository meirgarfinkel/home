# SPDX-License-Identifier: AGPL-3.0-or-later
"""Where homepix's own files are: beside the program in a built download (the downloads design), in the repo when
run from source."""

import sys
from pathlib import Path

_SOURCE_APP = Path(__file__).resolve().parents[2]  # apps/homepix


def frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def root() -> Path:
    """The built download's folder (the program's own), or apps/homepix from source."""
    return Path(sys.executable).parent if frozen() else _SOURCE_APP


def web_dir() -> Path:
    """The built web page."""
    return root() / "web" if frozen() else _SOURCE_APP / "web" / "dist"


def exiftool_dir() -> Path | None:
    """The download's own ExifTool (packaging/bundle_exiftool.*), if this is a download that has one."""
    here = root() / "exiftool"
    return here if frozen() and here.is_dir() else None


def give_output_a_place(data_dir: Path) -> None:
    """A built Windows program has no console: sys.stdout and sys.stderr are None, and uvicorn's logging fails on
    them. Then both go to homepix.log in the data folder (started afresh each time)."""
    if sys.stdout is not None and sys.stderr is not None:
        return
    data_dir.mkdir(parents=True, exist_ok=True)
    log = open(data_dir / "homepix.log", "w", encoding="utf-8", buffering=1)  # noqa: SIM115 - open while it runs
    sys.stdout = sys.stdout or log
    sys.stderr = sys.stderr or log
