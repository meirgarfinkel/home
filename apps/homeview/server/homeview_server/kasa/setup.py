# SPDX-License-Identifier: AGPL-3.0-or-later
"""Setting up a new or reset Kasa camera without the Kasa app, ported from the old homeview (verified there on a
factory-reset KC410S: setup login admin/admin, key_index left out of set_uplink, set_bind with the password as typed).

The camera can't reach the internet while it broadcasts its own setup Wi-Fi, so setup is two phases, as the Kasa
app does it: on the camera's Wi-Fi, log in, scan, send the home Wi-Fi (set_uplink); then on the home network, name
it, set its clock, mark setup done and, only if wanted, link it to a TP-Link account (set_bind), last, since
linking changes the login the camera takes."""

import contextlib
import os
import re
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from .credentials import encode_password
from .linkie import CameraAuthError, Linkie, LinkieError

PARAMETER_ERROR = -31006  # "The parameter [name] error."
KEY_INDEX_OPTIONS: list = [None, "1", 1]


@dataclass
class Login:
    label: str  # (shown; never the password)
    username: str
    password: str


def setup_logins(account: tuple[str, str] | None = None) -> list[Login]:
    """Logins a camera that isn't linked yet takes (a reset KC410S: admin/admin). Short on purpose: a camera may
    lock out repeated failures."""
    out = [Login("admin / admin", "admin", "admin"), Login("admin / (blank)", "admin", "")]
    if account:
        out.append(Login("your TP-Link account", *account))
    return out


def find_working_login(host: str, logins: list[Login], port: int = 10443, c_opt=None) -> tuple[Login, Linkie] | None:
    for login in logins:
        client = Linkie(host, login.username, login.password, port=port, c_opt=c_opt)
        try:
            client.call("cloud", "get_info")
            return login, client
        except CameraAuthError:
            continue
    return None


def is_linked(client: Linkie) -> bool:
    return client.call("cloud", "get_info").get("binded") is True


@dataclass
class Network:
    ssid: str
    band: str
    rssi: int | None
    wpa_mode: str
    encryption: str
    open: bool

    def view(self) -> dict:
        return {"ssid": self.ssid, "signal": self.rssi, "open": self.open, "band": self.band}


def parse_ap_list(reply: dict) -> list[Network]:
    best: dict[str, Network] = {}
    for raw in reply.get("ap_info") or []:
        if not isinstance(raw, dict) or not (ssid := str(raw.get("ssid") or "")):
            continue
        wpa = str(raw.get("wpa_mode") or raw.get("auth") or "")
        rssi = raw.get("rssi") if isinstance(raw.get("rssi"), int) else None
        n = Network(ssid, str(raw.get("band") or "2G"), rssi, wpa, str(raw.get("encryption") or ""),
                    bool(re.fullmatch(r"(?i)(none|open)?", wpa)))  # fmt: skip
        prev = best.get(ssid)
        if prev is None or (rssi or -999) > (prev.rssi or -999):
            best[ssid] = n
    return sorted(best.values(), key=lambda n: -(n.rssi or -999))


def scan_wifi(client: Linkie, settle: float = 4.0) -> list[Network]:
    try:
        client.call("wireless", "set_start_scan", {"band": "2G", "scan_type": "normal"})
        time.sleep(settle)
    except LinkieError:
        pass  # (some firmware scans as part of get_ap_list)
    return parse_ap_list(client.call("wireless", "get_ap_list", {"band": "2G", "scan": True}))


def join_wifi(client: Linkie, ssid: str, passphrase: str, scanned: Network | None) -> dict:
    """Sends the home Wi-Fi; the camera then leaves its setup network. When the camera rejects one field by name,
    only that field is adjusted and the command sent again (a rejected command changes nothing on the camera).
    Returns the fields it took, without the passphrase."""
    open_ = not passphrase
    args: dict = {
        "ssid": ssid,
        "passphrase": passphrase,
        "band": scanned.band if scanned else "2G",
        "wpa_mode": (scanned.wpa_mode if scanned else "") or ("NONE" if open_ else "WPA2_PSK"),
        "encryption": (scanned.encryption if scanned else "") or ("NONE" if open_ else "AES"),
        "apply": True,
    }
    key_index, apply_separately = 0, False
    for _ in range(6):
        try:
            client.call("wireless", "set_uplink", args)
            if apply_separately:
                client.call("wireless", "set_apply_changes", {"delay": 1})
            return {k: v for k, v in args.items() if k != "passphrase"}
        except LinkieError as e:
            m = re.search(r"\[(\w+)\]", str(e)) if e.code == PARAMETER_ERROR else None
            name = m.group(1) if m else None
            if name == "key_index" and key_index + 1 < len(KEY_INDEX_OPTIONS):
                key_index += 1
                args["key_index"] = KEY_INDEX_OPTIONS[key_index]
            elif name == "apply" and not apply_separately:
                del args["apply"]
                apply_separately = True
            else:
                raise
    raise LinkieError("The camera kept refusing the Wi-Fi settings.", -1)


def local_zone() -> str:
    """This computer's IANA time zone, where it can be read ("" where it can't, as on Windows)."""
    if (tz := os.environ.get("TZ", "").lstrip(":")) and "/" in tz:
        return tz
    with contextlib.suppress(OSError):
        target = os.path.realpath("/etc/localtime")
        if "zoneinfo/" in target:
            return target.split("zoneinfo/", 1)[1]
    return ""


def camera_time_zone(zone: str, at: datetime | None = None) -> dict:
    """The camera's clock setting now: a fixed offset ("UTC+2:00") and the zone's name. The camera doesn't follow
    summer time by itself. An unknown zone takes this computer's own offset."""
    try:
        now = (at or datetime.now(UTC)).astimezone(ZoneInfo(zone))
    except (KeyError, ValueError):
        now, zone = (at or datetime.now(UTC)).astimezone(), zone or "UTC"
    offset = now.utcoffset()
    minutes = int(offset.total_seconds() // 60) if offset else 0
    sign = "-" if minutes < 0 else "+"
    h, m = divmod(abs(minutes), 60)
    return {"timezone": f"UTC{sign}{h}:{m:02d}", "area": zone}


@dataclass
class Finished:
    linked: bool
    warnings: list[str] = field(default_factory=list)


def finish_setup(client: Linkie, name: str, zone: str, account: tuple[str, str] | None) -> Finished:
    """On the home network: name, clock, time on the picture, setup done; then link to the account if wanted (a
    camera that refuses linking still works on its own, with its setup login)."""
    warnings: list[str] = []
    if name:
        client.call("system", "set_alias", {"value": name})
    for what, module, method, args in (
        ("clock", "dateTime", "set_time_zone", camera_time_zone(zone)),
        ("time on the picture", "OSD", "set_time_is_enable", {"value": "on"}),
    ):
        try:
            client.call(module, method, args)
        except LinkieError as e:
            warnings.append(f"{what}: {e}")
    client.call("system", "set_onboarding_status", {"value": "done"})
    if not account:
        return Finished(False, warnings)
    username, password = account
    last: LinkieError | None = None
    for value in (password, encode_password(password, "md5")):
        try:
            client.call("cloud", "set_bind", {"username": username, "password": value})
            return Finished(True, warnings)
        except LinkieError as e:
            last = e
    warnings.append(f"Linking to your account didn't work ({last}). The camera works without it.")
    return Finished(False, warnings)
