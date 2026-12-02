# SPDX-License-Identifier: AGPL-3.0-or-later
"""The old homepix, switched over from (imports design, 13b): what of its settings HomePix carries over. Its
files share the data folder and are only ever read, never written."""

import json
import logging
from pathlib import Path

from . import drives
from .db import Index

log = logging.getLogger(__name__)


def carry_over_left_out(index: Index, settings_json: Path) -> int:
    """The old app's left-out ("excluded") folders, once per library folder: each that exists and is inside one
    is left out there. A missing or damaged file is no folders. Returns how many folders were left out."""
    todo = [lib for lib in index.libraries() if index.get_kv(f"oldapp-left-out:{lib.id}") is None]
    if not todo:
        return 0
    try:
        excluded = json.loads(settings_json.read_text(encoding="utf-8")).get("excluded", [])
    except (OSError, ValueError, AttributeError):
        excluded = []
    done = 0
    for path in excluded if isinstance(excluded, list) else []:
        p = Path(str(path))
        if not p.is_dir():
            continue
        try:
            ref = drives.identify(p)
        except OSError:
            continue
        for lib in todo:
            if ref.drive_id != lib.drive_id:
                continue
            prefix = lib.rel_root + "/" if lib.rel_root else ""
            inside = ref.rel_root.startswith(prefix) and ref.rel_root != lib.rel_root
            if inside and index.leave_out(lib.id, ref.rel_root[len(prefix) :]) == "left-out":
                done += 1
    for lib in todo:
        index.set_kv(f"oldapp-left-out:{lib.id}", "done")
    if done:
        log.info("carried over %d left-out folders from the old homepix", done)
    return done
