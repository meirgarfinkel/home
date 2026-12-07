# SPDX-License-Identifier: AGPL-3.0-or-later
"""Planning Move all (the duplicates design): before its extras go, each kept copy takes what only they have, then
every extra goes to the Trash, all in one change that one Undo takes back. Ported from the old homepix's
plan_fill and plan_details (core/duplicates.py, core/fileops.py), without turning or shifting.

What a kept copy takes (near copies only: copies with the same bytes hold the same details):
- the date taken, when it has no real one, or only a filler at midnight and an extra has a real time;
- the location, the description, when it has none;
- the extras' keywords, added to its own.
Nothing it has is otherwise replaced. A file named by its date (2022_04_01_07_32_31.jpg) that takes a new date is
renamed to it (and moved to the new year's folder, if it was in its old year's), so the two never disagree.

The preview is worked out first and shown; Move all then runs exactly what was previewed, or nothing if anything
in it has changed since (check: a new preview instead)."""

import datetime as dt
import hashlib
import json
import os
from dataclasses import dataclass, field

from .. import fileops
from ..db import Index
from ..media import dates, metadata
from ..media.exiftool import available as exiftool_available
from .find import NOT_REAL, Group

WHAT = ("date", "location", "description", "keywords")  # in the order a line names them


@dataclass
class Preview:
    groups: int
    files: int  # extras moving to the Trash (a Live Photo's clip and sidecars go with theirs)
    details: list[dict] = field(default_factory=list)  # {"keeper": rel path, "text": "Date from IMG_2.jpg"}
    renamed: list[dict] = field(default_factory=list)  # {"from": rel path, "to": rel path}
    exiftool: bool = True
    token: str = ""
    steps: list[dict] = field(default_factory=list)

    def shown(self) -> dict:
        return {k: getattr(self, k) for k in ("groups", "files", "details", "renamed", "exiftool", "token")}


class Stale(Exception):
    """The duplicates changed since the preview: here's the new one."""

    def __init__(self, preview: Preview):
        super().__init__("The duplicates changed since you looked: here they are again.")
        self.preview = preview


def summary(files: int) -> str:
    return f"Moved {files:,} duplicate{'' if files == 1 else 's'} to the Trash"


def _shown_date(index: Index, places, path: str) -> tuple[dt.datetime | None, bool]:
    """(the date the library shows for this file, whether it's a real one)."""
    a = places.where(path)
    if a is None:
        return None, False
    with index.lock:
        r = index.db.execute(
            "SELECT taken, taken_source FROM items WHERE library_id = ? AND rel_path = ?", a
        ).fetchone()
    if r is None or r[0] is None:
        return None, False
    return dt.datetime.fromisoformat(r[0]), r[1] not in NOT_REAL


def _midnight(d: dt.datetime | None) -> bool:
    return d is not None and d.time() == dt.time()  # (a filler: the day may be right, the time isn't known)


def _year_folder(path: str, when: dt.datetime) -> str:
    """Where a file named by its date goes: its folder, or, if that's its year's folder (2022/2022_04_01_...), the
    new year's folder beside it."""
    folder = os.path.dirname(path)
    year = os.path.basename(path)[:4]
    if os.path.basename(folder) == year and str(when.year) != year:
        return os.path.join(os.path.dirname(folder), str(when.year))
    return folder


def plan_details(index: Index, paths: list[str], edit: metadata.Edit) -> list[dict]:
    """Steps that write edit into each file (a Live Photo's clip too, for a date, so they stay together): the
    renames first, each write following its file."""
    places = fileops.Places(index)
    paths = fileops.with_companions(index, paths) if edit.touches_date() else [os.path.abspath(p) for p in paths]
    found = {}
    for i in range(0, len(paths), 200):
        found.update(metadata.read(paths[i : i + 200]))
    steps = []
    for p in paths:
        d = found.get(p)
        if d is None:
            continue
        shown, real = _shown_date(index, places, p)
        try:
            new = metadata.changes(p, d, edit, shown if real else None)
        except metadata.CantChange:
            continue
        if new:
            steps.append({"action": "meta", "src": p, "dst": p, "before": {"old": metadata.values_before(d, new),
                                                                          "new": new}})  # fmt: skip
    renames = []
    if edit.date is not None:
        for s in steps:
            stem, ext = os.path.splitext(os.path.basename(s["src"]))
            if dates.ORGANIZED.match(stem):
                folder = _year_folder(s["src"], edit.date)
                renames.append((s["src"], os.path.join(folder, edit.date.strftime(dates.FORMAT) + ext)))
    return fileops.with_sidecars(fileops.plan_moves(renames)) + steps


def _line(got: dict[str, str]) -> str:
    """{what: from which file} -> "Date and location from IMG_2.jpg; keywords from IMG_3.jpg"."""
    by_file: dict[str, list[str]] = {}
    for what in WHAT:
        if what in got:
            by_file.setdefault(got[what], []).append(what)
    parts = []
    for name, whats in by_file.items():
        said = whats[0] if len(whats) == 1 else f"{', '.join(whats[:-1])} and {whats[-1]}"
        parts.append(f"{said} from {name}")
    text = "; ".join(parts)
    return text[:1].upper() + text[1:]


def fill(index: Index, groups: list[Group]) -> tuple[list[dict], list[dict], dict[str, dt.datetime]]:
    """Steps that give each kept copy what only its extras have, a line for each ([{"keeper", "text"}]), and the
    date each kept copy takes ({group key: date})."""
    near = [g for g in groups if g.how == "near" and g.keeper.kind in ("photo", "live")]
    if not near or not exiftool_available():
        return [], [], {}
    places = fileops.Places(index)
    paths = [c.path for g in near for c in g.copies]
    found = {}
    for i in range(0, len(paths), 200):
        found.update(metadata.read(paths[i : i + 200]))
    steps, lines, taken = [], [], {}
    for g in near:
        keep = found.get(os.path.abspath(g.keeper.path))
        if keep is None:
            continue
        edit, got = metadata.Edit(), {}
        date, real = _shown_date(index, places, g.keeper.path)
        words = {w.casefold() for w in keep.keywords}
        for c in g.extras:
            d = found.get(os.path.abspath(c.path))
            if d is None:
                continue
            name = os.path.basename(c.rel_path)
            theirs, their_real = _shown_date(index, places, c.path)
            if their_real and edit.date is None and (not real or (_midnight(date) and not _midnight(theirs))):
                edit.date, got["date"] = theirs, name
            if d.gps and not keep.gps and edit.gps is None:
                edit.gps, got["location"] = d.gps, name
            if d.description and not keep.description and edit.description is None:
                edit.description, got["description"] = d.description, name
            new = [w for w in d.keywords if w.casefold() not in words]
            if new:
                edit.add_keywords += tuple(new)
                words |= {w.casefold() for w in new}
                got.setdefault("keywords", name)
        if not got:
            continue
        more = plan_details(index, [g.keeper.path], edit)
        if more:
            steps += more
            lines.append({"keeper": g.keeper.rel_path, "text": _line(got)})
            if edit.date is not None:
                taken[g.key] = edit.date
    return steps, lines, taken


def _tidy(path: str) -> bool:
    """Named by its date in its year's folder (2023/2023_10_12_03_28_39.jpg), as tidying leaves a photo."""
    stem = os.path.splitext(os.path.basename(path))[0]
    return bool(dates.ORGANIZED.match(stem)) and os.path.basename(os.path.dirname(path)) == stem[:4]


def tidy(index: Index, groups: list[Group], taken: dict[str, dt.datetime], renamed: set[str]) -> list[dict]:
    """A kept copy outside the year folders whose extra is tidy takes the extra's place: named by its own date
    (the one it takes, else its own real one, else the extra's name), with its own extension, in that year's
    folder beside the extra's. Not one that filling already renames."""
    places = fileops.Places(index)
    pairs, freed = [], []
    for g in groups:
        k = g.keeper
        if _tidy(k.path) or os.path.abspath(k.path) in renamed:
            continue
        extra = next((c for c in g.extras if _tidy(c.path)), None)
        if extra is None:
            continue
        when = taken.get(g.key)
        if when is None:
            shown, real = _shown_date(index, places, k.path)
            when = shown if real else None
        ext = os.path.splitext(k.path)[1]
        if when is None:
            dst = os.path.join(os.path.dirname(extra.path), os.path.splitext(os.path.basename(extra.path))[0] + ext)
        else:
            dst = os.path.join(_year_folder(extra.path, when), when.strftime(dates.FORMAT) + ext)
        pairs.append((k.path, dst))
        freed += [c.path for c in g.extras]
    return fileops.with_sidecars(fileops.plan_moves(pairs, freed=freed))


def _rel(index: Index, places, path: str) -> str:
    a = places.where(path)
    return a[1] if a else os.path.basename(path)


def _token(groups: list[Group], steps: list[dict]) -> str:
    """What the preview is of: its groups, its steps, and each file in them as it is now."""
    files = sorted({p for s in steps for p in (s["src"], s["dst"]) if p} | {c.path for g in groups for c in g.copies})
    seen = []
    for p in files:
        try:
            st = os.stat(p)
            seen.append([p, st.st_size, st.st_mtime_ns])
        except OSError:
            seen.append([p, None, None])
    what = {
        "groups": [[g.key, g.keeper.id] for g in groups],
        "steps": [[s["action"], s["src"], s["dst"]] for s in steps],
        "files": seen,
    }
    return hashlib.sha1(json.dumps(what, sort_keys=True).encode()).hexdigest()


def _stem(path: str) -> tuple[str, str]:
    return os.path.dirname(os.path.abspath(path)), os.path.splitext(os.path.basename(path))[0].casefold()


def _leaving(index: Index, groups: list[Group], extras: list[str]) -> list[str]:
    """The extras and their Live Photo clips, but not a clip that also belongs to a kept copy: the same photo
    beside it under the same name (IMG_1.HEIC holds the clip, IMG_1.JPG is kept), as the old app's companions."""
    kept = {_stem(g.keeper.path) for g in groups}
    own = {os.path.abspath(p) for p in extras}
    return [p for p in fileops.with_companions(index, extras) if p in own or _stem(p) not in kept]


def preview(index: Index, groups: list[Group]) -> Preview:
    """What Move all would do now (skipped groups left out)."""
    groups = [g for g in groups if not g.skipped]
    fill_steps, lines, taken = fill(index, groups)
    renames = {s["src"] for s in fill_steps if s["action"] == "move"}
    # (the kept copies move first: a details write follows its file to the new name)
    moves = tidy(index, groups, taken, renames) + [s for s in fill_steps if s["action"] == "move"]
    extras = [c.path for g in groups for c in g.extras]
    steps = moves + [s for s in fill_steps if s["action"] != "move"]
    steps += fileops.plan_trash(_leaving(index, groups, extras))
    places = fileops.Places(index)
    renamed = [
        {"from": _rel(index, places, s["src"]), "to": _rel(index, places, s["dst"])}
        for s in moves
        if os.path.splitext(s["src"])[1].lower() not in fileops.SIDECAR_EXTS
    ]
    return Preview(
        groups=len(groups), files=len(extras), details=lines, renamed=renamed, exiftool=exiftool_available(),
        token=_token(groups, steps), steps=steps,
    )  # fmt: skip


def check(index: Index, groups: list[Group], token: str) -> Preview:
    """The preview again, if nothing in it has changed; else Stale, with the new one."""
    now = preview(index, groups)
    if now.token != token:
        raise Stale(now)
    return now
