# SPDX-License-Identifier: AGPL-3.0-or-later
"""Following a Kasa camera whose address changed (the router gave it a new one): every minute, a camera that
doesn't answer at its address is looked for on the network by its MAC, and taken at the new address only if its
certificate is the one saved at setup (a different device never gets the login)."""

import contextlib
import logging
import threading

from .kasa import discovery
from .kasa.linkie import fetch_fingerprint, normalize_fp
from .settings import Settings

log = logging.getLogger("homeview.follow")
EVERY = 60.0


def follow_once(settings: Settings, changed, port: int = 9999, api_port: int = 10443, targets=None) -> bool:
    """One look; True when a camera's address was changed."""
    moved = False
    for cam in [c for c in settings.cameras if c.kind == "kasa" and c.mac]:
        if discovery.cameras(1.5, [cam.host], port):
            continue
        for found in discovery.cameras(3.0, targets, port):
            if found.mac != cam.mac or found.host == cam.host:
                continue
            fp = ""
            with contextlib.suppress(OSError):
                fp = fetch_fingerprint(found.host, api_port)
            if cam.cert_sha256 and normalize_fp(fp) != normalize_fp(cam.cert_sha256):
                log.warning("a device with the camera's MAC answered with another certificate; not following it")
                continue
            log.info("the camera moved to a new address")
            cam.host = found.host
            moved = True
            break
    if moved:
        settings.save()
        changed()
    return moved


def start(settings: Settings, changed, stop: threading.Event) -> threading.Thread:
    def run() -> None:
        while not stop.wait(EVERY):
            try:
                follow_once(settings, changed)
            except OSError:
                log.info("couldn't look for the camera on the network")

    t = threading.Thread(target=run, name="follow-camera", daemon=True)
    t.start()
    return t
