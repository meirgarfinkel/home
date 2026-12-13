# SPDX-License-Identifier: AGPL-3.0-or-later
"""Checking a typed stream address before it's saved: an RTSP DESCRIBE with the login (Digest, or Basic), whose
answer lists the video format. Only a home-network address is tried."""

import base64
import re
import socket
from urllib.parse import urlsplit, urlunsplit

from ..kasa.discovery import is_home_address
from .soap import digest_authorization, parse_challenge


class RtspError(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code  # bad-address, camera-login, no-answer, video-format


def clean_url(url: str) -> str:
    """The address without any login in it, or RtspError("bad-address")."""
    try:
        u = urlsplit(url.strip())
        port = u.port
    except ValueError as e:
        raise RtspError("bad-address") from e
    if u.scheme.lower() != "rtsp" or not u.hostname or u.username or u.password:
        raise RtspError("bad-address")
    if not is_home_address(u.hostname):
        raise RtspError("bad-address")
    h = f"[{u.hostname}]" if ":" in u.hostname else u.hostname
    return urlunsplit(("rtsp", f"{h}:{port or 554}", u.path or "/", u.query, ""))


def _request(host: str, port: int, lines: list[str], timeout: float) -> tuple[int, dict, str]:
    with socket.create_connection((host, port), timeout=timeout) as s:
        s.sendall(("\r\n".join(lines) + "\r\n\r\n").encode())
        data = b""
        while b"\r\n\r\n" not in data and len(data) < 65536:
            chunk = s.recv(4096)
            if not chunk:
                break
            data += chunk
        head, _, body = data.partition(b"\r\n\r\n")
        rows = head.decode("latin-1").split("\r\n")
        m = re.match(r"RTSP/1\.\d (\d{3})", rows[0] if rows else "")
        if not m:
            raise RtspError("no-answer")
        headers: dict[str, str] = {}
        for row in rows[1:]:
            k, _, v = row.partition(":")
            headers.setdefault(k.strip().lower(), v.strip())
        length = int(headers.get("content-length", "0") or 0)
        while len(body) < min(length, 65536):
            chunk = s.recv(4096)
            if not chunk:
                break
            body += chunk
        return int(m.group(1)), headers, body.decode("utf-8", "replace")


def describe(url: str, username: str, password: str, timeout: float = 6.0) -> str:
    """The stream's video format (h264 or h265), or RtspError."""
    url = clean_url(url)
    u = urlsplit(url)
    host, port = u.hostname or "", u.port or 554
    base = [f"DESCRIBE {url} RTSP/1.0", "CSeq: 1", "Accept: application/sdp", "User-Agent: HomeView"]
    try:
        status, headers, sdp = _request(host, port, base, timeout)
        if status == 401:
            ch = parse_challenge(headers.get("www-authenticate", ""))
            if ch is not None:
                auth = digest_authorization(ch, "DESCRIBE", url, username, password)
            else:
                auth = "Basic " + base64.b64encode(f"{username}:{password}".encode()).decode()
            base[1] = "CSeq: 2"
            status, headers, sdp = _request(host, port, [*base, f"Authorization: {auth}"], timeout)
    except OSError as e:
        raise RtspError("no-answer") from e
    if status == 401:
        raise RtspError("camera-login")
    if status != 200:
        raise RtspError("no-answer")
    if re.search(r"(?im)^a=rtpmap:\d+ H264/", sdp):
        return "h264"
    if re.search(r"(?im)^a=rtpmap:\d+ H265/", sdp):
        return "h265"
    raise RtspError("video-format")
