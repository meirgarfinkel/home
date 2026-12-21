# SPDX-License-Identifier: AGPL-3.0-or-later
"""homedocs' server: the question API, the settings and status routes, and the web pages, behind the gatekeeper
(ADR 0011): the computer's own browser, and the phone over Tailscale."""

from pathlib import Path

from fastapi import FastAPI
from starlette.types import ASGIApp

from home_core import setup, update_api
from home_core.gatekeeper import Gatekeeper
from home_core.launch import LaunchContext
from home_core.pages import serve_page

from . import api, routes
from .engine import Engine
from .settings import Settings


def create_app(ctx: LaunchContext, web_dir: Path | None, *, engine: Engine, settings: Settings) -> ASGIApp:
    app: FastAPI = api.create_app(engine)
    routes.register(app, ctx, engine, settings)
    routes.register_pickers(app, engine, settings)
    routes.register_device(app, ctx, engine, settings)
    routes.register_models(app, engine)
    routes.register_documents(app, engine, settings)
    update_api.register(app, ctx.updates, "HomeDocs")
    setup.register(app, setup.SetupFlag(ctx.places.data_dir, lambda: settings.first_run_done))
    if settings.first_run_done:  # (what changed while the app was closed; then every few minutes)
        routes.start_index(engine)
    serve_page(app, web_dir, "HomeDocs")  # after the API's routes
    return Gatekeeper(app, secret=ctx.secret, port=lambda: ctx.port, tailnet_host=ctx.tailnet_host)
