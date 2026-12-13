# SPDX-License-Identifier: AGPL-3.0-or-later
"""ONVIF SOAP 1.2 over HTTP, ported from the old homeview: requests signed with a WS-Security UsernameToken
(PasswordDigest, its time matched to the camera's clock), with HTTP Digest for cameras that want that instead.
Camera answers are read with entities and DTDs refused, and capped in size."""

import base64
import hashlib
import http.client
import os
import re
import secrets
import ssl
import xml.etree.ElementTree as ET
from datetime import UTC, datetime, timedelta
from urllib.parse import urlsplit

from ..kasa.discovery import is_home_address

MAX_XML = 256 * 1024
SOAP_ENV = "http://www.w3.org/2003/05/soap-envelope"
WSSE = "http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd"
WSU = "http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd"
DIGEST_TYPE = "http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-username-token-profile-1.0#PasswordDigest"
NONCE_TYPE = "http://docs.oasis-open.org/wss/2004/01/oasis-200401-soap-message-security-1.0#Base64Binary"


class OnvifAuthError(Exception):
    def __init__(self):
        super().__init__("The camera didn't accept that username or password.")


class OnvifUnreachable(Exception):
    pass


class OnvifFault(Exception):
    def __init__(self, code: str, reason: str = ""):
        super().__init__(f"The camera refused the request ({code}{': ' + reason if reason else ''})")
        self.code = code


# ---- XML ----


def parse_xml(text: str) -> ET.Element:
    if len(text.encode()) > MAX_XML:
        raise ValueError("Camera answer too large")
    if re.search(r"(?i)<!(DOCTYPE|ENTITY)", text):
        raise ValueError("Camera answer has a DOCTYPE; not reading it")
    return ET.fromstring(text)


def local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def children(node: ET.Element | None, name: str) -> list[ET.Element]:
    return [c for c in node if local(c.tag) == name] if node is not None else []


def child(node: ET.Element | None, *path: str) -> ET.Element | None:
    for name in path:
        found = children(node, name)
        node = found[0] if found else None
        if node is None:
            return None
    return node


def text(node: ET.Element | None) -> str | None:
    return node.text.strip() if node is not None and node.text is not None else None


def escape(s: str) -> str:
    return re.sub(r"[<>&'\"]", lambda m: f"&#{ord(m.group(0))};", s)


def envelope(body: str, security: str = "") -> str:
    return (f'<?xml version="1.0" encoding="UTF-8"?><s:Envelope xmlns:s="{SOAP_ENV}"><s:Header>{security}'
            f"</s:Header><s:Body>{body}</s:Body></s:Envelope>")  # fmt: skip


def password_digest(nonce: bytes, created: str, password: str) -> str:
    return base64.b64encode(hashlib.sha1(nonce + created.encode() + password.encode()).digest()).decode()  # noqa: S324


# ---- HTTP Digest (RFC 7616, MD5; also used for RTSP) ----


def parse_challenge(header: str) -> dict | None:
    if not header.lower().startswith("digest "):
        return None
    return {k.lower(): v1 or v2 for k, v1, v2 in re.findall(r'(\w+)=(?:"([^"]*)"|([^,\s]*))', header[7:])}


def digest_authorization(ch: dict, method: str, uri: str, username: str, password: str) -> str:
    def h(s: str) -> str:
        return hashlib.md5(s.encode()).hexdigest()  # noqa: S324 - the protocol's own

    realm, nonce = ch.get("realm", ""), ch.get("nonce", "")
    ha1, ha2 = h(f"{username}:{realm}:{password}"), h(f"{method}:{uri}")
    parts = [f'username="{username}"', f'realm="{realm}"', f'nonce="{nonce}"', f'uri="{uri}"']
    if "auth" in ch.get("qop", "").split(","):
        cnonce, nc = secrets.token_hex(8), "00000001"
        parts += [f'response="{h(f"{ha1}:{nonce}:{nc}:{cnonce}:auth:{ha2}")}"', "qop=auth", f"nc={nc}",
                  f'cnonce="{cnonce}"']  # fmt: skip
    else:
        parts.append(f'response="{h(f"{ha1}:{nonce}:{ha2}")}"')
    if ch.get("opaque"):
        parts.append(f'opaque="{ch["opaque"]}"')
    return "Digest " + ", ".join(parts)


class Soap:
    def __init__(self, device_url: str, username: str, password: str, timeout: float = 10.0):
        self.device_url, self.username, self.password, self.timeout = device_url, username, password, timeout
        self._offset: timedelta | None = None
        self._mode: str | None = None

    def call(self, service_url: str, body: str) -> ET.Element:
        """One operation (`body`: the SOAP Body's inner XML); the parsed Body."""
        self._read_clock()
        if self._mode == "digest":
            return self._call_digest(service_url, body)
        if self._mode == "ws":
            return self._call_ws(service_url, body)
        try:
            out = self._call_ws(service_url, body)
            self._mode = "ws"
            return out
        except OnvifAuthError:
            pass
        out = self._call_digest(service_url, body)
        self._mode = "digest"
        return out

    def _read_clock(self) -> None:
        if self._offset is not None:
            return
        self._offset = timedelta(0)
        try:
            body = self._answer(*self._post(self.device_url, envelope(
                '<GetSystemDateAndTime xmlns="http://www.onvif.org/ver10/device/wsdl"/>')))  # fmt: skip
        except OnvifUnreachable:
            self._offset = None
            raise
        except (OnvifFault, OnvifAuthError, ValueError):
            return
        utc = child(body, "GetSystemDateAndTimeResponse", "SystemDateAndTime", "UTCDateTime")

        def n(*p: str) -> int:
            return int(text(child(utc, *p)) or "0")

        try:
            cam = datetime(n("Date", "Year"), n("Date", "Month"), n("Date", "Day"), n("Time", "Hour"),
                           n("Time", "Minute"), n("Time", "Second"), tzinfo=UTC)  # fmt: skip
            self._offset = cam - datetime.now(UTC)
        except ValueError:
            pass

    def _call_ws(self, url: str, body: str) -> ET.Element:
        nonce = os.urandom(16)
        created = (datetime.now(UTC) + (self._offset or timedelta(0))).strftime("%Y-%m-%dT%H:%M:%SZ")
        sec = (f'<Security s:mustUnderstand="1" xmlns="{WSSE}"><UsernameToken><Username>{escape(self.username)}'
               f'</Username><Password Type="{DIGEST_TYPE}">{password_digest(nonce, created, self.password)}</Password>'
               f'<Nonce EncodingType="{NONCE_TYPE}">{base64.b64encode(nonce).decode()}</Nonce>'
               f'<Created xmlns="{WSU}">{created}</Created></UsernameToken></Security>')  # fmt: skip
        status, headers, data = self._post(url, envelope(body, sec))
        if status == 401:
            raise OnvifAuthError
        return self._answer(status, headers, data)

    def _call_digest(self, url: str, body: str) -> ET.Element:
        xml = envelope(body)
        status, headers, data = self._post(url, xml)
        if status == 401:
            ch = parse_challenge(headers.get("www-authenticate", ""))
            if ch is None:
                raise OnvifAuthError
            auth = digest_authorization(ch, "POST", urlsplit(url).path or "/", self.username, self.password)
            status, headers, data = self._post(url, xml, {"Authorization": auth})
            if status == 401:
                raise OnvifAuthError
        return self._answer(status, headers, data)

    def _answer(self, status: int, headers: dict, data: str) -> ET.Element:
        try:
            doc = parse_xml(data)
        except (ValueError, ET.ParseError) as e:
            raise OnvifFault(f"HTTP {status}") from e
        body = child(doc, "Body")
        fault = child(body, "Fault")
        if fault is not None:
            codes = [text(child(fault, *p)) for p in (("Code", "Value"), ("Code", "Subcode", "Value"),
                                                       ("Code", "Subcode", "Subcode", "Value"))]  # fmt: skip
            codes = [c for c in codes if c]
            reason = text(child(fault, "Reason", "Text")) or ""
            if any(re.search(r"NotAuthorized|FailedAuthentication|InvalidSecurity", c) for c in codes) or re.search(
                r"(?i)not authori[sz]ed|authority failure|sender not authori", reason
            ):
                raise OnvifAuthError
            raise OnvifFault((codes[-1] if codes else "Fault").rsplit(":", 1)[-1], reason)
        if status != 200 or body is None:
            raise OnvifFault(f"HTTP {status}")
        return body

    def _post(self, url: str, xml: str, extra: dict | None = None) -> tuple[int, dict, str]:
        u = urlsplit(url)
        host = u.hostname or ""
        if not is_home_address(host):
            raise OnvifUnreachable("That isn't an address on your home network.")
        https = u.scheme == "https"
        ctx = ssl._create_unverified_context() if https else None  # noqa: S323 - cameras' self-signed certificates
        conn = (http.client.HTTPSConnection(host, u.port or 443, timeout=self.timeout, context=ctx) if https
                else http.client.HTTPConnection(host, u.port or 80, timeout=self.timeout))  # fmt: skip
        path = (u.path or "/") + (f"?{u.query}" if u.query else "")
        headers = {"Content-Type": "application/soap+xml; charset=utf-8", **(extra or {})}
        try:
            conn.request("POST", path, xml.encode(), headers)
            resp = conn.getresponse()
            if 300 <= resp.status < 400:
                raise OnvifUnreachable("The camera tried to send the request elsewhere; not following it.")
            data = resp.read(MAX_XML + 1)
            return resp.status, {k.lower(): v for k, v in resp.getheaders()}, data.decode("utf-8", "replace")
        except (OSError, http.client.HTTPException) as e:
            raise OnvifUnreachable(f"No answer from the camera at {host}.") from e
        finally:
            conn.close()
