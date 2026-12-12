# SPDX-License-Identifier: AGPL-3.0-or-later
"""Serves homedocs for the browser tests (apps/homedocs/web/playwright.config.ts): the real app, the first run
already done, no models (the engine works without them) but a stand-in chat model with set replies, a
throwaway data folder, no tray, no Tailscale."""

import json
import os

import uvicorn
from fakes import FakeChat  # (tests/, beside this file)

from home_core.launch import LaunchContext
from home_core.places import Places
from homedocs_server.__main__ import WEB_DIR
from homedocs_server.app import create_app
from homedocs_server.engine import ROLES, Engine
from homedocs_server.settings import Settings

PORT = int(os.environ.get("HOMEDOCS_E2E_PORT", "47262"))


def reply(system: str, user: str) -> str:
    """The stand-in's replies: a question with two parts is split; the written answer is one sentence from
    the lease and one made up (so the page marks it)."""
    if "return JSON only" in system:
        parts = ["When does the lease start?", "Where is the router password?"] if "router" in user else []
        return json.dumps({"parts": parts, "about": None})
    return "The lease starts on the first of March. Parking is free on Sundays."


def main() -> None:
    places = Places("homedocs")
    ctx = LaunchContext(places=places, helper=None, secret="e2e", port=PORT, tailnet_host=lambda: None)
    settings = Settings.load(places.data_dir / "settings.json")
    settings.first_run_done = True
    settings.save()
    engine = Engine(
        places.data_dir,
        settings.folders,
        settings.left_out,
        models={**dict.fromkeys(ROLES), "chat": FakeChat(reply, 0.02)},
    )
    app = create_app(ctx, WEB_DIR, engine=engine, settings=settings)
    uvicorn.run(app, host="127.0.0.1", port=PORT, log_level="warning")


if __name__ == "__main__":
    main()
