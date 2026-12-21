# SPDX-License-Identifier: AGPL-3.0-or-later
"""homeview's server: the camera routes, setup and the web page, behind the gatekeeper (ADR 0011): the computer's
own browser, and the person's devices over Tailscale. go2rtc starts in the background for the saved cameras."""

import threading
from pathlib import Path

from fastapi import FastAPI
from starlette.types import ASGIApp

from home_core import update_api
from home_core.gatekeeper import Gatekeeper
from home_core.launch import LaunchContext
from home_core.pages import serve_page
from home_core.setup import SetupFlag
from home_core.setup import register as register_first_setup

from . import routes, setup_routes
from .cameras import Holds
from .go2rtc import Go2rtc
from .kasa.setup import local_zone
from .settings import Settings


def create_app(
    ctx: LaunchContext,
    web_dir: Path | None,
    *,
    settings: Settings,
    go2rtc: Go2rtc,
    holds: Holds | None = None,
    wiring: list | None = None,
) -> ASGIApp:
    """`wiring`, if given, receives setup's Wiring (tests point it at fake cameras)."""
    api = FastAPI(title="homeview")
    holds = holds or Holds()

    def changed() -> None:
        go2rtc.apply(settings.cameras)

    w = setup_routes.Wiring(settings, changed, local_zone)
    if wiring is not None:
        wiring.append(w)
    routes.register(api, ctx, settings, go2rtc, holds, changed)
    setup_routes.register(api, w)
    update_api.register(api, ctx.updates, "HomeView")
    register_first_setup(api, SetupFlag(ctx.places.data_dir, lambda: bool(settings.cameras)))
    serve_page(api, web_dir, "HomeView")  # after the API's routes
    threading.Thread(target=changed, name="go2rtc-start", daemon=True).start()
    return Gatekeeper(api, secret=ctx.secret, port=lambda: ctx.port, tailnet_host=ctx.tailnet_host)
