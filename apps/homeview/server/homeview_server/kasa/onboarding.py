# SPDX-License-Identifier: AGPL-3.0-or-later
"""Puts a new or reset Kasa camera on the home Wi-Fi, step by step, for the Setup page to drive; ported from the
old homeview's onboarding. The job runs by itself between the person's answers: status() says what it's doing or
waiting for, answer() moves it on.

Phases: reset-camera (waits for "the camera is reset") → join-camera-wifi → scanning → choose-wifi (waits for the
home Wi-Fi and its password) → sending → return-home → waiting-for-camera → finishing → done; or failed, with
where a retry starts. With an account (mode "account") the camera is linked to it at the end; without (mode
"local") it never is, and keeps its own setup login."""

import copy
import logging
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass

from .discovery import Found, cameras
from .linkie import CameraAuthError, CameraUnreachable, LinkieError, fetch_fingerprint
from .setup import Login, find_working_login, finish_setup, join_wifi, scan_wifi, setup_logins
from .wifi import Manual, Nmcli, SwitchError

log = logging.getLogger("homeview.onboarding")
SETUP_ADDRESSES = ["192.168.191.1", "192.168.0.1", "192.168.0.10"]  # (where the Kasa app expects a reset camera)


class Failed(Exception):
    """A failure whose message is for the person as it is."""


class WrongStep(Exception):
    pass


class _Stale(Exception):
    pass


@dataclass
class Saved:
    """What the job found, for the camera list."""

    host: str
    name: str
    username: str
    password: str
    encoding: str
    mac: str
    cert_sha256: str
    linked: bool


@dataclass
class Timing:
    camera_wifi: float = 0  # 0: by the switcher (30 s automatic, 10 min by hand)
    home: float = 0  # 0: 2 min automatic, 5 min by hand
    poll: float = 2.0
    scan_settle: float = 4.0
    discover: float = 2.5


class Onboarding:
    def __init__(
        self,
        mode: str,
        account: tuple[str, str] | None,
        switch: Manual | Nmcli,
        on_saved: Callable[[Saved], None],
        zone: str,
        setup_addresses: list[str] | None = None,
        api_port: int = 10443,
        discovery_port: int = 9999,
        discovery_targets: list[str] | None = None,
        timing: Timing | None = None,
    ):
        if mode == "account" and not (account and account[0] and account[1]):
            raise ValueError("Linking needs the TP-Link account's email and password.")
        self.mode, self.account, self.switch, self.on_saved, self.zone = mode, account, switch, on_saved, zone
        self.setup_addresses = setup_addresses or SETUP_ADDRESSES
        self.api_port, self.discovery_port, self.discovery_targets = api_port, discovery_port, discovery_targets
        self.timing = timing or Timing()
        self._lock = threading.Lock()
        self._gen = 0
        self._state: dict = {"phase": "reset-camera", "auto_wifi": switch.auto}
        self._retry_from = "reset-camera"
        self._on_camera_wifi = False
        self._cam: Found | None = None
        self._login: Login | None = None
        self._client = None
        self._networks: list = []
        self._wifi: tuple[str, str, str] | None = None

    # ---- the page's side ----

    def status(self) -> dict:
        with self._lock:
            return copy.deepcopy(self._state)

    def answer(self, a: dict) -> None:
        phase = self.status()["phase"]
        kind = a.get("type")
        if kind == "camera-reset" and phase == "reset-camera":
            self._run(self._join_and_scan)
        elif kind == "wifi" and phase == "choose-wifi":
            ssid = str(a.get("ssid") or "")
            if not ssid:
                raise WrongStep("Choose a Wi-Fi network.")
            self._wifi = (ssid, str(a.get("passphrase") or ""), str(a.get("name") or "").strip())
            self._run(self._send_and_finish)
        elif kind == "retry" and phase == "failed":
            if self._retry_from == "join-camera-wifi":
                self._run(self._join_and_scan)
            elif self._retry_from == "waiting-for-camera":
                self._run(self._wait_and_finish)
            else:
                self._set("reset-camera", keep=False)
        else:
            raise WrongStep("Setup isn't waiting for that now.")

    def cancel(self) -> None:
        if self.status()["phase"] in ("done", "failed"):
            return
        with self._lock:
            self._gen += 1
        self._set("failed", error={"message": "Setup was cancelled.", "retry_from": "reset-camera"})
        self._retry_from = "reset-camera"
        self._leave_camera_wifi()

    # ---- the job ----

    def _run(self, step: Callable[[int], None]) -> None:
        with self._lock:
            self._gen += 1
            gen = self._gen
        threading.Thread(target=self._guarded, args=(step, gen), name="kasa-onboarding", daemon=True).start()

    def _guarded(self, step, gen: int) -> None:
        try:
            step(gen)
        except _Stale:
            return
        except Exception as e:  # noqa: BLE001 - every failure ends in words on the page
            if gen != self._gen:
                return
            if isinstance(e, Failed | SwitchError):
                message = str(e)
            elif isinstance(e, CameraUnreachable):
                message = "The camera stopped answering. Check it's close by and plugged in, and try again."
            else:
                log.warning("camera setup failed: %s", type(e).__name__)
                message = "Setup didn't work this time. Try again."
            self._leave_camera_wifi()
            if gen == self._gen:
                self._set("failed", error={"message": message, "retry_from": self._retry_from})

    def _check(self, gen: int) -> None:
        if gen != self._gen:
            raise _Stale

    def _set(self, phase: str, keep: bool = True, **extra) -> None:
        with self._lock:
            kept = {k: self._state[k] for k in ("camera_wifi", "camera") if keep and k in self._state}
            self._state = {"phase": phase, "auto_wifi": self.switch.auto, **kept, **extra}

    def _leave_camera_wifi(self) -> None:
        if not self._on_camera_wifi:
            return
        self._on_camera_wifi = False
        try:
            self.switch.return_home()
        except SwitchError as e:
            log.warning("%s", e)

    def _wait(self, which: str) -> float:
        t = getattr(self.timing, which)
        if t:
            return t
        if which == "home":
            return 120 if self.switch.auto else 300
        return 30 if self.switch.auto else 600

    def _search(self, gen: int, match: Callable[[Found], bool], seconds: float, probes: list) -> Found | None:
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            started = time.monotonic()
            for targets in probes:
                found = [c for c in cameras(self.timing.discover, targets, self.discovery_port) if match(c)]
                self._check(gen)
                if found:
                    return found[0]
            time.sleep(max(0.0, min(self.timing.poll - (time.monotonic() - started), end - time.monotonic())))
            self._check(gen)
        return None

    def _join_and_scan(self, gen: int) -> None:
        self._retry_from = "join-camera-wifi"
        self._set("join-camera-wifi")
        network = self.switch.join_camera()
        self._check(gen)
        self._on_camera_wifi = self.switch.auto
        if network:
            self._set("join-camera-wifi", camera_wifi=network)
        probes = [self.discovery_targets] if self.discovery_targets else [None, self.setup_addresses]
        cam = self._search(gen, lambda c: True, self._wait("camera_wifi"), probes)
        if cam is None:
            raise Failed("No camera answered on this network. Is this computer on the camera's own Wi-Fi?")
        self._cam = cam
        self._set("join-camera-wifi", camera={"model": cam.model, "host": cam.host})
        # (the account's login is never tried on the camera's open setup network, where a look-alike could take it)
        found = find_working_login(cam.host, setup_logins(), self.api_port, cam.sysinfo.get("c_opt"))
        self._check(gen)
        if found is None:
            raise Failed("The camera didn't take the usual setup login. Reset it again and start over.")
        self._login, self._client = found
        self._set("scanning")
        self._networks = scan_wifi(self._client, self.timing.scan_settle)
        self._check(gen)
        self._set("choose-wifi", networks=[n.view() for n in self._networks])

    def _send_and_finish(self, gen: int) -> None:
        assert self._client is not None and self._wifi is not None
        ssid, passphrase, _ = self._wifi
        self._retry_from = "join-camera-wifi"
        self._set("sending")
        scanned = next((n for n in self._networks if n.ssid == ssid), None)
        join_wifi(self._client, ssid, passphrase, scanned)
        self._check(gen)
        self._retry_from = "reset-camera"  # (the camera has left its setup network: starting over needs a reset)
        self._set("return-home")
        self._leave_camera_wifi()
        self._check(gen)
        self._wait_and_finish(gen)

    def _wait_and_finish(self, gen: int) -> None:
        cam, login = self._cam, self._login
        assert cam is not None and login is not None and self._wifi is not None
        self._retry_from = "waiting-for-camera"
        # (by hand, the person still has to rejoin the home Wi-Fi; the camera showing up there is the sign they have)
        self._set("waiting-for-camera" if self.switch.auto else "return-home")

        def same(d: Found) -> bool:
            return bool(cam.device_id and d.device_id == cam.device_id) or bool(cam.mac and d.mac == cam.mac)

        home = self._search(gen, same, self._wait("home"), [self.discovery_targets])
        if home is None:
            raise Failed("The camera didn't show up on your home Wi-Fi. Check this computer is back on it, the Wi-Fi "
                         "password, and that the network is 2.4 GHz, then try again.")  # fmt: skip
        self._set("finishing")
        found = find_working_login(home.host, [login], self.api_port, home.sysinfo.get("c_opt"))
        if found is None:
            raise Failed("The camera stopped taking the setup login.")
        _, client = found
        name = self._wifi[2] or cam.alias or "Camera"
        self._check(gen)  # (the last point to stop: linking can't be undone from here)
        account = self.account if self.mode == "account" else None
        try:
            done = finish_setup(client, name, self.zone, account)
        except (LinkieError, CameraAuthError) as e:
            raise Failed("The camera joined your Wi-Fi but didn't finish setting up. Try again.") from e
        logins = ([Login("account", *account)] if done.linked and account else []) + [login]
        final = find_working_login(home.host, logins, self.api_port, home.sysinfo.get("c_opt"))
        if final is None:
            raise Failed("Setup finished, but the camera doesn't take a login HomeView knows.")
        final_login, final_client = final
        try:
            fp = fetch_fingerprint(home.host, self.api_port)
        except OSError:
            fp = ""
        self.on_saved(
            Saved(
                home.host,
                name,
                final_login.username,
                final_login.password,
                final_client.encoding or "",
                home.mac or cam.mac,
                fp,
                done.linked,
            )  # fmt: skip
        )
        self._set("done", result={"name": name, "host": home.host, "linked": done.linked, "warnings": done.warnings})
