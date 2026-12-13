# SPDX-License-Identifier: AGPL-3.0-or-later
"""Setting up a camera (the first run, and Settings → Set up a camera), on the computer only:

- a Kasa camera already working in the Kasa app: the Kasa email and password; the camera is found on the network;
- a new or reset Kasa camera, linked to a TP-Link account or not (the onboarding job, kasa/onboarding.py);
- another brand: cameras found on the network (ONVIF), or a typed stream address, and the camera's login.

Each check talks to the camera before anything is saved; the login is kept in homeview's settings and go2rtc's
config only. Failures are answered in words, never logged with a login."""

import contextlib
import logging
import time
from collections.abc import Callable
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, StringConstraints

from home_core.gatekeeper import require_owner

from .kasa import discovery as kasa_discovery
from .kasa.linkie import CameraAuthError, CameraUnreachable, Linkie, LinkieError, fetch_fingerprint
from .kasa.onboarding import Onboarding, Saved, WrongStep
from .kasa.ptz import has_ptz
from .kasa.wifi import switcher
from .onvif import discovery as onvif_discovery
from .onvif.device import Device, pick_profile
from .onvif.rtsp import RtspError, clean_url, describe
from .onvif.soap import OnvifAuthError, OnvifFault, OnvifUnreachable
from .settings import Camera, Settings, new_id

log = logging.getLogger("homeview.setup")
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=256)]
Secret = Annotated[str, StringConstraints(max_length=256)]
Name = Annotated[str, StringConstraints(strip_whitespace=True, max_length=60)]

MESSAGES = {
    "bad-address": "That isn't a camera address on your home network.",
    "camera-login": "The camera didn't accept that username or password.",
    "no-answer": "No answer from the camera. Check it's set up in its own app and on your Wi-Fi.",
    "onvif-off": "Something answered at that address, but not a camera with ONVIF turned on.",
    "video-format": "This camera's video isn't a kind a browser can play (H.264 or H.265).",
}
STATUS = {"bad-address": 400, "camera-login": 401, "no-answer": 504, "onvif-off": 502, "video-format": 422}


def _fail(code: str):
    raise HTTPException(STATUS[code], MESSAGES[code])


class KasaLogin(BaseModel):
    username: Text
    password: Secret
    host: Annotated[str, StringConstraints(strip_whitespace=True, max_length=253)] = ""


class NewKasa(BaseModel):
    mode: Literal["account", "local"]
    username: Annotated[str, StringConstraints(strip_whitespace=True, max_length=256)] = ""
    password: Secret = ""


class OtherCamera(BaseModel):
    host: Annotated[str, StringConstraints(strip_whitespace=True, max_length=253)] = ""
    port: int = 80
    rtsp_url: Annotated[str, StringConstraints(strip_whitespace=True, max_length=1024)] = ""
    username: Annotated[str, StringConstraints(max_length=256)] = ""
    password: Secret = ""
    name: Name = ""


class Wiring:
    """What setup needs from the rest of the app: the settings, what to do once a camera is saved, how long to look
    (tests shorten it), and where the camera's API and discovery answer (tests point them at fakes)."""

    def __init__(self, settings: Settings, changed: Callable[[], None], zone: Callable[[], str]):
        self.settings, self.changed, self.zone = settings, changed, zone
        self.kasa_port = 10443
        self.kasa_discovery_port = 9999
        self.kasa_targets: list[str] | None = None
        self.onvif_targets: list[str] | None = None
        self.onvif_port = 3702
        self.search_seconds = 3.0
        self.switch = switcher
        self.onboarding: Onboarding | None = None
        self.onboarding_timing = None
        self.setup_addresses: list[str] | None = None

    def save(self, cam: Camera) -> dict:
        self.settings.add(cam)
        self.changed()
        return {"camera": cam.public()}


def owner_only(request: Request) -> None:
    require_owner(request, "Cameras are set up on the computer HomeView runs on.")


def _kasa_camera(w: Wiring, host: str, username: str, password: str, found=None) -> Camera:
    """Checks the login on the camera at `host` and makes its Camera (not saved)."""
    client = Linkie(host, username, password, port=w.kasa_port, c_opt=found.sysinfo.get("c_opt") if found else None)
    info = client.sysinfo()
    fp = fetch_fingerprint(host, w.kasa_port)
    name = str(info.get("alias") or (found.alias if found else "") or "Kasa camera")
    mac = str(info.get("mac") or (found.mac if found else "")).lower()
    linked = None
    with contextlib.suppress(LinkieError):
        linked = client.call("cloud", "get_info").get("binded")
    return Camera(id=new_id(), name=name, kind="kasa", host=host, username=username, password=password,
                  encoding=client.encoding or "", mac=mac, cert_sha256=fp, ptz=has_ptz(client),
                  local_only=linked is False)  # fmt: skip


def register(api: FastAPI, w: Wiring) -> None:
    @api.post("/api/setup/kasa/scan")
    def kasa_scan(request: Request) -> dict:
        owner_only(request)
        found = kasa_discovery.cameras(w.search_seconds, w.kasa_targets, w.kasa_discovery_port)
        return {"cameras": [f.view() for f in found]}

    @api.post("/api/setup/kasa/add")
    def kasa_add(body: KasaLogin, request: Request) -> dict:
        """A Kasa camera already working in the Kasa app: tried with this login, the one at `host` or each one
        found on the network until one takes it."""
        owner_only(request)
        if body.host:
            if not kasa_discovery.is_home_address(body.host):
                _fail("bad-address")
            found = kasa_discovery.cameras(1.5, [body.host], w.kasa_discovery_port)
            candidates = found or [None]
            hosts = [body.host]
        else:
            candidates = kasa_discovery.cameras(w.search_seconds, w.kasa_targets, w.kasa_discovery_port)
            hosts = [c.host for c in candidates]
            if not candidates:
                raise HTTPException(404, "No Kasa camera answered on this network. Check it's plugged in and on the "
                                         "same Wi-Fi as this computer.")  # fmt: skip
        refused = False
        for host, found in zip(hosts, candidates, strict=False):
            try:
                cam = _kasa_camera(w, host, body.username, body.password, found)
            except CameraAuthError:
                refused = True
                continue
            except (CameraUnreachable, LinkieError, OSError):
                continue
            return w.save(cam)
        if refused:
            raise HTTPException(401, "The camera didn't accept that email and password. Use the ones you sign in to "
                                     "the Kasa app with.")  # fmt: skip
        _fail("no-answer")

    register_new_kasa(api, w)
    register_other(api, w)


def register_new_kasa(api: FastAPI, w: Wiring) -> None:
    """The onboarding job for a new or reset Kasa camera: start it, see it, answer it, cancel it."""

    @api.post("/api/setup/kasa/new")
    def kasa_new(body: NewKasa, request: Request) -> dict:
        owner_only(request)
        if w.onboarding and w.onboarding.status()["phase"] not in ("done", "failed"):
            raise HTTPException(409, "A camera setup is already running. Cancel it first.")
        if body.mode == "account" and not (body.username and body.password):
            raise HTTPException(400, "Type the email and password of your TP-Link account.")

        def saved(s: Saved) -> None:
            w.save(Camera(id=new_id(), name=s.name, kind="kasa", host=s.host, username=s.username,
                          password=s.password, encoding=s.encoding, mac=s.mac, cert_sha256=s.cert_sha256,
                          ptz=_ptz_of(w, s), local_only=not s.linked))  # fmt: skip

        account = (body.username, body.password) if body.mode == "account" else None
        w.onboarding = Onboarding(body.mode, account, w.switch(), saved, w.zone(),
                                  setup_addresses=w.setup_addresses, api_port=w.kasa_port,
                                  discovery_port=w.kasa_discovery_port, discovery_targets=w.kasa_targets,
                                  timing=w.onboarding_timing)  # fmt: skip
        return w.onboarding.status()

    @api.get("/api/setup/kasa/new")
    def kasa_new_status(request: Request) -> dict:
        owner_only(request)
        if w.onboarding is None:
            raise HTTPException(404, "No camera setup is running.")
        return w.onboarding.status()

    @api.post("/api/setup/kasa/new/answer")
    def kasa_new_answer(body: dict, request: Request) -> dict:
        owner_only(request)
        if w.onboarding is None:
            raise HTTPException(404, "No camera setup is running.")
        try:
            w.onboarding.answer(body)
        except WrongStep as e:
            raise HTTPException(409, str(e)) from e
        time.sleep(0.05)  # (lets the job show its next step)
        return w.onboarding.status()

    @api.delete("/api/setup/kasa/new")
    def kasa_new_cancel(request: Request) -> dict:
        owner_only(request)
        if w.onboarding is None:
            raise HTTPException(404, "No camera setup is running.")
        w.onboarding.cancel()
        return w.onboarding.status()


def register_other(api: FastAPI, w: Wiring) -> None:
    @api.post("/api/setup/other/scan")
    def other_scan(request: Request) -> dict:
        owner_only(request)
        found = onvif_discovery.discover(w.search_seconds, w.onvif_targets, w.onvif_port)
        return {"cameras": [f.view() for f in found]}

    @api.post("/api/setup/other/add")
    def other_add(body: OtherCamera, request: Request) -> dict:
        owner_only(request)
        if body.rtsp_url:
            return w.save(_rtsp_camera(body))
        return w.save(_onvif_camera(body))


def _ptz_of(w: Wiring, s: Saved) -> bool:
    try:
        return has_ptz(Linkie(s.host, s.username, s.password, s.encoding or None, port=w.kasa_port))
    except (CameraAuthError, CameraUnreachable):
        return False


def _rtsp_camera(body: OtherCamera) -> Camera:
    try:
        url = clean_url(body.rtsp_url)
        describe(url, body.username, body.password)
    except RtspError as e:
        _fail(e.code)
    host = url.split("//", 1)[1].split("/", 1)[0].rsplit(":", 1)[0].strip("[]")
    return Camera(id=new_id(), name=body.name or "Camera", kind="rtsp", host=host, username=body.username,
                  password=body.password, rtsp_url=url)  # fmt: skip


def _onvif_camera(body: OtherCamera) -> Camera:
    if not body.host or not kasa_discovery.is_home_address(body.host):
        _fail("bad-address")
    try:
        dev = Device.connect(body.host, body.port, body.username, body.password)
        info = dev.info()
        profile = pick_profile(dev.profiles())
        if profile is None:
            _fail("video-format")
        url = dev.stream_uri(profile.token)
    except OnvifAuthError:
        _fail("camera-login")
    except OnvifUnreachable:
        _fail("no-answer")
    except (OnvifFault, ValueError):
        _fail("onvif-off")
    name = body.name or " ".join(x for x in (info.get("Manufacturer"), info.get("Model")) if x) or "Camera"
    return Camera(id=new_id(), name=name, kind="onvif", host=body.host, port=body.port, username=body.username,
                  password=body.password, rtsp_url=url, profile_token=profile.token,
                  ptz=dev.ptz_url is not None)  # fmt: skip
