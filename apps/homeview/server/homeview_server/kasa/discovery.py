# SPDX-License-Identifier: AGPL-3.0-or-later
"""Finding Kasa cameras on the home network: an XOR-obfuscated get_sysinfo sent to UDP 9999, which cameras answer
without a login. The answer also says how the camera wants its password encoded (c_opt) before any login is sent.
Only addresses on the home network count: a login is never sent anywhere else."""

import contextlib
import ipaddress
import socket
import time
from dataclasses import dataclass, field

from .cipher import decrypt_json, encrypt_json

PORT = 9999
BROADCAST = "255.255.255.255"


@dataclass
class Found:
    host: str
    alias: str
    model: str
    type: str
    mac: str
    device_id: str
    sysinfo: dict = field(repr=False, default_factory=dict)

    @property
    def is_camera(self) -> bool:
        return "IPCAMERA" in self.type.upper()

    def view(self) -> dict:
        return {"host": self.host, "name": self.alias or self.model or "Kasa camera", "model": self.model}


def is_home_address(host: str) -> bool:
    """A private (home network, or this computer's own) address: a camera's login goes nowhere else."""
    try:
        ip = ipaddress.ip_address(host.strip("[]"))
    except ValueError:
        return False
    return ip.is_private and not ip.is_unspecified and not ip.is_multicast


def parse_reply(host: str, data: bytes) -> Found | None:
    try:
        reply = decrypt_json(data)
    except (ValueError, UnicodeDecodeError):
        return None
    info = (reply.get("system") or {}).get("get_sysinfo") if isinstance(reply, dict) else None
    if not isinstance(info, dict):
        return None
    sys_ = info.get("system") if isinstance(info.get("system"), dict) else info  # (cameras nest one level deeper)
    return Found(
        host=host,
        alias=str(sys_.get("alias") or ""),
        model=str(sys_.get("model") or ""),
        type=str(sys_.get("type") or sys_.get("mic_type") or ""),
        mac=str(sys_.get("mac") or sys_.get("mic_mac") or "").lower(),
        device_id=str(sys_.get("deviceId") or ""),
        sysinfo=sys_,
    )


def discover(timeout: float = 3.0, targets: list[str] | None = None, port: int = PORT) -> list[Found]:
    """Kasa devices answering within `timeout` (broadcast, or only `targets`), home-network addresses only."""
    probe = encrypt_json({"system": {"get_sysinfo": {}}})
    found: dict[str, Found] = {}
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        s.bind(("", 0))
        s.settimeout(0.2)

        def send() -> None:
            for t in targets or [BROADCAST]:
                with contextlib.suppress(OSError):
                    s.sendto(probe, (t, port))

        send()
        resent = False
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if not resent and time.monotonic() > end - timeout / 2:
                send()  # (UDP is lossy: twice)
                resent = True
            try:
                data, (host, _) = s.recvfrom(65536)
            except TimeoutError:
                continue
            except OSError:
                break
            if not is_home_address(host):
                continue
            if (dev := parse_reply(host, data)) is not None:
                found[host] = dev
    return list(found.values())


def cameras(timeout: float = 3.0, targets: list[str] | None = None, port: int = PORT) -> list[Found]:
    return [d for d in discover(timeout, targets, port) if d.is_camera]
