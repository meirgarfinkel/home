# SPDX-License-Identifier: AGPL-3.0-or-later
"""go2rtc (MIT), which reads the cameras and streams them (ADR 0035): one pinned release (go2rtc.json), run as
homeview's child process with only its API on 127.0.0.1 (a free port), never reachable from other devices. Its
config holds the camera logins: written here, into the data folder, readable by the person only; its output goes
nowhere (it can name a camera's address with its login).

homeview's server is go2rtc's only client: the page gets one camera's live stream through live.py."""

import atexit
import contextlib
import ctypes
import http.client
import json
import logging
import os
import signal
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path
from urllib.parse import quote, urlsplit, urlunsplit

from .kasa.credentials import encode_password
from .settings import Camera

log = logging.getLogger("homeview.go2rtc")
SPEC = Path(__file__).with_name("go2rtc.json")
KASA_STREAM = "/https/stream/mixed"
KASA_STREAM_PORT = 19443


def platform_name() -> str:
    """go2rtc.json's key for this computer."""
    machine = os.uname().machine if hasattr(os, "uname") else os.environ.get("PROCESSOR_ARCHITECTURE", "")
    arm = machine.lower() in ("arm64", "aarch64")
    if sys.platform == "win32":
        return "win64"
    if sys.platform == "darwin":
        return "darwin_arm64" if arm else "darwin_amd64"
    return "linux_arm64" if arm else "linux_amd64"


def _exe_name() -> str:
    return "go2rtc.exe" if sys.platform == "win32" else "go2rtc"


def dev_folder() -> Path:
    return Path.home() / ".cache" / "homeview-dev" / "go2rtc" / platform_name()


def find_go2rtc() -> Path | None:
    """go2rtc: in the app bundle's go2rtc folder, at $HOMEVIEW_GO2RTC (a file or a folder), or in the development
    cache (tools/fetch_go2rtc.py); None if it's nowhere."""
    places = []
    if getattr(sys, "frozen", False):
        places.append(Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent)) / "go2rtc")
    if env := os.environ.get("HOMEVIEW_GO2RTC"):
        places.append(Path(env).expanduser())
    places.append(dev_folder())
    for place in places:
        if place.is_file():
            return place
        exe = place / _exe_name()
        if exe.is_file():
            return exe
    return None


def _with_login(url: str, username: str, password: str) -> str:
    """An rtsp:// address with the login put in, each part escaped (so `$`, `@` or `/` in a password can't change
    the address or reach go2rtc's own ${…} expansion)."""
    parts = urlsplit(url)
    host = parts.hostname or ""
    if ":" in host:
        host = f"[{host}]"
    netloc = host + (f":{parts.port}" if parts.port else "")
    if username or password:
        netloc = f"{quote(username, safe='')}:{quote(password, safe='')}@{netloc}"
    return urlunsplit((parts.scheme, netloc, parts.path, parts.query, ""))


def source_for(cam: Camera) -> str:
    """The camera as a go2rtc source. A Kasa camera's stream takes the same login as its API: the account email
    (or the camera's own login) and the password encoded as the camera asked (`encoding`)."""
    if cam.kind == "kasa":
        password = encode_password(cam.password, cam.encoding or "base64")
        user = quote(cam.username, safe="")
        return f"kasa://{user}:{quote(password, safe='')}@{cam.host}:{KASA_STREAM_PORT}{KASA_STREAM}"
    return _with_login(cam.rtsp_url, cam.username, cam.password)


def config_text(api_port: int, cameras: list[Camera]) -> str:
    """go2rtc's config: its API on 127.0.0.1 only, its RTSP, WebRTC and SRTP servers off, and one stream per
    camera, named by the camera's id. (Values are JSON strings, which YAML reads as they are.)"""
    lines = [
        "api:",
        f"  listen: {json.dumps(f'127.0.0.1:{api_port}')}",
        "rtsp:",
        '  listen: ""',
        "webrtc:",
        '  listen: ""',
        "srtp:",
        '  listen: ""',
        "log:",
        '  level: "error"',
        "streams:",
    ]
    lines += [f"  {json.dumps(c.id)}: {json.dumps(source_for(c))}" for c in cameras]
    if not cameras:
        lines[-1] = "streams: {}"
    return "\n".join(lines) + "\n"


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _die_with_parent() -> None:  # (Linux: the child is ended if the app is killed without closing it)
    with contextlib.suppress(OSError):
        ctypes.CDLL("libc.so.6", use_errno=True).prctl(1, signal.SIGTERM)  # PR_SET_PDEATHSIG


def write_private(path: Path, text: str) -> None:
    tmp = path.with_name(path.name + ".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(text)
    with contextlib.suppress(OSError):
        os.chmod(tmp, 0o600)
    os.replace(tmp, path)


class Go2rtc:
    """go2rtc for this run. apply(cameras) writes the config and (re)starts it, and returns once it answers; it's
    started again if it stops by itself. Every start happens on one long-lived thread (the supervisor): on Linux the
    child is ended when the thread that started it ends (PR_SET_PDEATHSIG follows the thread, not the process).
    `executable` None: find_go2rtc(); `command` replaces the whole command line (tests run a fake go2rtc with it:
    `-config <file>` is added after it)."""

    def __init__(
        self,
        data_dir: Path,
        executable: Path | None = None,
        command: list[str] | None = None,
        start_timeout: float = 10.0,
    ):
        self.config_file = Path(data_dir) / "go2rtc.yaml"
        self.executable = executable
        self.command = command
        self.start_timeout = start_timeout
        self.port = 0
        self.problem: str | None = None  # (why it isn't running, in words for the page)
        self._proc: subprocess.Popen | None = None
        self._cameras: list[Camera] = []
        self._waiting: list[threading.Event] = []
        self._lock = threading.Lock()
        self._wake = threading.Event()
        self._closed = False
        self._thread: threading.Thread | None = None
        atexit.register(self.close)

    def ws_url(self, camera_id: str) -> str:
        return f"ws://127.0.0.1:{self.port}/api/ws?src={quote(camera_id, safe='')}"

    @property
    def running(self) -> bool:
        return self._proc is not None and self._proc.poll() is None

    def apply(self, cameras: list[Camera]) -> None:
        """Run go2rtc for these cameras (none: not at all); returns when that's done."""
        done = threading.Event()
        with self._lock:
            self._cameras = list(cameras)
            self._waiting.append(done)
            if self._thread is None:
                self._thread = threading.Thread(target=self._supervise, name="go2rtc", daemon=True)
                self._thread.start()
        self._wake.set()
        done.wait(self.start_timeout + 10)

    def _supervise(self) -> None:
        while not self._closed:
            asked = self._wake.wait(2)
            self._wake.clear()
            with self._lock:
                waiting, self._waiting = self._waiting, []
                cameras = list(self._cameras)
            if self._closed:
                break
            if waiting:
                self._stop()
                if cameras:
                    self._start(cameras)
                else:
                    self.problem = None
                for w in waiting:
                    w.set()
            elif not asked and cameras and not self.running:
                log.warning("go2rtc stopped; starting it again")
                self._start(cameras)
        self._stop()

    def _start(self, cameras: list[Camera]) -> None:
        exe = None if self.command else (self.executable or find_go2rtc())
        if not self.command and exe is None:
            self.problem = "The camera reader (go2rtc) isn't part of this copy of HomeView."
            return
        self.port = _free_port()
        write_private(self.config_file, config_text(self.port, cameras))
        args = [*(self.command or [str(exe)]), "-config", str(self.config_file)]
        flags: dict = {"preexec_fn": _die_with_parent} if sys.platform.startswith("linux") else {}
        if sys.platform == "win32":
            flags = {"creationflags": subprocess.CREATE_NO_WINDOW}
        self._proc = subprocess.Popen(
            args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **flags
        )
        deadline = time.monotonic() + self.start_timeout
        while time.monotonic() < deadline:
            if self._proc.poll() is not None:
                break
            if self._answers():
                self.problem = None
                return
            time.sleep(0.05)
        self._stop()
        self.problem = "The camera reader (go2rtc) couldn't start on this computer."

    def _answers(self) -> bool:
        try:
            c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=1)
            c.request("GET", "/api")
            ok = c.getresponse().status == 200
            c.close()
            return ok
        except OSError:
            return False

    def _stop(self) -> None:
        proc, self._proc = self._proc, None
        if proc is None or proc.poll() is not None:
            return
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=5)

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        self._wake.set()
        if self._thread is not None and self._thread is not threading.current_thread():
            self._thread.join(timeout=10)
        self._stop()
