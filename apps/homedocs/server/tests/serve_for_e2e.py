# SPDX-License-Identifier: AGPL-3.0-or-later
"""Serves homedocs for the browser tests (apps/homedocs/web/playwright.config.ts): the real app, the first run
already done, no models (the engine works without them), a throwaway data folder, no tray, no Tailscale."""

import os

import uvicorn

from home_core.launch import LaunchContext
from home_core.places import Places
from homedocs_server.__main__ import WEB_DIR
from homedocs_server.app import create_app
from homedocs_server.engine import ROLES, Engine
from homedocs_server.settings import Settings

PORT = int(os.environ.get("HOMEDOCS_E2E_PORT", "47262"))


def main() -> None:
    places = Places("homedocs")
    ctx = LaunchContext(places=places, helper=None, secret="e2e", port=PORT, tailnet_host=lambda: None)
    settings = Settings.load(places.data_dir / "settings.json")
    settings.first_run_done = True
    settings.save()
    engine = Engine(places.data_dir, settings.folders, settings.left_out, models=dict.fromkeys(ROLES))
    app = create_app(ctx, WEB_DIR, engine=engine, settings=settings)
    uvicorn.run(app, host="127.0.0.1", port=PORT, log_level="warning")


if __name__ == "__main__":
    main()
