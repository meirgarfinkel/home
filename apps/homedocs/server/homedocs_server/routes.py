# SPDX-License-Identifier: AGPL-3.0-or-later
"""homedocs' settings and status routes: the folders searched, what's left out, the library's state, and the
first run. Changing anything is the computer's owner only (a phone can ask and see, never change the folders);
the status is open to both, as homepix's."""

import logging
import os
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Query, Request
from pydantic import BaseModel, StringConstraints
from starlette.concurrency import run_in_threadpool
from starlette.responses import FileResponse, Response

from home_core import autostart
from home_core.folders import PickerUnavailable, pick_folder
from home_core.gatekeeper import require_owner, visitor_view
from home_core.helper import phone_view
from home_core.launch import LaunchContext, start_command
from home_core.qr import qr_svg

from . import keeper
from .download import Downloader
from .engine import Engine
from .settings import ADDED_FOLDER, Settings
from .upload import Upload, known_hashes

log = logging.getLogger("homedocs.routes")
APP_NAME = "homedocs"
# What a document is sent as, from its suffix (config.FILE_TYPES' kinds)
MEDIA_TYPES = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".md": "text/markdown; charset=utf-8",
    ".markdown": "text/markdown; charset=utf-8",
    ".txt": "text/plain; charset=utf-8",
}
# The HomeDocs phone app's APKs, newest first.
APP_DOWNLOAD = "https://github.com/meirgarfinkel/home/releases?q=homedocs-android"
MODULE = "homedocs_server"
PathText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4096)]


class OnBody(BaseModel):
    on: bool


class PathBody(BaseModel):
    path: PathText


def owner_only(request: Request) -> None:
    require_owner(request, "Only on the computer homedocs runs on.")


def start_index(engine: Engine) -> None:
    """Index in the background now (the keeper also does every few minutes); the page shows the library's state as
    it moves on."""
    keeper.keep(engine).nudge()


def _norm(path: str) -> str:
    return os.path.abspath(os.path.expanduser(path))


def _sync(
    engine: Engine, settings: Settings, folders: list[str] | None = None, left_out: list[str] | None = None
) -> None:
    if folders is not None:
        settings.folders = folders
    if left_out is not None:
        settings.left_out = left_out
    engine.folders, engine.left_out = list(settings.folders), list(settings.left_out)
    settings.save()


def _add(engine: Engine, settings: Settings, path: str) -> None:
    path = _norm(path)
    if path not in settings.folders:
        _sync(engine, settings, folders=[*settings.folders, path])
        start_index(engine)


def _settings_view(engine: Engine, settings: Settings) -> dict:
    return {
        "folders": settings.folders,
        "left_out": settings.left_out,
        "start_with_computer": autostart.enabled(APP_NAME),
        "first_run_done": settings.first_run_done,
        "added_folder": str(engine.lib.data_dir / ADDED_FOLDER),
    }


def register(api: FastAPI, ctx: LaunchContext, engine: Engine, settings: Settings) -> None:
    """Adds the settings and status routes to `api`."""

    @api.get("/api/status")
    def status() -> dict:
        host = ctx.tailnet_host()
        return {"first_run_done": settings.first_run_done, "tailnet_url": f"https://{host}/" if host else None}

    @api.get("/api/settings")
    def get_settings() -> dict:
        return _settings_view(engine, settings)

    @api.post("/api/folders")
    def add_folder(body: PathBody, request: Request) -> dict:
        owner_only(request)
        path = _norm(body.path)
        if not os.path.isdir(path):
            raise HTTPException(400, "That folder isn't there.")
        _add(engine, settings, path)
        return _settings_view(engine, settings)

    @api.delete("/api/folders")
    def remove_folder(body: PathBody, request: Request) -> dict:
        owner_only(request)
        path = _norm(body.path)
        _sync(engine, settings, folders=[f for f in settings.folders if f != path])
        return _settings_view(engine, settings)

    @api.post("/api/left-out")
    def leave_out(body: PathBody, request: Request) -> dict:
        owner_only(request)
        path = _norm(body.path)
        if path not in settings.left_out:
            _sync(engine, settings, left_out=[*settings.left_out, path])
        return _settings_view(engine, settings)

    @api.delete("/api/left-out")
    def bring_back(body: PathBody, request: Request) -> dict:
        owner_only(request)
        path = _norm(body.path)
        _sync(engine, settings, left_out=[p for p in settings.left_out if p != path])
        start_index(engine)
        return _settings_view(engine, settings)

    @api.post("/api/first-run/done")
    def first_run_done(request: Request) -> dict:
        owner_only(request)
        added = str(engine.lib.data_dir / ADDED_FOLDER)
        os.makedirs(added, exist_ok=True)
        if added not in settings.folders:
            settings.folders = [*settings.folders, added]
        settings.first_run_done = True
        _sync(engine, settings, folders=settings.folders)
        start_index(engine)
        return _settings_view(engine, settings)

    @api.get("/api/library")
    def library() -> dict:
        return library_view(engine)


def library_view(engine: Engine) -> dict:
    """What the Library page shows: files by state, the unreadable ones with their reasons, the passages."""
    db = engine.lib.db
    rows = db.execute("SELECT path, status, error, offline FROM files").fetchall()
    counts = {"indexed": 0, "pending": 0, "failed": 0, "skipped": 0, "offline": 0}
    unreadable = []
    for path, st, error, offline in rows:
        counts["offline"] += bool(offline)
        if st in counts:
            counts[st] += 1
        if st in ("failed", "skipped"):
            unreadable.append({"path": path, "name": Path(path).name, "why": error or ""})
    passages = db.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
    return {"files": counts, "unreadable": unreadable, "passages": passages}


def register_pickers(api: FastAPI, engine: Engine, settings: Settings) -> None:
    """Choosing folders the way people always do: the computer's own folder window (as homepix)."""

    @api.post("/api/folders/pick")
    def pick(request: Request) -> dict:
        """Opens the computer's own folder window (as homepix does); the chosen folder is added."""
        owner_only(request)
        chosen = pick_folder("Add a folder to HomeDocs")  # blocks while the window is open (a worker thread)
        if isinstance(chosen, PickerUnavailable):
            return {"result": "unavailable", "message": chosen.reason, **_settings_view(engine, settings)}
        if chosen is None:
            return {"result": "cancelled", **_settings_view(engine, settings)}
        _add(engine, settings, str(chosen))
        return {"result": "added", **_settings_view(engine, settings)}

    @api.post("/api/left-out/pick")
    def pick_left_out(request: Request) -> dict:
        """Opens the computer's folder window to choose a folder inside a searched one, to leave out."""
        owner_only(request)
        chosen = pick_folder("Leave out a folder")
        if isinstance(chosen, PickerUnavailable):
            return {"result": "unavailable", "message": chosen.reason, **_settings_view(engine, settings)}
        if chosen is None:
            return {"result": "cancelled", **_settings_view(engine, settings)}
        path = _norm(str(chosen))
        if not any(path != f and path.startswith(f.rstrip(os.sep) + os.sep) for f in settings.folders):
            return {"result": "unavailable", "message": "Choose a folder inside one HomeDocs searches.",
                    **_settings_view(engine, settings)}  # fmt: skip
        if path not in settings.left_out:
            _sync(engine, settings, left_out=[*settings.left_out, path])
        return {"result": "left-out", **_settings_view(engine, settings)}


def register_device(api: FastAPI, ctx: LaunchContext, engine: Engine, settings: Settings) -> None:
    """The tailnet QR code for the phone, and Start with this computer (the tray's item, the same switch)."""

    @api.get("/api/me")
    def me(request: Request) -> dict:
        return visitor_view(request)

    @api.get("/api/phone")
    def phone(request: Request) -> dict:
        """Tailscale's state for "Use on your phone": signing in once, then the address (ADR 0017)."""
        owner_only(request)
        if ctx.helper is None:
            return {"state": "error", "signInUrl": None, "address": None,
                    "message": "Tailscale isn't part of this copy of HomeDocs."}  # fmt: skip
        return phone_view(ctx.helper.status)

    @api.get("/api/qr")
    def qr(which: Literal["address", "connect", "app"] = Query("address", alias="for")) -> Response:
        """A QR code for the phone's camera: the HomeDocs app's download (app), the code the app scans to connect
        (connect, homedocs://connect?host=…), or the tailnet address for a phone's browser (address). The last
        two wait for Tailscale (409)."""
        if which == "app":
            return Response(qr_svg(APP_DOWNLOAD), media_type="image/svg+xml")
        host = ctx.tailnet_host()
        if not host:
            raise HTTPException(409, "HomeDocs isn't on Tailscale yet.")
        target = f"homedocs://connect?host={host}" if which == "connect" else f"https://{host}/"
        return Response(qr_svg(target), media_type="image/svg+xml")

    @api.put("/api/start-with-computer")
    def start_with_computer(body: OnBody, request: Request) -> dict:
        owner_only(request)
        autostart.set(APP_NAME, start_command(MODULE), body.on)
        return _settings_view(engine, settings)


def register_models(api: FastAPI, engine: Engine) -> None:
    """The first run's model download: start it (the owner's), and its progress for the page to show."""
    downloader = Downloader(engine.chosen_specs(), on_done=engine.load_missing_models)

    @api.get("/api/models")
    def models_status() -> dict:
        return downloader.status()

    @api.post("/api/models/download")
    def start_download(request: Request) -> dict:
        owner_only(request)
        downloader.start()
        return downloader.status()


def register_documents(api: FastAPI, engine: Engine, settings: Settings) -> None:
    """Documents added from a phone or the computer: the raw file is the request body, streamed to disk.
    Anyone who can reach homedocs (the computer or the tailnet, as the gatekeeper lets them) may add one."""

    @api.get("/api/file/{file_id}")
    def open_document(file_id: int) -> FileResponse:
        """A quote's document, to open (the open-source design): by its number in the index, never a path from
        the page, so only what HomeDocs has read is sent, to whoever the gatekeeper lets in. Shown in the browser
        where it can be (a PDF, text); a Word file is downloaded."""
        row = engine.lib.db.execute("SELECT path, offline FROM files WHERE id = ?", (file_id,)).fetchone()
        path = Path(row[0]) if row else None
        if path is None or row[1] or not path.is_file():
            raise HTTPException(404, "This document isn't here now.")
        kind = MEDIA_TYPES.get(path.suffix.lower(), "application/octet-stream")
        return FileResponse(path, media_type=kind, filename=path.name, content_disposition_type="inline")

    @api.post("/api/documents")
    async def add_document(request: Request, name: str = Query(max_length=1000)) -> dict:
        added = engine.lib.data_dir / ADDED_FOLDER
        up = await run_in_threadpool(Upload, added, name)
        async for chunk in request.stream():
            if not await run_in_threadpool(up.write, chunk):
                break
        known = await run_in_threadpool(known_hashes, engine.lib.db)
        result = await run_in_threadpool(up.finish, known) if up.refused is None else up.refused
        if result["status"] == "saved":
            if str(added) not in settings.folders:
                _sync(engine, settings, folders=[*settings.folders, str(added)])
            start_index(engine)
        return result
