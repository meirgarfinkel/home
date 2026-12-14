# SPDX-License-Identifier: AGPL-3.0-or-later
"""Each camera's pan and tilt, made from its settings when first used and made again when the camera changes (a
new address, a new login)."""

import threading

from .kasa.linkie import Linkie
from .kasa.ptz import KasaMover
from .onvif.device import Device, OnvifMover
from .ptz import Hold
from .settings import Camera


def kasa_client(cam: Camera) -> Linkie:
    return Linkie(cam.host, cam.username, cam.password, encoding=cam.encoding or None, cert_sha256=cam.cert_sha256)


def make_mover(cam: Camera):
    if cam.kind == "kasa":
        return KasaMover(kasa_client(cam))
    if cam.kind == "onvif":
        return OnvifMover(lambda: Device.connect(cam.host, cam.port, cam.username, cam.password), cam.profile_token)
    return None


class Holds:
    def __init__(self, make=make_mover):
        self._make = make
        self._holds: dict[str, tuple[tuple, Hold]] = {}
        self._lock = threading.Lock()

    def for_camera(self, cam: Camera) -> Hold | None:
        if not cam.ptz:
            return None
        key = (cam.kind, cam.host, cam.port, cam.username, cam.password, cam.encoding, cam.profile_token)
        with self._lock:
            have = self._holds.get(cam.id)
            if have is None or have[0] != key:
                mover = self._make(cam)
                if mover is None:
                    return None
                have = (key, Hold(mover))
                self._holds[cam.id] = have
            return have[1]
