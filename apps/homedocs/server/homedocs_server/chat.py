# SPDX-License-Identifier: AGPL-3.0-or-later
"""The chat model, which writes the written answer: llama.cpp's own llama-server, run as a child process on
127.0.0.1 (never reachable from other devices), started on the first use and kept (ADR 0034).

Everything else sees a Chat: stream(system, user, max_tokens, should_stop) -> text pieces as they're written;
stop() ends the one being written (from any thread); close() ends the process. Tests use fakes.FakeChat. When
the model can't run, ChatOff carries the plain reason the page shows; the quotes never depend on it."""

import atexit
import contextlib
import ctypes
import http.client
import json
import os
import signal
import socket
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Protocol

from . import models

NOT_INSTALLED = "The written answer isn't installed with this copy of HomeDocs."
NO_START = "The written answer couldn't start on this computer."
STOPPED = "The written answer stopped. Ask again to try once more."


class ChatOff(RuntimeError):
    """The chat model can't write just now; str(it) is the reason, in words for the page."""


class Chat(Protocol):
    def stream(self, system: str, user: str, max_tokens: int, should_stop: Callable[[], bool]) -> Iterator[str]: ...

    def stop(self) -> None: ...

    def close(self) -> None: ...


def platform_name() -> str:
    """llama.cpp's name for this computer's builds (llama.json's keys)."""
    if sys.platform == "win32":
        return "win-cpu-x64"
    if sys.platform == "darwin":
        return "macos-arm64" if os.uname().machine == "arm64" else "macos-x64"
    return "ubuntu-x64"


def _exe_name() -> str:
    return "llama-server.exe" if sys.platform == "win32" else "llama-server"


def find_llama_server() -> Path | None:
    """llama-server: in the app bundle's llama folder, at $HOMEDOCS_LLAMA, or in the development cache
    (tools/fetch_llama.py); None if it's nowhere."""
    places = []
    if getattr(sys, "frozen", False):
        places.append(Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent)) / "llama")
    if env := os.environ.get("HOMEDOCS_LLAMA"):
        places.append(Path(env).expanduser())
    places.append(Path.home() / ".cache" / "homedocs-dev" / "llama" / platform_name())
    for folder in places:
        if folder.is_dir():
            for exe in sorted(folder.rglob(_exe_name()), key=lambda p: len(p.parts)):
                if exe.is_file():
                    return exe
    return None


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _die_with_parent() -> None:  # (Linux: the child is ended if the app is killed without closing it)
    with contextlib.suppress(OSError):
        ctypes.CDLL("libc.so.6", use_errno=True).prctl(1, signal.SIGTERM)  # PR_SET_PDEATHSIG


class LlamaServer:
    """model_file: the GGUF. executable: llama-server (None: find_llama_server()). threads: None for
    models.threads(). context: tokens the model reads at most (prompt and answer)."""

    def __init__(
        self,
        model_file: Path,
        executable: Path | None = None,
        threads: int | None = None,
        context: int = 8192,
        start_timeout: float = 60.0,
    ):
        self.model_file = Path(model_file)
        self.executable = executable
        self.threads = threads or models.threads()
        self.context = context
        self.start_timeout = start_timeout
        self._proc: subprocess.Popen | None = None
        self._port = 0
        self._start_lock = threading.Lock()
        self._conn: http.client.HTTPConnection | None = None
        self._stopped = threading.Event()
        atexit.register(self.close)

    def _ensure(self) -> None:
        with self._start_lock:
            if self._proc is not None and self._proc.poll() is None:
                return
            exe = self.executable or find_llama_server()
            if exe is None:
                raise ChatOff(NOT_INSTALLED)
            self._port = _free_port()
            args = [
                str(exe),
                "-m",
                str(self.model_file),
                "--host",
                "127.0.0.1",
                "--port",
                str(self._port),
                "-t",
                str(self.threads),
                "-c",
                str(self.context),
                "--parallel",
                "1",
                "--cache-ram",
                "0",
                "--no-webui",
            ]  # fmt: skip (one answer at a time; no RAM prompt cache: its default is 8 GB)
            flags = {"preexec_fn": _die_with_parent} if sys.platform.startswith("linux") else {}
            if sys.platform == "win32":
                flags = {"creationflags": subprocess.CREATE_NO_WINDOW}
            self._proc = subprocess.Popen(
                args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **flags
            )
            deadline = time.monotonic() + self.start_timeout
            while time.monotonic() < deadline:
                if self._proc.poll() is not None:
                    break
                if self._healthy():
                    return
                time.sleep(0.05)
            self._end()
            raise ChatOff(NO_START)

    def _healthy(self) -> bool:
        try:
            c = http.client.HTTPConnection("127.0.0.1", self._port, timeout=1)
            c.request("GET", "/health")
            ok = c.getresponse().status == 200
            c.close()
            return ok
        except OSError:
            return False

    def stream(self, system: str, user: str, max_tokens: int, should_stop: Callable[[], bool]) -> Iterator[str]:
        self._stopped.clear()
        self._ensure()
        body = json.dumps(
            {
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                "max_tokens": max_tokens,
                "stream": True,
                "temperature": 0,
                "chat_template_kwargs": {"enable_thinking": False},
            }
        )
        conn = http.client.HTTPConnection("127.0.0.1", self._port, timeout=120)
        self._conn = conn
        done = False
        try:
            try:
                conn.request("POST", "/v1/chat/completions", body, {"Content-Type": "application/json"})
                resp = conn.getresponse()
                while not (self._stopped.is_set() or should_stop()):
                    line = resp.readline()
                    if not line:
                        break
                    line = line.strip()
                    if not line.startswith(b"data:"):
                        continue
                    data = line[5:].strip()
                    if data == b"[DONE]":
                        done = True
                        break
                    piece = json.loads(data)["choices"][0].get("delta", {}).get("content") or ""
                    if piece:
                        yield piece
                else:
                    return  # stopped
            except (OSError, http.client.HTTPException, ValueError):
                if self._stopped.is_set():
                    return
                done = False
            if not done and not self._stopped.is_set() and not should_stop():
                time.sleep(0.1)
                if self._proc is None or self._proc.poll() is not None:
                    self._end()
                    raise ChatOff(STOPPED)
        finally:
            self._conn = None
            conn.close()

    def stop(self) -> None:
        self._stopped.set()
        conn = self._conn
        if conn is not None and conn.sock is not None:
            with contextlib.suppress(OSError):
                conn.sock.shutdown(socket.SHUT_RDWR)

    def _end(self) -> None:
        proc, self._proc = self._proc, None
        if proc is None or proc.poll() is not None:
            return
        proc.terminate()
        try:
            proc.wait(5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()

    def close(self) -> None:
        self.stop()
        with self._start_lock:
            self._end()
