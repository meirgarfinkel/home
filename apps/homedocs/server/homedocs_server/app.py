# SPDX-License-Identifier: AGPL-3.0-or-later
"""homedocs' server: the question API, the settings and status routes, and the web pages, behind the gatekeeper
(ADR 0011): the computer's own browser, and the phone over Tailscale."""

from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.types import ASGIApp

from home_core.gatekeeper import Gatekeeper
from home_core.launch import LaunchContext

from . import api, routes
from .engine import Engine
from .settings import Settings


def create_app(ctx: LaunchContext, web_dir: Path | None, *, engine: Engine, settings: Settings) -> ASGIApp:
    app: FastAPI = api.create_app(engine)
    routes.register(app, ctx, engine, settings)
    routes.register_device(app, ctx, engine, settings)
    routes.register_models(app, engine)
    routes.register_documents(app, engine, settings)
    if web_dir is not None and web_dir.is_dir():
        app.mount("/", StaticFiles(directory=web_dir, html=True), name="web")  # after the API: /api wins
    return Gatekeeper(app, secret=ctx.secret, port=lambda: ctx.port, tailnet_host=ctx.tailnet_host)
