# SPDX-License-Identifier: AGPL-3.0-or-later
"""Organize library (PIX-3.2), ported from the old homepix's organizer: each file named by when it was taken
(2022_04_01_07_32_31.jpg, then _1, _2 ... for others taken in the same second) and kept in its year's folder
(<library>/2022/); a file with no real date goes to <library>/Unsorted/ with its own name. A year folder's own
subfolders are left alone (a file in 2022/Trip/ from 2022 stays there, renamed). The dates are the index's, so
organizing agrees with the timeline. A Live Photo's clip goes with its photo under the same name, and sidecars
follow (fileops.with_sidecars). Nothing is done here: plan() works out the moves, which fileops.run() makes, and
which are undone like any other change."""

import os
from dataclasses import dataclass, field

from . import fileops
from .db import Index
from .incoming import UNSORTED
from .media import dates
from .safefs import path_key

NO_DATE = (None, "file-modified", "placeholder")
EXAMPLES = 10


@dataclass
class Plan:
    steps: list[dict] = field(default_factory=list)
    renamed: int = 0  # renamed where they are (in their year folder already)
    moved: int = 0  # to their year's folder
    unsorted: int = 0  # no real date: to Unsorted
    examples: list[tuple[str, str]] = field(default_factory=list)  # (from, to), library-relative, by date

    @property
    def files(self) -> int:
        return self.renamed + self.moved + self.unsorted


def summary(p: Plan) -> str:
    return f"Organized {p.files} file{'' if p.files == 1 else 's'}"


@dataclass
class _Group:
    """A file and its Live Photo clip: moved and named together."""

    root: str
    srcs: list[str]  # absolute; the photo first
    exts: list[str]  # lower case
    folder: str  # absolute: where they belong
    base: str  # the stem they'd be named by
    why: str  # renamed, moved, unsorted

    def paths(self, stem: str) -> list[str]:
        return [os.path.join(self.folder, stem + e) for e in self.exts]

    def unchanged(self) -> bool:
        return self.srcs == self.paths(self.base)


def _inside(rel_folder: str, top: str) -> bool:
    return rel_folder == top or rel_folder.startswith(top + "/")


def _destination(rel: str, taken: str | None, source: str | None) -> tuple[str, str, str]:
    """(the library-relative folder it belongs in, the stem it'd be named by, why it moves if it does)."""
    rel_folder, name = rel.rpartition("/")[0], rel.rpartition("/")[2]
    stem = os.path.splitext(name)[0]
    if source in NO_DATE or not taken:
        if _inside(rel_folder, UNSORTED):
            return rel_folder, stem, "renamed"
        return UNSORTED, stem, "unsorted"
    year = taken[:4]
    named = f"{year}_{taken[5:7]}_{taken[8:10]}_{taken[11:13]}_{taken[14:16]}_{taken[17:19]}"
    in_place = _inside(rel_folder, year)
    if in_place and dates.ORGANIZED.match(stem) and stem[:19] == named:
        named = stem  # already named so, maybe with its _1: kept
    return (rel_folder if in_place else year), named, ("renamed" if in_place else "moved")


def _numbered_base(stem: str) -> str:
    return stem[:19] if dates.ORGANIZED.match(stem) else stem


def plan(index: Index) -> Plan:
    """What organizing every library folder would do (those whose drive is connected)."""
    places = fileops.Places(index)
    groups: list[_Group] = []
    for lib_id, root in places.roots:
        with index.lock:
            rows = index.db.execute(
                "SELECT rel_path, taken, taken_source, movie_rel_path FROM items "
                "WHERE library_id = ? AND error IS NULL ORDER BY taken, rel_path",
                (lib_id,),
            ).fetchall()
        movies = {r[3] for r in rows if r[3]}
        for rel, taken, source, movie in rows:
            if rel in movies:
                continue
            folder, base, why = _destination(rel, taken, source)
            members = [rel] + ([movie] if movie else [])
            groups.append(
                _Group(
                    root=root,
                    srcs=[os.path.join(root, *m.split("/")) for m in members],
                    exts=[os.path.splitext(m)[1].lower() for m in members],
                    folder=os.path.join(root, *folder.split("/")),
                    base=base,
                    why=why,
                )
            )
    moving = [g for g in groups if not g.unchanged()]
    out = Plan()
    leaving = {path_key(s) for g in moving for s in g.srcs}
    planned: set[str] = set()
    steps = []
    for g in moving:
        n = 0
        while True:
            stem = g.base if n == 0 else f"{_numbered_base(g.base)}_{n}"
            targets = g.paths(stem)
            keys = [path_key(t) for t in targets]
            pairs = zip(keys, targets, strict=True)
            if len(set(keys)) == len(keys) and all(
                k not in planned and (k in leaving or not os.path.lexists(t)) for k, t in pairs
            ):
                break
            n += 1
        planned.update(keys)
        if g.srcs == targets:
            continue  # (its numbered name is the one it has)
        steps += [{"action": "move", "src": s, "dst": t} for s, t in zip(g.srcs, targets, strict=True) if s != t]
        setattr(out, g.why, getattr(out, g.why) + 1)
        if len(out.examples) < EXAMPLES:
            rel = lambda p, r=g.root: os.path.relpath(p, r).replace(os.sep, "/")  # noqa: E731
            out.examples.append((rel(g.srcs[0]), rel(targets[0])))
    out.steps = fileops.with_sidecars(steps)
    return out
