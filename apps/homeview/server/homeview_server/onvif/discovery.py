# SPDX-License-Identifier: AGPL-3.0-or-later
"""WS-Discovery: ONVIF cameras on the home network answer a probe sent to 239.255.255.250:3702. Only cameras at
home-network addresses are kept. Ported from the old homeview."""

import contextlib
import socket
import time
import uuid
from dataclasses import dataclass
from urllib.parse import unquote, urlsplit

from ..kasa.discovery import is_home_address
from .soap import child, children, parse_xml, text

MULTICAST = "239.255.255.250"
PORT = 3702


@dataclass
class FoundOnvif:
    endpoint: str
    host: str
    port: int
    name: str

    def view(self) -> dict:
        return {"host": self.host, "port": self.port, "name": self.name or self.host}


def probe(message_id: str) -> bytes:
    return (
        '<?xml version="1.0" encoding="UTF-8"?><e:Envelope xmlns:e="http://www.w3.org/2003/05/soap-envelope" '
        'xmlns:w="http://schemas.xmlsoap.org/ws/2004/08/addressing" '
        'xmlns:d="http://schemas.xmlsoap.org/ws/2005/04/discovery" xmlns:dn="http://www.onvif.org/ver10/network/wsdl">'
        f"<e:Header><w:MessageID>uuid:{message_id}</w:MessageID>"
        '<w:To e:mustUnderstand="true">urn:schemas-xmlsoap-org:ws:2005:04:discovery</w:To>'
        '<w:Action e:mustUnderstand="true">http://schemas.xmlsoap.org/ws/2005/04/discovery/Probe</w:Action>'
        "</e:Header><e:Body><d:Probe><d:Types>dn:NetworkVideoTransmitter</d:Types></d:Probe></e:Body></e:Envelope>"
    ).encode()


def _scope(scopes: list[str], kind: str) -> str:
    prefix = f"onvif://www.onvif.org/{kind}/"
    for s in scopes:
        if s.startswith(prefix):
            value = "".join(c for c in unquote(s[len(prefix) :]) if ord(c) >= 0x20).strip()
            return value[:64]
    return ""


def parse_matches(xml: str) -> list[FoundOnvif]:
    doc = parse_xml(xml)
    out = []
    for m in children(child(doc, "Body", "ProbeMatches"), "ProbeMatch"):
        endpoint = text(child(m, "EndpointReference", "Address"))
        scopes = (text(child(m, "Scopes")) or "").split()
        if not endpoint:
            continue
        for xaddr in (text(child(m, "XAddrs")) or "").split():
            u = urlsplit(xaddr)
            if u.scheme not in ("http", "https") or not u.hostname or not is_home_address(u.hostname):
                continue
            name = " ".join(x for x in (_scope(scopes, "hardware"), _scope(scopes, "name")) if x)
            out.append(FoundOnvif(endpoint, u.hostname, u.port or 80, name))
            break
    return out


def discover(timeout: float = 3.0, targets: list[str] | None = None, port: int = PORT) -> list[FoundOnvif]:
    found: dict[str, FoundOnvif] = {}
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 2)
        s.bind(("", 0))
        s.settimeout(0.2)
        msg = probe(str(uuid.uuid4()))
        for t in targets or [MULTICAST]:
            with contextlib.suppress(OSError):
                s.sendto(msg, (t, port))
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            try:
                data, _ = s.recvfrom(65536)
            except TimeoutError:
                continue
            except OSError:
                break
            try:
                for cam in parse_matches(data.decode("utf-8", "replace")):
                    found.setdefault(cam.endpoint, cam)
            except (ValueError, SyntaxError):
                continue
    return list(found.values())
