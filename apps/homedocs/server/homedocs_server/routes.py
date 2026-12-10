# SPDX-License-Identifier: AGPL-3.0-or-later
"""homedocs' settings and status routes: the folders searched, what's left out, the library's state, and the
first run. Changing anything is the computer's owner only (a phone can ask and see, never change the folders);
the status is open to both, as homepix's."""

import logging
import os
import threading
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query, Request
from pydantic import BaseModel, StringConstraints
from starlette.concurrency import run_in_threadpool

from home_core.gatekeeper import visitor
from home_core.launch import LaunchContext

from .engine import Engine
from .settings import ADDED_FOLDER, Settings
from .upload import Upload, known_hashes

log = logging.getLogger("homedocs.routes")
PathText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4096)]


class PathBody(BaseModel):
    path: PathText


def owner_only(request: Request) -> None:
    if visitor(request).kind != "owner":
        raise HTTPException(403, "Only on the computer homedocs runs on.")


def start_index(engine: Engine) -> None:
    """Index in the background; the page shows the library's state as it moves on."""

    def run() -> None:
        try:
            engine.index()
        except Exception:  # noqa: BLE001 - logged; the next start indexes again
            log.exception("indexing failed")

    threading.Thread(target=run, daemon=True).start()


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


def _settings_view(engine: Engine, settings: Settings) -> dict:
    return {
        "folders": settings.folders,
        "left_out": settings.left_out,
        "start_with_computer": settings.start_with_computer,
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
        if path not in settings.folders:
            _sync(engine, settings, folders=[*settings.folders, path])
            start_index(engine)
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


def register_documents(api: FastAPI, engine: Engine, settings: Settings) -> None:
    """Documents added from a phone or the computer: the raw file is the request body, streamed to disk.
    Anyone who can reach homedocs (the computer or the tailnet, as the gatekeeper lets them) may add one."""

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
