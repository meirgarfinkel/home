# SPDX-License-Identifier: AGPL-3.0-or-later
"""The duplicates API (the duplicates design): the groups, the copy to keep and Skip for now (remembered, not
changes in the journal), Not duplicates and Move all (changes in the journal, which Undo takes back). Move all
runs exactly what its preview showed, or nothing if anything in it has changed (409, with the new preview). For
everyone the gatekeeper lets in; a POST only from the page itself (the Origin check), as Delete."""

import os

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from .. import fileops
from ..changes import Changes
from ..db import Index
from . import plan
from .find import Finder, Group

WAIT = 60  # seconds a request waits for its change (Move all may be many files)


class Keep(BaseModel):
    key: str
    item: int


class Skip(BaseModel):
    key: str
    skipped: bool


class Apart(BaseModel):
    keys: list[str]


class Trash(BaseModel):
    token: str


def _plural(n: int, word: str) -> str:
    return f"{n:,} {word}{'' if n == 1 else 's'}"


def register(api: FastAPI, index: Index, changes: Changes, finder: Finder) -> None:
    _reading(api, index, finder)
    _choosing(api, index, finder)
    _changing(api, index, changes, finder)


def _group_of(finder: Finder, key: str) -> Group:
    for g in finder.groups():
        if g.key == key:
            return g
    raise HTTPException(404, "No such group.")


def _reading(api: FastAPI, index: Index, finder: Finder) -> None:
    def label_of() -> dict[int, str]:
        libs = index.libraries()
        return {lib.id: f"{lib.label}/" for lib in libs} if len(libs) > 1 else {}

    def group_of(key: str) -> Group:
        return _group_of(finder, key)

    @api.get("/api/duplicates")
    def duplicates() -> dict:
        groups = finder.groups()
        labels = label_of()
        shown = [g for g in groups if not g.skipped]
        return {
            "groups": [
                {
                    "key": g.key, "how": g.how, "skipped": g.skipped, "keep": g.keeper.id,
                    "copies": [
                        {
                            "id": c.id, "fingerprint": c.fingerprint, "kind": c.kind, "width": c.width,
                            "height": c.height, "size": c.size, "path": labels.get(c.library_id, "") + c.rel_path,
                            "taken": c.taken,
                        }
                        for c in g.copies
                    ],
                }
                for g in groups
            ],
            "count": {
                "groups": len(shown),
                "extras": sum(len(g.extras) for g in shown),
                "skipped": len(groups) - len(shown),
            },
            "unchecked": finder.unchecked(),
        }  # fmt: skip

    @api.get("/api/duplicates/{key}/photos")
    def photos(key: str) -> dict:
        g = group_of(key)
        items = index.items_in_order([c.id for c in g.copies])
        return {
            "groups": [{
                "key": key, "title": None, "ids": items.ids, "kinds": items.kinds,
                "durations": {str(k): v for k, v in items.durations.items()},
                "fingerprints": items.fingerprints, "shapes": items.shapes,
            }],
            "total": len(items.ids),
        }  # fmt: skip


def _choosing(api: FastAPI, index: Index, finder: Finder) -> None:
    def group_of(key: str) -> Group:
        return _group_of(finder, key)

    @api.post("/api/duplicates/keep")
    def keep(body: Keep) -> dict:
        g = group_of(body.key)
        if body.item not in [c.id for c in g.copies]:
            raise HTTPException(404, "That copy isn't in this group.")
        index.set_keep(body.key, body.item)
        return {"ok": True}

    @api.post("/api/duplicates/skip")
    def skip(body: Skip) -> dict:
        group_of(body.key)
        index.set_skipped(body.key, body.skipped)
        return {"ok": True}


def _changing(api: FastAPI, index: Index, changes: Changes, finder: Finder) -> None:
    @api.post("/api/duplicates/apart")
    def apart(body: Apart) -> dict:
        def steps() -> list[dict]:
            groups = [g for g in finder.groups() if g.key in set(body.keys)]
            pairs = sorted({
                tuple(sorted((a.fingerprint, b.fingerprint)))
                for g in groups for i, a in enumerate(g.copies) for b in g.copies[i + 1 :]
            })  # fmt: skip
            have = index.apart_pairs()
            pairs = [list(p) for p in pairs if p not in have]
            if not pairs:
                return []
            change = {"old": {"pairs": pairs, "apart": False}, "new": {"pairs": pairs, "apart": True}}
            return [{"action": "apart", "src": None, "dst": None, "before": change}]

        summary = f"Marked {_plural(len(body.keys), 'group')} as not duplicates"
        ticket = changes.submit("apart", summary, steps)
        changes.wait(ticket, WAIT)
        return {"ok": True, "done": changes.done(ticket)}

    @api.post("/api/duplicates/preview")
    def preview() -> dict:
        return plan.preview(index, finder.groups()).shown()

    @api.post("/api/duplicates/trash")
    def trash(body: Trash) -> dict:
        try:
            p = plan.check(index, finder.groups(), body.token)
        except plan.Stale as e:
            raise HTTPException(409, {"message": str(e), "preview": e.preview.shown()}) from None
        # (checked again when it runs: another change may come first)
        ticket = changes.submit(
            "trash", plan.summary(p.files), lambda: plan.check(index, finder.groups(), body.token).steps
        )
        changes.wait(ticket, WAIT)
        err = changes.error(ticket)
        if isinstance(err, plan.Stale):
            raise HTTPException(409, {"message": str(err), "preview": err.preview.shown()})
        places = fileops.Places(index)
        skipped = [
            {"path": a[1] if (a := places.where(path)) else os.path.basename(path), "why": why}
            for path, why in changes.skipped(ticket)
        ]  # (a kept copy ExifTool couldn't write: said, so the owner can Undo before the Trash is emptied)
        return {"ok": True, "done": changes.done(ticket), "skipped": skipped}
