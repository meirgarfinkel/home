# SPDX-License-Identifier: AGPL-3.0-or-later
"""The people API (the people design, slice 2): the People pages' data, face pictures, and each change to who's
who as one operation in the journal, so Undo and Redo take it back as they do a change to files. For everyone the
gatekeeper lets in; a POST only from the page itself (the gatekeeper's Origin check), as Delete."""

import asyncio
from collections.abc import Callable
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from ..changes import Changes
from ..db import Index
from . import naming, pages, pictures

WAIT = 10  # seconds a request waits for its change (as Delete)
FOREVER = "public, max-age=31536000, immutable"


def plural(n: int, word: str) -> str:
    return f"{n:,} {word}{'' if n == 1 else 's'}"


class Faces(BaseModel):
    faces: list[int]


class Named(BaseModel):
    faces: list[int]
    name: str


class NotThem(BaseModel):
    faces: list[int]
    person: int | None = None


class Confirmed(BaseModel):
    yes: list[int]
    no: list[int]
    name: str


class Like(BaseModel):
    faces: list[int]
    to: list[int]


class NewName(BaseModel):
    name: str


class Into(BaseModel):
    into: int


def _name_of(index: Index, pid: int) -> str:
    with index.lock:
        r = index.db.execute("SELECT name FROM people WHERE id = ?", (pid,)).fetchone()
    if r is None:
        raise HTTPException(404, "No such person.")
    return r[0]


def _a_name(name: str) -> str:
    if not name.strip():
        raise HTTPException(400, "Type their name.")
    return name.strip()


def register(api: FastAPI, index: Index, changes: Changes, thumbs_dir: Path) -> None:
    _reading(api, index, thumbs_dir)
    _changing(api, index, changes)


def _person_photos(index: Index, pid: int) -> dict:
    """Someone's photos in the search result's shape: a group per month, newest first."""
    ids = pages.person_items(index, pid)
    months: dict[int, int] = {}
    with index.lock:
        for start in range(0, len(ids), 900):
            part = ids[start : start + 900]
            months.update(
                index.db.execute(f"SELECT id, month FROM items WHERE id IN ({', '.join('?' * len(part))})", part)
            )
    groups: list[dict] = []
    for i in ids:
        key = f"{months[i] // 100:04d}-{months[i] % 100:02d}"
        if not groups or groups[-1]["key"] != key:
            groups.append({"key": key, "ids": []})
        groups[-1]["ids"].append(i)
    out = []
    for g in groups:
        items = index.items_in_order(g["ids"])
        out.append({
            "key": g["key"], "title": None, "ids": items.ids, "kinds": items.kinds,
            "durations": {str(k): v for k, v in items.durations.items()},
            "fingerprints": items.fingerprints, "shapes": items.shapes,
        })  # fmt: skip
    return {"groups": out, "total": len(ids)}


def _changing(api: FastAPI, index: Index, changes: Changes) -> None:
    def name_of(pid: int) -> str:
        return _name_of(index, pid)

    a_name = _a_name

    def change(summary: str, plan: Callable[[], dict | None]) -> dict:
        ticket = changes.submit("people", summary, lambda: [s] if (s := plan()) is not None else [])
        changes.wait(ticket, WAIT)
        return {"ok": True, "done": changes.done(ticket)}

    @api.post("/api/people/name")
    def name(body: Named) -> dict:
        who = a_name(body.name)
        return change(
            f"Named {plural(len(body.faces), 'face')} {who}", lambda: naming.plan_name(index, body.faces, who)
        )

    @api.post("/api/people/not")
    def not_them(body: NotThem) -> dict:
        who = name_of(body.person) if body.person is not None else "them"
        return change(
            f"Took {plural(len(body.faces), 'face')} away from {who}", lambda: naming.plan_not(index, body.faces)
        )

    @api.post("/api/people/confirm")
    def confirm(body: Confirmed) -> dict:
        who = a_name(body.name)
        yes, no = plural(len(body.yes), "face"), plural(len(body.no), "face")
        summary = f"Named {yes} {who}; {no} aren't {who}" if body.yes and body.no else (
            f"Named {yes} {who}" if body.yes else f"{no} aren't {who}"
        )  # fmt: skip
        return change(summary, lambda: naming.plan_confirm(index, body.yes, body.no, who))

    @api.post("/api/people/hide")
    def hide(body: Faces) -> dict:
        return change(
            f"Marked {plural(len(body.faces), 'face')} as no one I know (not asked about again)",
            lambda: naming.plan_hide(index, body.faces),
        )

    @api.post("/api/people/{pid}/rename")
    def rename(pid: int, body: NewName) -> dict:
        old, new = name_of(pid), a_name(body.name)
        other = naming.person_id(index, new)
        merged = other not in (None, pid)
        summary = f"{old} and {new} are one person now" if merged else f"Renamed {old} to {new}"
        # (a name someone else has merges the two: the page goes on to them)
        return {**change(summary, lambda: naming.plan_rename(index, pid, new)), "person": other if merged else pid}

    @api.post("/api/people/{pid}/merge")
    def merge(pid: int, body: Into) -> dict:
        old, into = name_of(pid), name_of(body.into)
        return change(f"{old} and {into} are one person now", lambda: naming.plan_merge(index, [pid], body.into))

    @api.post("/api/people/{pid}/forget")
    def forget(pid: int) -> dict:
        return change(f"Forgot {name_of(pid)}", lambda: naming.plan_forget(index, pid))


def _reading(api: FastAPI, index: Index, thumbs_dir: Path) -> None:
    @api.get("/api/people")
    async def people() -> dict:
        def work():
            left = pages.unnamed_left(index)
            return {"who": len(pages.who_groups(index)) if left else None, "people": pages.named_people(index)}

        return await asyncio.to_thread(work)

    @api.get("/api/people/who")
    async def who() -> dict:
        def work():
            with index.lock:
                names = [r[0] for r in index.db.execute("SELECT name FROM people ORDER BY name COLLATE NOCASE")]
            return {"groups": pages.who_groups(index), "names": names}

        return await asyncio.to_thread(work)

    @api.get("/api/people/follow-up")
    async def follow_up(name: str = "") -> dict:
        return {"faces": await asyncio.to_thread(pages.follow_up, index, name)}

    @api.get("/api/people/{pid}/faces")
    async def person_faces(pid: int, best: int = 0) -> dict:
        """Their faces, least like them first (where the wrong ones are); best=N: the N most like them, first."""
        who = _name_of(index, pid)
        faces = await asyncio.to_thread(pages.person_faces, index, pid)
        return {"name": who, "count": len(faces), "faces": faces[::-1][:best] if best > 0 else faces}

    @api.get("/api/item/{item_id}/faces")
    async def item_faces(item_id: int) -> dict:
        faces = await asyncio.to_thread(pages.item_faces, index, item_id)
        if faces is None:
            raise HTTPException(404, "No such photo.")
        return {"faces": faces}

    @api.get("/api/people/{pid}/photos")
    async def person_photos(pid: int) -> dict:
        who = _name_of(index, pid)
        return {"name": who, **await asyncio.to_thread(_person_photos, index, pid)}

    @api.get("/api/faces/{face_id}/picture")
    async def picture(face_id: int):
        path = await asyncio.to_thread(pictures.face_picture, index, thumbs_dir, face_id)
        if path is None:
            raise HTTPException(404, "No picture of this face.")
        return FileResponse(path, media_type=f"image/{pictures.FORMAT}", headers={"Cache-Control": FOREVER})

    @api.post("/api/people/like")
    async def like(body: Like) -> dict:
        return {"faces": await asyncio.to_thread(pages.by_likeness, index, body.faces, body.to)}
