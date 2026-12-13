# SPDX-License-Identifier: AGPL-3.0-or-later
"""Moving this computer between the home Wi-Fi and a reset camera's own setup Wi-Fi, during setup. On Linux with
NetworkManager, nmcli does it (arguments go straight to the program, no shell, so odd network names can't run
anything); elsewhere the person switches by hand and setup waits until it sees the camera (or the home network)
answer. Ported from the old homeview."""

import contextlib
import re
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass

SETUP_PROFILE = "homeview-camera-setup"


class SwitchError(Exception):
    """In words for the page."""


def split_terse(line: str) -> list[str]:
    """One line of `nmcli -t`: fields split by ':', with '\\:' and '\\\\' escaped."""
    fields, cur, i = [], "", 0
    while i < len(line):
        ch = line[i]
        if ch == "\\" and i + 1 < len(line):
            cur += line[i + 1]
            i += 2
            continue
        if ch == ":":
            fields.append(cur)
            cur = ""
        else:
            cur += ch
        i += 1
    fields.append(cur)
    return fields


@dataclass
class Visible:
    ssid: str
    signal: int
    security: str


def parse_wifi_list(out: str) -> list[Visible]:
    best: dict[str, Visible] = {}
    for line in out.splitlines():
        if not line.strip():
            continue
        parts = split_terse(line) + ["", "", ""]
        ssid, signal, security = parts[0], parts[1], parts[2]
        if not ssid:
            continue
        n = Visible(ssid, int(signal) if signal.isdigit() else 0, security)
        if ssid not in best or n.signal > best[ssid].signal:
            best[ssid] = n
    return sorted(best.values(), key=lambda n: -n.signal)


def looks_like_camera(ssid: str) -> bool:
    return bool(re.search(r"(?i)kasa|tp-?link|camera|\bcam\b|^kc\d", ssid))


class Manual:
    auto = False

    def join_camera(self) -> str | None:
        return None

    def return_home(self) -> None:
        pass


class Nmcli:
    auto = True

    def __init__(self, home: str, settle: float = 3.0):
        self.home = home
        self.settle = settle

    def _run(self, *args: str, timeout: float = 60) -> str:
        return subprocess.run(["nmcli", *args], capture_output=True, text=True, timeout=timeout, check=True).stdout

    def join_camera(self) -> str | None:
        try:
            networks = parse_wifi_list(
                self._run("-t", "-f", "SSID,SIGNAL,SECURITY", "device", "wifi", "list", "--rescan", "yes", timeout=30)
            )
        except (subprocess.SubprocessError, OSError) as e:
            raise SwitchError("This computer couldn't look for Wi-Fi networks.") from e
        pick = next((n for n in networks if looks_like_camera(n.ssid) and not n.security), None)
        if pick is None:
            raise SwitchError("No camera Wi-Fi is in range. Check the camera is reset and close by.")
        self._delete_profile()
        try:
            self._run("device", "wifi", "connect", pick.ssid, "name", SETUP_PROFILE)
        except (subprocess.SubprocessError, OSError) as e:
            raise SwitchError(f"This computer couldn't join the camera's Wi-Fi ({pick.ssid}).") from e
        time.sleep(self.settle)
        return pick.ssid

    def return_home(self) -> None:
        try:
            self._run("connection", "up", self.home)
        except (subprocess.SubprocessError, OSError) as e:
            raise SwitchError(f"This computer couldn't rejoin {self.home}. Rejoin it by hand.") from e
        finally:
            self._delete_profile()
        time.sleep(self.settle)

    def _delete_profile(self) -> None:
        with contextlib.suppress(subprocess.SubprocessError, OSError):
            self._run("connection", "delete", SETUP_PROFILE, timeout=20)


def switcher() -> Manual | Nmcli:
    """nmcli when this computer is on Wi-Fi through NetworkManager, otherwise by hand."""
    if not sys.platform.startswith("linux") or shutil.which("nmcli") is None:
        return Manual()
    try:
        out = subprocess.run(["nmcli", "-t", "-f", "NAME,TYPE", "connection", "show", "--active"],
                             capture_output=True, text=True, timeout=10, check=True).stdout  # fmt: skip
    except (subprocess.SubprocessError, OSError):
        return Manual()
    for line in out.splitlines():
        name, kind = (split_terse(line) + [""])[:2]
        if name and kind == "802-11-wireless" and name != SETUP_PROFILE:
            return Nmcli(name)
    return Manual()
