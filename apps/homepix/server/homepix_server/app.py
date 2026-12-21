# SPDX-License-Identifier: AGPL-3.0-or-later
"""homepix's server: who is here, setting up the phone (ADR 0011, 0017), and the timeline (phase 3)."""

import logging
import re
from collections.abc import Callable
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel
from starlette.types import ASGIApp

from home_core import autostart, folders, setup, update_api
from home_core.folders import PickerUnavailable, pick_folder
from home_core.gatekeeper import Gatekeeper, require_owner, visitor_view
from home_core.helper import phone_view
from home_core.launch import LaunchContext, start_command
from home_core.pages import serve_page
from home_core.qr import qr_svg

from . import drives, fileops, imports_api, info, items_api, organize, phone_api, phones, portable, thumbs, views
from .changes import Changes
from .db import Index
from .declutter import api as declutter_api
from .declutter.find import Declutter
from .duplicates import api as dups_api
from .duplicates.find import Finder as DupFinder
from .duplicates.reader import DupReader
from .importer import Importer
from .imports_api import Typed, not_chosen
from .indexer import Indexer
from .media import exiftool
from .people import api as people_api
from .people.finder import Finder
from .people.reader import FaceReader
from .receive import Receiver
from .search import api as search_api
from .search import oldlibrary
from .search.engine import Search
from .search.model import ImageModel, TextModel
from .search.reader import Reader

log = logging.getLogger("homepix.server")
# The HomePix phone app's APKs, newest first.
APP_DOWNLOAD = "https://github.com/meirgarfinkel/home/releases?q=homepix-android"
MONTH = re.compile(r"^(\d{4})-(\d{2})$")
THUMB = re.compile(r"^([0-9a-f]{40})-(\d+)\.([a-z]+)$")
FOREVER = "public, max-age=31536000, immutable"

Picker = Callable[[str], Path | None | PickerUnavailable]


def owner_only(request: Request) -> None:
    require_owner(request, "Only on the computer HomePix runs on.")


def create_app(
    ctx: LaunchContext,
    web_dir: Path | None,
    *,
    index: Index,
    indexer: Indexer,
    thumbs_dir: Path,
    pick: Picker = pick_folder,
    run_indexer: bool = False,
    views_dir: Path | None = None,
    launcher: views.Launcher | None = None,
    search: Search | None = None,
    reader: Reader | None = None,
    faces: FaceReader | None = None,
    dups: DupReader | None = None,
) -> ASGIApp:
    models = ctx.places.data_dir / "models"  # the search model's files (shared with the old homepix)
    search = search or Search(index, lambda: TextModel(models))
    if reader is None and run_indexer:
        reader = Reader(index, thumbs_dir, lambda: ImageModel(models))
    if faces is None and run_indexer:
        faces = FaceReader(index, lambda: Finder(models))
    views_dir = views_dir or thumbs_dir.parent / "views"
    index.media_dirs = (thumbs_dir, views_dir)  # (a file given details keeps its thumbnails: fileops)
    if dups is None and run_indexer:
        dups = DupReader(index, views_dir)
    background = [r for r in (reader, faces, dups) if r is not None] if run_indexer else []
    changes = Changes(index)
    indexer.held = changes.held  # the indexer waits while a change to files runs
    importer = Importer(index, changes, indexer, ctx.places.data_dir)

    def after_pass() -> None:
        # what the old homepix knew about each library folder: brought in once its photos are indexed (so none
        # of its faces are missed), then search reads the new thumbnails
        oldlibrary.bring_in(index)
        oldlibrary.bring_in_face_marks(index)  # (which photos it read for faces: not read again)
        oldlibrary.bring_in_duplicates(index)  # (what it was told aren't duplicates)
        keeper.keep()  # each library folder's portable copy, up to date with what the pass and readers found
        for r in background:
            r.wake()

    keeper = portable.Keeper(index)
    indexer.on_pass = after_pass

    @asynccontextmanager
    async def lifespan(_app):
        for note in fileops.recover(index):  # finish what a crash interrupted, before anything else runs
            log.warning("recovered: %s", note)
        changes.start()
        if run_indexer:
            indexer.start()
            importer.start()
            # photos are read in the background, woken after each indexing pass: for search, for faces, and
            # for their perceptual hashes (duplicates)
            for r in background:
                r.start()
        try:
            yield
        finally:
            if run_indexer:
                importer.stop()  # (no new batch is queued while stopping)
                for r in background:
                    r.stop()
            shut_down(indexer if run_indexer else None, changes)
            if run_indexer:
                keeper.keep()  # (what changed since the last pass: names given, choices made)
            keeper.close()

    api = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
    codes = phones.Codes()
    _who_and_phone(api, ctx, codes)
    _auto_start(api)
    setup.register(api, setup.SetupFlag(ctx.places.data_dir, lambda: bool(index.libraries())))
    _timeline(api, index, indexer, thumbs_dir)
    _libraries(api, index, indexer, pick)
    _items(api, index)
    _media(api, index, views_dir, launcher or views.Launcher())
    _changes(api, index, changes)
    _edits(api, index, changes, indexer)
    imports_api.register(api, imports_api.Deps(index, indexer, importer, changes, pick, ctx.places.data_dir))
    phone_api.register(api, index, Receiver(index, ctx.places.data_dir), importer)
    phone_api.register_pairing(api, index, ctx.places.data_dir, codes, ctx.tailnet_host)
    search_api.register(api, index, search)
    people_api.register(api, index, changes, thumbs_dir)
    dups_api.register(api, index, changes, DupFinder(index))
    declutter_api.register(api, index, changes, Declutter(index, search))
    items_api.register(api, index, changes)
    update_api.register(api, ctx.updates, "HomePix")
    _page(api, web_dir)
    return Gatekeeper(
        api, secret=ctx.secret, port=lambda: ctx.port, tailnet_host=ctx.tailnet_host, token_paths=(phone_api.PATHS,)
    )


def shut_down(indexer: Indexer | None, changes: Changes) -> None:
    """Stopping: the indexer is told first (it lets go of the library at once, even mid-way through a first
    index), so a queued change can run; then the change under way is waited for; then the indexer."""
    if indexer:
        indexer.request_stop()
    changes.stop()
    exiftool.close_shared()  # (after the last change: it may write details)
    if indexer:
        indexer.stop()


def _who_and_phone(api: FastAPI, ctx: LaunchContext, codes: phones.Codes) -> None:
    @api.get("/api/health")
    def health() -> dict:
        return {"app": "homepix"}

    @api.get("/api/me")
    def me(request: Request) -> dict:
        return visitor_view(request)

    @api.get("/api/phone")
    def phone(request: Request) -> dict:
        owner_only(request)
        return phone_view(ctx.helper.status)

    @api.get("/api/qr")
    def qr(request: Request, which: Literal["app", "pair"] = Query(alias="for")) -> Response:
        owner_only(request)
        if which == "app":
            target = APP_DOWNLOAD
        else:  # (a fresh code each time it's shown: the old one stops working)
            s = ctx.helper.status
            host = urlsplit(s.url).hostname if s.state == "ready" and s.url else None
            if not host:
                raise HTTPException(409, "HomePix isn't on Tailscale yet.")
            target = phones.pair_link(host, codes.new()[0])
        return Response(qr_svg(target), media_type="image/svg+xml")


def _auto_start(api: FastAPI) -> None:
    """Auto start: the tray's switch, shown and set from Settings on the computer too."""

    class On(BaseModel):
        on: bool

    @api.get("/api/start-with-computer")
    def auto_start(request: Request) -> dict:
        owner_only(request)
        return {"on": autostart.enabled("homepix")}

    @api.put("/api/start-with-computer")
    def turn_auto_start(body: On, request: Request) -> dict:
        owner_only(request)
        autostart.set("homepix", start_command("homepix_server"), body.on)
        return {"on": autostart.enabled("homepix")}


def _timeline(api: FastAPI, index: Index, indexer: Indexer, thumbs_dir: Path) -> None:
    @api.get("/api/timeline")
    def timeline() -> dict:
        st = indexer.status
        return {
            "months": [{"month": f"{m // 100:04d}-{m % 100:02d}", "count": c} for m, c in index.months()],
            "status": {
                "state": st.state,
                "done": st.done,
                "total": st.total,
                "scanning": st.scanning,
                "offline": [{"label": o.label, "count": o.count} for o in st.offline],
                "unreadable": st.unreadable,
                "message": st.message,
            },
            "thumbs": {"format": thumbs.FORMAT, "sizes": list(thumbs.SIZES)},
        }

    @api.get("/api/timeline/{month}")
    def month_items(month: str) -> dict:
        m = MONTH.match(month)
        if not m:
            raise HTTPException(404, "No such month.")
        items = index.month_items(int(m[1]) * 100 + int(m[2]))
        if not items.ids:
            raise HTTPException(404, "Nothing in that month.")
        return {
            "ids": items.ids,
            "kinds": items.kinds,
            "durations": {str(k): v for k, v in items.durations.items()},
            "fingerprints": items.fingerprints,
            "shapes": items.shapes,  # width, height of each, in turn: the viewer draws its rectangle at once
        }

    @api.get("/thumbs/{name}")
    def thumbnail(name: str) -> Response:
        m = THUMB.match(name)
        if not m or int(m[2]) not in thumbs.SIZES or m[3] != thumbs.FORMAT:
            raise HTTPException(404, "No such thumbnail.")
        path = thumbs.path(thumbs_dir, m[1], int(m[2]))
        if not path.is_file():
            raise HTTPException(404, "No such thumbnail.")
        return FileResponse(path, media_type=f"image/{thumbs.FORMAT}", headers={"Cache-Control": FOREVER})


def _libraries(api: FastAPI, index: Index, indexer: Indexer, pick: Picker) -> None:
    @api.post("/api/libraries/pick")
    def add_library(request: Request, body: Typed | None = None) -> dict:
        owner_only(request)
        # blocks while the window is open (FastAPI runs this in a thread); a typed path where none can be shown
        chosen = folders.choose(pick, "Add a folder to HomePix", body.path if body else None)
        if (answer := not_chosen(chosen)) is not None:
            return answer
        added = indexer.add_folder(chosen)
        return {"result": added.result, "label": added.label}

    @api.get("/api/libraries")
    def libraries() -> list[dict]:
        out = []
        for lib in index.libraries():
            where = drives.locate(lib.drive_id, lib.rel_root)
            out.append({
                "id": lib.id, "label": lib.label, "path": str(where) if where else None, "online": where is not None,
                "count": index.count(lib.id),
                "leftOut": [{"path": d, "count": index.hidden_count(lib.id, d)} for d in index.left_out(lib.id)],
            })  # fmt: skip
        return out

    def known_library(library_id: int):
        lib = index.library(library_id)
        if lib is None:
            raise HTTPException(404, "No such folder.")
        return lib

    @api.post("/api/libraries/{library_id}/remove")
    def remove_library(library_id: int) -> dict:
        """The opposite of Add folder: HomePix forgets the folder and its photos. Nothing on disk is touched.
        From anywhere the gatekeeper lets in, like Delete (the spec's 8a)."""
        known_library(library_id)
        with indexer.held:  # not in the middle of an indexing pass
            index.remove_library(library_id)
        indexer.rescan()  # a fresh pass: the status (offline folders, counts) stops mentioning it
        return {"ok": True}

    @api.post("/api/libraries/{library_id}/leave-out")
    def leave_out(request: Request, library_id: int, body: Typed | None = None) -> dict:
        """Leave out a folder inside this library folder (chosen in the computer's folder window, or typed)."""
        owner_only(request)
        lib = known_library(library_id)
        chosen = folders.choose(pick, "Leave out a folder", body.path if body else None)
        if (answer := not_chosen(chosen)) is not None:
            return answer
        rel_dir = _inside_library(lib, chosen)
        if rel_dir is None:
            return {"result": "outside", "label": chosen.name}
        with indexer.held:
            result = index.leave_out(library_id, rel_dir)
        return {"result": result, "label": chosen.name}

    class BringBack(BaseModel):
        path: str

    @api.post("/api/libraries/{library_id}/bring-back")
    def bring_back(library_id: int, body: BringBack) -> dict:
        known_library(library_id)
        with indexer.held:
            if not index.bring_back(library_id, body.path):
                raise HTTPException(404, "That folder isn't left out.")
        indexer.rescan()  # what arrived there meanwhile is read now
        return {"ok": True}


def _inside_library(lib, chosen: Path) -> str | None:
    """The chosen folder's place inside the library folder ('2015/trip'), or None when it isn't inside it."""
    try:
        ref = drives.identify(chosen)
    except OSError:
        return None
    if ref.drive_id != lib.drive_id:
        return None
    if not lib.rel_root:
        return ref.rel_root or None
    if not ref.rel_root.startswith(lib.rel_root + "/"):
        return None
    return ref.rel_root[len(lib.rel_root) + 1 :]


def _items(api: FastAPI, index: Index) -> None:
    @api.get("/api/item/{item_id}")
    def item(item_id: int) -> dict:
        ref = index.item(item_id)
        if ref is None:
            raise HTTPException(404, "No such photo.")
        return info.item_info(index, ref)


UNPLUGGED = "This photo's drive is unplugged."
WAIT = 10  # seconds a request waits for its change (one ahead of it in the queue: it answers "not done yet")


def _edits(api: FastAPI, index: Index, changes: Changes, indexer: Indexer) -> None:
    """Rotate a photo (PIX-6.1) and Organize library (PIX-3.2): changes to files like delete, for everyone the
    gatekeeper lets in (ADR 0015), a POST only from the page itself."""

    @api.post("/api/item/{item_id}/rotate")
    def rotate(item_id: int) -> dict:
        ref = index.item(item_id)
        if ref is None:
            raise HTTPException(404, "No such photo.")
        path = info.resolve(index, ref)
        if path is None:
            raise HTTPException(409, UNPLUGGED)
        if not info.can_rotate(ref.kind, path):
            raise HTTPException(409, f"{path.name} can't be rotated.")
        # (read when its turn comes: a rotate queued behind another turns from where that one left it)
        ticket = changes.submit("details", f"Rotated {path.name}", lambda: fileops.plan_rotate(index, path))
        changes.wait(ticket, WAIT)
        why = changes.failure(ticket) or (str(e) if (e := changes.error(ticket)) else None)
        if why:
            raise HTTPException(409, f"Couldn't rotate {path.name}: {why}")
        if not changes.done(ticket):
            return {"ok": True, "done": False}
        now = index.item(item_id)  # its new fingerprint and shape: the page swaps that one picture
        shape = [now.width, now.height] if now and now.width and now.height else None
        return {"ok": True, "done": True, "fingerprint": now.fingerprint if now else None, "shape": shape}

    @api.post("/api/organize/preview")
    def organize_preview() -> dict:
        p = organize.plan(index)
        examples = [{"from": a, "to": b} for a, b in p.examples]
        st = indexer.status
        reading = max(st.total - st.done, 0) if st.state == "indexing" else 0  # (left for next time)
        return {
            "files": p.files, "renamed": p.renamed, "moved": p.moved, "unsorted": p.unsorted,
            "examples": examples, "reading": reading,
        }  # fmt: skip

    @api.post("/api/organize")
    def organize_library() -> dict:
        p = organize.plan(index)
        if not p.steps:
            raise HTTPException(409, "Nothing to organize.")
        # (worked out again when it runs: another change may come first)
        ticket = changes.submit("move", organize.summary(p), lambda: organize.plan(index).steps)
        changes.wait(ticket, WAIT)
        if why := changes.failure(ticket):
            raise HTTPException(409, f"Couldn't organize the library: {why}")
        return {"ok": True, "done": changes.done(ticket)}


def _changes(api: FastAPI, index: Index, changes: Changes) -> None:
    """Delete (to the Trash), the last change, undo and redo: for everyone the gatekeeper lets in (ADR 0015),
    a POST only from the page itself (the Origin check)."""

    @api.post("/api/item/{item_id}/delete")
    def delete(item_id: int) -> dict:
        ref = index.item(item_id)
        if ref is None:
            raise HTTPException(404, "No such photo.")
        path = info.resolve(index, ref)
        if path is None:
            raise HTTPException(409, UNPLUGGED)
        plan = lambda: fileops.plan_trash(fileops.with_companions(index, [path]))  # noqa: E731
        ticket = changes.submit("trash", f"Deleted {path.name}", plan)
        changes.wait(ticket, WAIT)
        if why := changes.failure(ticket):
            raise HTTPException(409, f"Couldn't delete {path.name}: {why}")
        return {"ok": True, "done": changes.done(ticket)}

    @api.get("/api/changes/last")
    def last() -> dict | None:
        return changes.last()

    @api.post("/api/changes/undo")
    def undo() -> dict:
        if fileops.can_undo(index) is None:
            raise HTTPException(409, "Nothing to undo.")
        ticket = changes.undo()
        changes.wait(ticket, WAIT)
        return {"ok": True, "done": changes.done(ticket)}

    @api.post("/api/changes/redo")
    def redo() -> dict:
        if fileops.can_redo(index) is None:
            raise HTTPException(409, "Nothing to redo.")
        ticket = changes.redo()
        changes.wait(ticket, WAIT)
        return {"ok": True, "done": changes.done(ticket)}


class _Finder:
    """An item and its file now, or the right 404."""

    def __init__(self, index: Index):
        self.index = index

    def __call__(self, item_id: int, fingerprint: str | None = None):
        ref = self.index.item(item_id)
        if ref is None:
            raise HTTPException(404, "No such photo.")
        if fingerprint is not None and fingerprint != ref.fingerprint:
            raise HTTPException(404, "That version of the photo is gone.")
        return ref, info.resolve(self.index, ref)

    def file(self, item_id: int) -> Path:
        _, path = self(item_id)
        if path is None:
            raise HTTPException(404, UNPLUGGED)
        return path


def _media(api: FastAPI, index: Index, views_dir: Path, launcher: views.Launcher) -> None:
    find = _Finder(index)

    @api.get("/media/{item_id}/screen/{fingerprint}")
    def screen(item_id: int, fingerprint: str, size: int = views.SCREEN) -> Response:
        if size not in views.SIZES:
            raise HTTPException(404, "No such size.")
        ref, path = find(item_id, fingerprint)
        kept = views.screen_path(views_dir, ref.fingerprint, size)
        if not kept.is_file():
            if path is None:
                raise HTTPException(404, UNPLUGGED)
            views.screen(path, ref.fingerprint, views_dir, ref.kind == "video", size)
        return FileResponse(kept, media_type="image/webp", headers={"Cache-Control": FOREVER})

    @api.get("/media/{item_id}/full/{fingerprint}")
    def full(item_id: int, fingerprint: str) -> Response:
        ref, path = find(item_id, fingerprint)
        if ref.kind == "video":
            raise HTTPException(404, "A video has no full photo.")
        if path is None:
            raise HTTPException(404, UNPLUGGED)
        made, media = views.full(path, ref.fingerprint, views_dir)
        return FileResponse(made, media_type=media, headers={"Cache-Control": FOREVER})

    _files(api, find, launcher, views_dir)


def _files(api: FastAPI, find: _Finder, launcher: views.Launcher, views_dir: Path) -> None:
    @api.get("/media/{item_id}/video")
    def video(item_id: int) -> Response:
        path = find.file(item_id)
        return FileResponse(path, media_type=views.video_type(path))

    @api.get("/media/{item_id}/download")
    def download(item_id: int, size: int | None = None) -> Response:
        """The original; with size=2048 a photo made smaller to share (a video is always the original)."""
        ref, path = find(item_id)
        if path is None:
            raise HTTPException(404, UNPLUGGED)
        if size is None or ref.kind == "video":
            return FileResponse(path, filename=path.name)
        if size != views.SHARE_SIZE:
            raise HTTPException(404, "No such size.")
        made = views.share_copy(path, ref.fingerprint, views_dir)
        return FileResponse(made, media_type="image/jpeg", filename=path.stem + ".jpg")

    @api.post("/api/item/{item_id}/open")
    def open_item(request: Request, item_id: int) -> dict:
        owner_only(request)
        launcher.open(find.file(item_id))
        return {"ok": True}

    @api.post("/api/item/{item_id}/show")
    def show_item(request: Request, item_id: int) -> dict:
        owner_only(request)
        launcher.show(find.file(item_id))
        return {"ok": True}


def _page(api: FastAPI, web_dir: Path | None) -> None:
    serve_page(api, web_dir, "HomePix", reserved=("api/", "thumbs/", "media/"))
