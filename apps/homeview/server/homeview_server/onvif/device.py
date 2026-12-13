# SPDX-License-Identifier: AGPL-3.0-or-later
"""The ONVIF calls HomeView uses: device info, media profiles, the stream address, and pan and tilt; ported from
the old homeview. Every service address is pointed at the address the camera was reached by: cameras often name
another one, and the server never connects where a camera says."""

import time
from dataclasses import dataclass
from urllib.parse import urlsplit, urlunsplit

from ..ptz import Direction
from .soap import OnvifFault, Soap, child, children, escape, text

NS_DEVICE = "http://www.onvif.org/ver10/device/wsdl"
NS_MEDIA = "http://www.onvif.org/ver10/media/wsdl"
NS_PTZ = "http://www.onvif.org/ver20/ptz/wsdl"
NS_SCHEMA = "http://www.onvif.org/ver10/schema"
MAX_HEIGHT = 1080


@dataclass
class Profile:
    token: str
    name: str
    codec: str  # h264, h265 or other
    width: int
    height: int


def device_url(host: str, port: int) -> str:
    h = f"[{host}]" if ":" in host else host
    return f"http://{h}:{port}/onvif/device_service"


def _codec(encoding: str | None) -> str:
    e = (encoding or "").upper()
    return "h264" if e == "H264" else "h265" if e in ("H265", "HEVC") else "other"


def pick_profile(profiles: list[Profile]) -> Profile | None:
    """The stream to watch: the main (first) profile if it's 1080p or smaller, else the largest that is, else the
    smallest; on equal size H.264 (more browsers play it)."""
    playable = [p for p in profiles if p.codec in ("h264", "h265")]
    if not playable:
        return None
    if profiles[0] in playable and profiles[0].height <= MAX_HEIGHT:
        return profiles[0]
    fitting = [p for p in playable if p.height <= MAX_HEIGHT]
    if fitting:
        return sorted(fitting, key=lambda p: (-p.width * p.height, p.codec != "h264"))[0]
    return sorted(playable, key=lambda p: (p.width * p.height, p.codec != "h264"))[0]


def on_host(uri: str, host: str, default_port: int) -> str:
    """`uri` pointed at `host`, its port and path kept, any login in it dropped."""
    u = urlsplit(uri)
    h = f"[{host}]" if ":" in host and not host.startswith("[") else host
    port = u.port or (443 if u.scheme == "https" else default_port)
    return urlunsplit((u.scheme, f"{h}:{port}", u.path, u.query, ""))


class Device:
    def __init__(self, soap: Soap, host: str, media_url: str, ptz_url: str | None):
        self.soap, self.host, self.media_url, self.ptz_url = soap, host, media_url, ptz_url

    @classmethod
    def connect(cls, host: str, port: int, username: str, password: str) -> "Device":
        url = device_url(host, port)
        soap = Soap(url, username, password)

        def here(xaddr: str | None) -> str | None:
            return on_host(xaddr, host, 80) if xaddr else None

        media = ptz = None
        try:
            body = soap.call(url, f'<GetServices xmlns="{NS_DEVICE}"><IncludeCapability>false</IncludeCapability>'
                                  "</GetServices>")  # fmt: skip
            for s in children(child(body, "GetServicesResponse"), "Service"):
                ns, xaddr = text(child(s, "Namespace")), here(text(child(s, "XAddr")))
                if ns == NS_MEDIA:
                    media = xaddr
                elif ns == NS_PTZ:
                    ptz = xaddr
        except OnvifFault:
            body = soap.call(url, f'<GetCapabilities xmlns="{NS_DEVICE}"><Category>All</Category></GetCapabilities>')
            caps = child(body, "GetCapabilitiesResponse", "Capabilities")
            media, ptz = here(text(child(caps, "Media", "XAddr"))), here(text(child(caps, "PTZ", "XAddr")))
        if not media:
            raise OnvifFault("NoMediaService", "The camera has no ONVIF media service")
        return cls(soap, host, media, ptz)

    def info(self) -> dict:
        r = child(self.soap.call(self.soap.device_url, f'<GetDeviceInformation xmlns="{NS_DEVICE}"/>'),
                  "GetDeviceInformationResponse")  # fmt: skip
        return {k: text(child(r, k)) or "" for k in ("Manufacturer", "Model", "SerialNumber")}

    def profiles(self) -> list[Profile]:
        body = self.soap.call(self.media_url, f'<GetProfiles xmlns="{NS_MEDIA}"/>')
        out = []
        for p in children(child(body, "GetProfilesResponse"), "Profiles"):
            enc = child(p, "VideoEncoderConfiguration")
            out.append(Profile(p.get("token", ""), text(child(p, "Name")) or "", _codec(text(child(enc, "Encoding"))),
                               int(text(child(enc, "Resolution", "Width")) or 0),
                               int(text(child(enc, "Resolution", "Height")) or 0)))  # fmt: skip
        return out

    def stream_uri(self, token: str) -> str:
        body = self.soap.call(
            self.media_url,
            f'<GetStreamUri xmlns="{NS_MEDIA}"><StreamSetup><Stream xmlns="{NS_SCHEMA}">RTP-Unicast</Stream>'
            f'<Transport xmlns="{NS_SCHEMA}"><Protocol>RTSP</Protocol></Transport></StreamSetup>'
            f"<ProfileToken>{escape(token)}</ProfileToken></GetStreamUri>",
        )
        uri = text(child(body, "GetStreamUriResponse", "MediaUri", "Uri"))
        if not uri or not uri.lower().startswith("rtsp://"):
            raise OnvifFault("NoStreamUri", "The camera gave no stream address")
        return on_host(uri, self.host, 554)

    def _ptz(self, body: str) -> None:
        if not self.ptz_url:
            raise OnvifFault("NoPtz", "This camera doesn't pan or tilt")
        self.soap.call(self.ptz_url, body)

    def continuous_move(self, token: str, x: float, y: float) -> None:
        self._ptz(f'<ContinuousMove xmlns="{NS_PTZ}"><ProfileToken>{escape(token)}</ProfileToken><Velocity>'
                  f'<PanTilt xmlns="{NS_SCHEMA}" x="{x:g}" y="{y:g}"/></Velocity></ContinuousMove>')  # fmt: skip

    def relative_move(self, token: str, x: float, y: float) -> None:
        self._ptz(f'<RelativeMove xmlns="{NS_PTZ}"><ProfileToken>{escape(token)}</ProfileToken><Translation>'
                  f'<PanTilt xmlns="{NS_SCHEMA}" x="{x:g}" y="{y:g}"/></Translation></RelativeMove>')  # fmt: skip

    def stop(self, token: str) -> None:
        self._ptz(f'<Stop xmlns="{NS_PTZ}"><ProfileToken>{escape(token)}</ProfileToken><PanTilt>true</PanTilt>'
                  "<Zoom>false</Zoom></Stop>")  # fmt: skip


VECTOR = {"up": (0, 1), "down": (0, -1), "left": (-1, 0), "right": (1, 0)}
SPEED = 0.5
STEP = 0.1
STEP_EVERY = 0.6


class OnvifMover:
    """ContinuousMove while held, Stop when let go; a camera that refuses ContinuousMove gets RelativeMove steps,
    again on each repeat."""

    def __init__(self, connect, token: str):
        self._connect = connect  # (opens the Device when first needed: the camera may be away at start-up)
        self._device: Device | None = None
        self.token = token
        self.steps_only = False
        self._last_step = 0.0

    @property
    def device(self) -> Device:
        if self._device is None:
            self._device = self._connect()
        return self._device

    def start(self, direction: Direction) -> None:
        x, y = VECTOR[direction]
        if not self.steps_only:
            try:
                self.device.continuous_move(self.token, x * SPEED, y * SPEED)
                return
            except OnvifFault:
                self.steps_only = True
        self._step(direction)

    def renew(self, direction: Direction) -> None:
        if self.steps_only and time.monotonic() - self._last_step >= STEP_EVERY:
            self._step(direction)

    def _step(self, direction: Direction) -> None:
        self._last_step = time.monotonic()
        x, y = VECTOR[direction]
        self.device.relative_move(self.token, x * STEP, y * STEP)

    def stop(self) -> None:
        if not self.steps_only:
            self.device.stop(self.token)
