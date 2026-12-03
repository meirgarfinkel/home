# SPDX-License-Identifier: AGPL-3.0-or-later
"""The old homepix, switched over from (imports design, 13b): what of its settings HomePix carries over. Its
files share the data folder and are only ever read, never written."""

import json
import logging
import os
import sqlite3
from pathlib import Path

from . import drives, imports
from .db import ImportRow, Index
from .incoming import OLD_UNDONE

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


def carry_over_imports(index: Index, settings_json: Path, old_db: Path) -> int:
    """Once: the old app's import rules become imports, paused for the owner to look at and turn on; what it
    already dealt with (its import_seen) is remembered, so nothing it imported, and the owner later deleted,
    comes back (and what it imported and then undone stays unwanted). Both files are only read. Returns how
    many imports were carried over."""
    if index.get_kv("oldapp-imports") is not None or not index.libraries():
        return 0  # (with no library folder yet, Goes into can't be told: waits until there is one)
    try:
        rules = json.loads(settings_json.read_text(encoding="utf-8")).get("import_rules", [])
    except (OSError, ValueError, AttributeError):
        rules = []
    carried: list[tuple[int, str]] = []  # (import id, its old watch folder)
    for rule in rules if isinstance(rules, list) else []:
        row = _old_rule(index, rule)
        if row is not None:
            carried.append((index.save_import(row), os.path.abspath(str(rule.get("watch")))))
    seen = _old_seen(old_db)
    with index.tx() as db:
        for path, size, mtime, sha, state in seen:
            if not sha:
                continue
            mine = next(((i, w) for i, w in carried if path.startswith(w + os.sep)), None)
            db.execute(
                "INSERT OR IGNORE INTO import_seen (import_id, rel_path, size, mtime, sha256, op_id, seen) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    mine[0] if mine else None, os.path.relpath(path, mine[1]).replace(os.sep, "/") if mine else None,
                    size, mtime, sha, OLD_UNDONE if state == "undone" else None, "carried over from the old homepix",
                ),
            )  # fmt: skip
    index.set_kv("oldapp-imports", "done")
    if carried or seen:
        log.info("carried over %d imports and %d dealt-with files from the old homepix", len(carried), len(seen))
    return len(carried)


def _old_rule(index: Index, rule) -> ImportRow | None:
    """One of the old app's rules as an import (paused), or None when its folders aren't there or Goes into
    isn't in the library."""
    if not isinstance(rule, dict) or not rule.get("watch"):
        return None
    watch = Path(str(rule["watch"]))
    if not watch.is_dir():
        return None
    tidy = bool(rule.get("tidy"))
    dest = rule.get("dest") or ""
    if not dest and tidy:
        roots = [drives.locate(lib.drive_id, lib.rel_root) for lib in index.libraries()]
        dest = str(roots[0]) if len(roots) == 1 and roots[0] else ""
    into = imports.place_in_library(index, Path(dest)) if dest and Path(dest).is_dir() else None
    if into is None:
        return None
    ref = drives.identify(watch)
    return ImportRow(
        id=None, name=str(rule.get("name") or ref.label), from_drive=ref.drive_id, from_rel=ref.rel_root,
        from_label=ref.label, into_lib=into[0], into_rel=into[1], tidy=tidy, empty_after=rule.get("after") != "leave",
        ask_first=not rule.get("auto", True), paused=True,
    )  # fmt: skip


def _old_seen(old_db: Path) -> list[tuple]:
    """(path, size, mtime, sha256, the state of the import it was part of) from the old app's homepix.db, opened
    read-only and immutable (nothing is written beside it either); [] when it isn't there or can't be read."""
    if not old_db.is_file():
        return []
    try:
        db = sqlite3.connect(f"file:{old_db}?mode=ro&immutable=1", uri=True)
        try:
            return db.execute(
                "SELECT s.path, s.size, s.mtime, s.sha256, o.state FROM import_seen s LEFT JOIN ops o ON o.id = s.op_id"
            ).fetchall()
        finally:
            db.close()
    except sqlite3.Error:
        return []
