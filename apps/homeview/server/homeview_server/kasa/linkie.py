# SPDX-License-Identifier: AGPL-3.0-or-later
"""A Kasa camera's local API: POST https://<camera>:10443/data/LINKIE.json, ported from the old homeview.

Request body `content=<urlencoded base64(xor(json))>`, reply `base64(xor(json))`, HTTP Basic login (credentials.py).
Commands look like {"smartlife.cam.ipcamera.<module>": {"<method>": {...}}}; replies mirror them with an err_code
(0 is success). The camera's certificate is self-signed: it isn't checked against an authority, but when its
SHA-256 is known (saved at setup) a different device answering at the camera's address is refused before the
login is sent.

The camera forces a new connection per request, and its TLS handshake is slow (~0.5 s), so `spare()` opens one
ahead of time for a request that mustn't wait (stopping the motor)."""

import base64
import hashlib
import http.client
import secrets
import socket
import ssl
import threading
from urllib.parse import urlencode

from .cipher import decrypt_json, encrypt_json
from .credentials import basic_auth, encodings_for

API_PORT = 10443
MODULE_PREFIX = "smartlife.cam.ipcamera."
UNAUTHORIZED = -10007
NOT_SUPPORTED = {-1, -2, -40106, -40210}  # (this camera has no such module or method)


class LinkieError(Exception):
    def __init__(self, message: str, code: int):
        super().__init__(message)
        self.code = code


class CameraAuthError(Exception):
    """The camera refused the login."""


class CameraUnreachable(Exception):
    """No answer, or not the camera expected (a different certificate)."""


def tls_context() -> ssl.SSLContext:
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.set_ciphers("DEFAULT:@SECLEVEL=1")  # (the cameras' own keys are small)
    return ctx


def fingerprint(sock: ssl.SSLSocket) -> str:
    der = sock.getpeercert(binary_form=True) or b""
    return hashlib.sha256(der).hexdigest().upper()


def normalize_fp(fp: str) -> str:
    return "".join(ch for ch in fp if ch in "0123456789abcdefABCDEF").upper()


def fetch_fingerprint(host: str, port: int = API_PORT, timeout: float = 5.0) -> str:
    with socket.create_connection((host, port), timeout=timeout) as raw, tls_context().wrap_socket(raw) as s:
        return fingerprint(s)


class Linkie:
    """The API of one camera. `encoding` None: found by trying (the camera's c_opt first), then kept."""

    def __init__(
        self,
        host: str,
        username: str,
        password: str,
        encoding: str | None = None,
        port: int = API_PORT,
        cert_sha256: str = "",
        c_opt: list | None = None,
        timeout: float = 8.0,
    ):
        self.host = host
        self.port = port
        self.username = username
        self.password = password
        self.encoding = encoding
        self.cert_sha256 = normalize_fp(cert_sha256)
        self.c_opt = c_opt
        self.timeout = timeout
        self._queue = threading.Lock()  # (the camera's small server takes one request at a time best)

    def _connect(self) -> http.client.HTTPSConnection:
        conn = http.client.HTTPSConnection(self.host, self.port, timeout=self.timeout, context=tls_context())
        try:
            conn.connect()
        except (OSError, ssl.SSLError) as e:
            conn.close()
            raise CameraUnreachable(f"The camera at {self.host} isn't answering.") from e
        if self.cert_sha256 and fingerprint(conn.sock) != self.cert_sha256:
            conn.close()
            raise CameraUnreachable(f"Something else is answering at {self.host}, not the camera.")
        return conn

    def spare(self) -> http.client.HTTPSConnection:
        """A connection opened now, for one later request (call(…, conn=it))."""
        return self._connect()

    def call(self, module: str, method: str, args: dict | None = None, conn=None) -> dict:
        """One method of one module ("ptz" or "smartlife.cam.ipcamera.ptz"); LinkieError when err_code isn't 0."""
        full = module if "." in module else MODULE_PREFIX + module
        reply = self.send({full: {method: args or {}}}, conn=conn)
        mod = reply.get(full)
        _check(mod, full)
        res = mod.get(method) if isinstance(mod, dict) else None
        _check(res, f"{full}.{method}")
        return res if isinstance(res, dict) else {}

    def sysinfo(self) -> dict:
        reply = self.send({"system": {"get_sysinfo": {}}})
        inner = (reply.get("system") or {}).get("get_sysinfo") or {}
        _check(inner, "system.get_sysinfo")
        return inner.get("system") or inner

    def send(self, command: dict, conn=None) -> dict:
        urgent = conn is not None
        if urgent:
            return self._with_login(command, conn)
        with self._queue:
            return self._with_login(command, None)

    def _with_login(self, command: dict, conn) -> dict:
        for enc in [self.encoding] if self.encoding else encodings_for(self.c_opt):
            reply = self._post(command, enc, conn)
            conn = None  # (a spare is good for one request)
            if reply is not None:
                self.encoding = enc
                return reply
        raise CameraAuthError("The camera didn't accept that login.")

    def _post(self, command: dict, encoding: str, conn) -> dict | None:
        payload = {**command, "context": {"source": secrets.token_hex(16)}}
        body = urlencode({"content": base64.b64encode(encrypt_json(payload)).decode()})
        headers = {"Authorization": basic_auth(self.username, self.password, encoding),
                   "Content-Type": "application/x-www-form-urlencoded", "Accept": "*/*"}  # fmt: skip
        own = conn is None
        conn = conn or self._connect()
        try:
            try:
                conn.request("POST", "/data/LINKIE.json", body, headers)
                resp = conn.getresponse()
            except (OSError, http.client.HTTPException):
                if own:
                    raise
                conn.close()  # (the camera closed the spare just before it was used)
                conn = self._connect()
                conn.request("POST", "/data/LINKIE.json", body, headers)
                resp = conn.getresponse()
            if resp.status in (401, 403):
                return None
            if resp.status != 200:
                raise LinkieError(f"The camera answered HTTP {resp.status}.", -resp.status)
            raw = resp.read(1 << 20).strip()
            reply = decrypt_json(base64.b64decode(raw))
            if not isinstance(reply, dict):
                raise LinkieError("The camera's answer wasn't readable.", -1)
            if reply.get("err_code") == UNAUTHORIZED:
                return None
            return reply
        except (OSError, http.client.HTTPException, ValueError) as e:
            raise CameraUnreachable(f"The camera at {self.host} isn't answering.") from e
        finally:
            conn.close()


def _check(node, where: str) -> None:
    if not isinstance(node, dict):
        return
    code = node.get("err_code")
    if isinstance(code, int) and code != 0:
        if code == UNAUTHORIZED:
            raise CameraAuthError("The camera didn't accept that login.")
        msg = node.get("err_msg") if isinstance(node.get("err_msg"), str) else "unknown error"
        raise LinkieError(f"{where} failed: {msg} (err_code {code})", code)
