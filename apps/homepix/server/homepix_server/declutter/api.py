# SPDX-License-Identifier: AGPL-3.0-or-later
"""The Declutter API (the declutter design): the sections, a section's photos (walked by the viewer), and Keep and
Move to Trash, each one change in the journal which Undo takes back. For everyone the gatekeeper lets in; a POST
only from the page itself (the Origin check), as Delete."""

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from .. import fileops, info
from ..changes import Changes
from ..db import Index
from ..search.model import ModelMissing
from .find import Declutter

WAIT = 60  # seconds a request waits for its change (many photos at once)


class Picked(BaseModel):
    ids: list[int]
    # what each showed when picked: an id whose photo is now another (its own gone, the id given to a new photo
    # since the page was opened) is left alone
    fingerprints: list[str] | None = None

    def refs(self, index: Index) -> list:
        fps = self.fingerprints if self.fingerprints is not None else [None] * len(self.ids)
        out = []
        for i, fp in zip(self.ids, fps, strict=False):
            ref = index.item(i)
            if ref is not None and fp in (None, ref.fingerprint):
                out.append(ref)
        return out


def _photos(n: int) -> str:
    return f"{n:,} photo{'' if n == 1 else 's'}"


def register(api: FastAPI, index: Index, changes: Changes, declutter: Declutter) -> None:
    @api.get("/api/declutter")
    def sections() -> dict:
        done, total = index.reading_progress()
        try:
            found = declutter.sections()
        except ModelMissing as e:
            return {"sections": [], "total": 0, "unread": total - done, "problem": f"Declutter isn't ready yet: {e}"}
        return {
            "sections": [{"key": s.key, "title": s.title, "ids": s.ids, "fingerprints": s.fingerprints} for s in found],
            "total": sum(len(s.ids) for s in found),
            "unread": total - done,
            "problem": None,
        }

    @api.get("/api/declutter/{key}/photos")
    def photos(key: str) -> dict:
        try:
            ids = declutter.ids_of(key)
        except ModelMissing:
            ids = []
        if ids is None:
            raise HTTPException(404, "No such kind of clutter.")
        items = index.items_in_order(ids)
        return {
            "groups": [{
                "key": key, "title": None, "ids": items.ids, "kinds": items.kinds,
                "durations": {str(k): v for k, v in items.durations.items()},
                "fingerprints": items.fingerprints, "shapes": items.shapes,
            }],
            "total": len(items.ids),
        }  # fmt: skip

    @api.post("/api/declutter/keep")
    def keep(body: Picked) -> dict:
        def steps() -> list[dict]:
            kept = index.kept_fingerprints()
            fps = sorted({r.fingerprint for r in body.refs(index)} - kept)
            if not fps:
                return []
            change = {"old": {"fps": fps, "kept": False}, "new": {"fps": fps, "kept": True}}
            return [{"action": "kept", "src": None, "dst": None, "before": change}]

        ticket = changes.submit("kept", f"Kept {_photos(len(body.ids))}", steps)
        changes.wait(ticket, WAIT)
        return {"ok": True, "done": changes.done(ticket)}

    @api.post("/api/declutter/trash")
    def trash(body: Picked) -> dict:
        paths, unplugged = [], 0
        for ref in body.refs(index):  # (one gone already, trashed from another device, is left out)
            path = info.resolve(index, ref)
            if path is None:
                unplugged += 1
            else:
                paths.append(path)
        if not paths:
            return {"ok": True, "done": True, "unplugged": unplugged}
        summary = f"Deleted {paths[0].name}" if len(paths) == 1 else f"Deleted {_photos(len(paths))}"
        ticket = changes.submit("trash", summary, lambda: fileops.plan_trash(fileops.with_companions(index, paths)))
        changes.wait(ticket, WAIT)
        if why := changes.failure(ticket):
            raise HTTPException(409, f"Couldn't delete: {why}")
        return {"ok": True, "done": changes.done(ticket), "unplugged": unplugged}
