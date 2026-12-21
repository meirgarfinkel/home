# SPDX-License-Identifier: AGPL-3.0-or-later
"""Imports in Settings (PIX-9): set up on the computer (its folder windows: owner only); paused, checked,
removed and reviewed from anywhere (spec 8a). A Review thumbnail is only ever of a file in that import's own
waiting batch, so nothing on the tailnet can ask for any other file."""

import contextlib
import io
from dataclasses import dataclass, replace
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel

from home_core import folders
from home_core.folders import PickerUnavailable
from home_core.gatekeeper import require_owner

from . import drives, fileops, imports, phones, receive, suggest
from .changes import Changes
from .db import ImportRow, Index
from .importer import Importer
from .indexer import Indexer
from .media.photos import load_photo
from .media.video import VIDEO_EXTS, video_frame

REVIEW_THUMB = 256  # a Review thumbnail's longest side
WAIT = 10  # seconds a request waits for its change


class ImportSettings(BaseModel):
    name: str
    comesFrom: str | None  # noqa: N815  (null: unchanged, its drive unplugged while editing)
    goesInto: str | None  # noqa: N815
    tidy: bool = False
    emptyAfter: bool = True  # noqa: N815
    askFirst: bool = False  # noqa: N815
    confirmLeaveOut: bool = False  # noqa: N815
    newFolder: bool = False  # noqa: N815  (Comes from: a new folder named after it, made on saving)
    intoLibrary: int | None = None  # noqa: N815  (Goes into: <library>/<name>, or the library itself with tidy)


class Paused(BaseModel):
    paused: bool


class Reviewed(BaseModel):
    unticked: list[str] = []


@dataclass
class Deps:
    index: Index
    indexer: Indexer
    importer: Importer
    changes: Changes
    pick: object  # the folder window (home_core.folders.pick_folder)
    data_dir: Path


def _owner_only(request: Request) -> None:
    require_owner(request, "Only on the computer HomePix runs on.")


def known(d: Deps, import_id: int) -> ImportRow:
    row = d.index.import_(import_id)
    if row is None:
        raise HTTPException(404, "No such import.")
    return row


def shown(d: Deps, row: ImportRow) -> dict:
    lib = d.index.library(row.into_lib)
    root = drives.locate(lib.drive_id, lib.rel_root) if lib else None
    into = root.joinpath(*row.into_rel.split("/")) if root and row.into_rel else root
    batch = d.importer.pending(row.id)
    comes = imports.comes_from(row)
    return {
        "id": row.id, "name": row.name, "comesFrom": str(comes) if comes else None, "comesFromLabel": row.from_label,
        "goesInto": "/".join(x for x in (lib.label if lib else "", row.into_rel) if x),
        "goesIntoPath": str(into) if into and into.is_dir() else None, "tidy": row.tidy,
        "emptyAfter": row.empty_after, "askFirst": row.ask_first, "paused": row.paused, "checked": row.checked,
        "imported": row.imported, "importedCount": row.imported_count, "waiting": row.waiting,
        "pending": len(batch.imports) + len(batch.updates) if batch else 0, "phone": row.phone,
    }  # fmt: skip


class Typed(BaseModel):
    """A folder's path typed on the page, where the computer can't show a folder window (no screen)."""

    path: str | None = None


def not_chosen(chosen) -> dict | None:
    """The page's answer when no folder came of it: no window, a typed path that isn't a folder, or cancelled."""
    if isinstance(chosen, PickerUnavailable):
        return {"result": "unavailable", "message": chosen.reason}
    if isinstance(chosen, folders.NotAFolder):
        return {"result": "not-a-folder", "message": chosen.reason}
    if chosen is None:
        return {"result": "cancelled"}
    return None


def choose(d: Deps, request: Request, title: str, typed: Typed | None = None) -> dict:
    _owner_only(request)
    chosen = folders.choose(d.pick, title, typed.path if typed else None)
    return not_chosen(chosen) or {"result": "chosen", "path": str(chosen)}


def _row(d: Deps, body: ImportSettings, before: ImportRow | None) -> ImportRow | str:
    """The import as the form says (a folder left null keeps what it was), or a problem to show. A phone's import
    keeps its Comes from (the folder HomePix keeps for it) and always empties it."""
    phone = before is not None and before.phone
    if phone:
        comes = (before.from_drive, before.from_rel, before.from_label)
    elif body.newFolder:
        ref = drives.identify(suggest.new_folder(body.name))
        comes = (ref.drive_id, ref.rel_root, ref.label)
    elif body.comesFrom is not None:
        ref = drives.identify(Path(body.comesFrom))
        comes = (ref.drive_id, ref.rel_root, ref.label)
    elif before is not None:
        comes = (before.from_drive, before.from_rel, before.from_label)
    else:
        return "Choose the folder new photos arrive in (step 1)."
    into = imports.place_in_library(d.index, Path(body.goesInto)) if body.goesInto is not None else None
    if into is None and body.goesInto is None and body.intoLibrary is not None and d.index.library(body.intoLibrary):
        into = (body.intoLibrary, "" if body.tidy else phones.folder_name(body.name))
    if into is None and body.goesInto is None and before is not None:
        into = (before.into_lib, before.into_rel)
    if into is None:
        return "Choose where in your library they should go (step 2)."
    return ImportRow(
        id=before.id if before else None, name=body.name, from_drive=comes[0], from_rel=comes[1],
        from_label=comes[2], into_lib=into[0], into_rel=into[1], tidy=body.tidy, empty_after=body.emptyAfter or phone,
        ask_first=body.askFirst, paused=before.paused if before else False, phone=phone,
    )  # fmt: skip


def save(d: Deps, request: Request, body: ImportSettings, before: ImportRow | None) -> dict:
    _owner_only(request)
    made, out = _make_folders(d, body), None
    try:
        out = _save(d, body, before)
    finally:
        if out is None or "ok" not in out:  # (not saved: the folders made for it go again, if still empty)
            for folder in reversed(made):
                with contextlib.suppress(OSError):
                    folder.rmdir()
    return out


def _make_folders(d: Deps, body: ImportSettings) -> list[Path]:
    """Make the new folders the form asked for (a Comes from named after it, a folder in the library named after
    it); returns those made, so they can go again if the import isn't saved."""
    wanted = []
    if body.newFolder and body.name.strip():
        wanted.append(suggest.new_folder(body.name))
    lib = d.index.library(body.intoLibrary) if body.goesInto is None and body.intoLibrary is not None else None
    root = drives.locate(lib.drive_id, lib.rel_root) if lib else None
    if root is not None and not body.tidy and body.name.strip():
        wanted.append(root / phones.folder_name(body.name))
    made = []
    for folder in wanted:
        missing = [p for p in (folder, *folder.parents) if not p.exists()]
        folder.mkdir(parents=True, exist_ok=True)
        made += reversed(missing)
    return made


def _save(d: Deps, body: ImportSettings, before: ImportRow | None) -> dict:
    row = _row(d, body, before)
    if isinstance(row, str):
        return {"problem": row}
    if why := imports.problem(d.index, row, d.data_dir):
        return {"problem": why}
    inside = imports.inside_library(d.index, row)
    if inside and not any(inside[1] == x or inside[1].startswith(x + "/") for x in d.index.left_out(inside[0])):
        if not body.confirmLeaveOut:
            label = d.index.library(inside[0]).label
            return {
                "confirm": f"That folder is inside your library ({label}). HomePix will hide it from the library and "
                "show its photos once they're imported."
            }
        with d.indexer.held:
            d.index.leave_out(*inside)
    import_id = d.index.save_import(row)
    d.importer.cancel_review(import_id)  # (what it found is looked at afresh, as it's set up now)
    d.importer.check_now()
    return {"ok": True, "id": import_id}


def pause(d: Deps, import_id: int, paused: bool) -> dict:
    d.index.save_import(replace(known(d, import_id), paused=paused))
    d.importer.cancel_review(import_id)
    if not paused:
        d.importer.check_now()
    return {"ok": True}


def check(d: Deps, import_id: int) -> dict:
    known(d, import_id)
    ticket = d.importer.check()
    if ticket is not None:
        d.changes.wait(ticket, WAIT)
    return {"ok": True}


def remove(d: Deps, import_id: int) -> dict:
    """Remove an import. A phone's is unpaired with it: its token stops working, and what it was halfway through
    sending is deleted (the phone still has it); whole files waiting in its folder are left where they are."""
    known(d, import_id)
    phone = d.index.phone_of_import(import_id)
    d.importer.cancel_review(import_id)
    d.index.remove_import(import_id)
    if phone is not None:
        here = phones.folder(d.data_dir, phone.id) / receive.RECEIVING
        for part in here.glob("*.part"):
            with contextlib.suppress(OSError):
                part.unlink()
    return {"ok": True}


def review(d: Deps, import_id: int) -> dict:
    known(d, import_id)
    batch = d.importer.pending(import_id)
    if batch is None:
        return {"files": []}
    places = fileops.Places(d.index)

    def goes_to(dst: str) -> str:
        where = places.where(dst)
        lib = d.index.library(where[0]) if where else None
        return f"{lib.label}/{where[1]}" if lib else dst

    def kind(f) -> str:
        return "video" if f.path.suffix.lower() in VIDEO_EXTS else "photo"

    return {
        "files": [
            {"path": str(f.path), "goesTo": goes_to(dst), "kind": kind(f)} for f, dst in batch.imports + batch.updates
        ]
    }


def review_thumb(d: Deps, import_id: int, path: str) -> Response:
    """A small picture of a file waiting for Review, and only of such a file."""
    batch = d.importer.pending(import_id)
    waiting = {str(f.path) for f, _ in batch.imports + batch.updates} if batch else set()
    if path not in waiting:
        raise HTTPException(404, "Not waiting for review.")
    p = Path(path)
    try:
        image = video_frame(p, REVIEW_THUMB) if p.suffix.lower() in VIDEO_EXTS else load_photo(p, REVIEW_THUMB)
    except Exception as e:  # noqa: BLE001  (gone, or can't be decoded)
        raise HTTPException(404, "Can't show that file.") from e
    if image is None:
        raise HTTPException(404, "Can't show that file.")
    out = io.BytesIO()
    image.convert("RGB").save(out, "JPEG", quality=80)
    return Response(out.getvalue(), media_type="image/jpeg", headers={"Cache-Control": "no-store"})


def run_review(d: Deps, import_id: int, unticked: list[str]) -> dict:
    known(d, import_id)
    ticket = d.importer.run_review(import_id, unticked)
    if ticket is not None:
        d.changes.wait(ticket, WAIT)
    return {"ok": True}


def cancel_review(d: Deps, import_id: int) -> dict:
    known(d, import_id)
    d.importer.cancel_review(import_id)
    return {"ok": True}


def register(api: FastAPI, d: Deps) -> None:
    @api.get("/api/imports/suggest")
    def suggestions(request: Request, name: str = "") -> dict:
        _owner_only(request)
        libraries = []
        for lib in d.index.libraries():
            where = drives.locate(lib.drive_id, lib.rel_root)
            libraries.append({"id": lib.id, "label": lib.label, "path": str(where) if where else None})
        return {
            "found": suggest.found(), "newFolder": str(suggest.new_folder(name)),
            "newFolderIn": str(suggest.home() / suggest.NEW_FOLDERS), "libraries": libraries,
        }  # fmt: skip

    @api.get("/api/imports")
    def list_imports() -> list[dict]:
        return [shown(d, r) for r in d.index.imports()]

    @api.post("/api/imports/pick-from")
    def pick_from(request: Request, body: Typed | None = None) -> dict:
        return choose(d, request, "Choose the folder new photos arrive in", body)

    @api.post("/api/imports/pick-into")
    def pick_into(request: Request, body: Typed | None = None) -> dict:
        return choose(d, request, "Choose where in your library they go", body)

    @api.post("/api/imports")
    def new_import(request: Request, body: ImportSettings) -> dict:
        return save(d, request, body, None)

    @api.put("/api/imports/{import_id}")
    def edit_import(request: Request, import_id: int, body: ImportSettings) -> dict:
        _owner_only(request)
        return save(d, request, body, known(d, import_id))

    @api.post("/api/imports/{import_id}/pause")
    def pause_import(import_id: int, body: Paused) -> dict:
        return pause(d, import_id, body.paused)

    @api.post("/api/imports/{import_id}/check")
    def check_now(import_id: int) -> dict:
        return check(d, import_id)

    @api.delete("/api/imports/{import_id}")
    def remove_import(import_id: int) -> dict:
        return remove(d, import_id)

    @api.get("/api/imports/{import_id}/review")
    def review_list(import_id: int) -> dict:
        return review(d, import_id)

    @api.get("/api/imports/{import_id}/review/thumb")
    def review_picture(import_id: int, path: str) -> Response:
        return review_thumb(d, import_id, path)

    @api.post("/api/imports/{import_id}/review")
    def import_reviewed(import_id: int, body: Reviewed) -> dict:
        return run_review(d, import_id, body.unticked)

    @api.post("/api/imports/{import_id}/review/cancel")
    def cancel(import_id: int) -> dict:
        return cancel_review(d, import_id)
