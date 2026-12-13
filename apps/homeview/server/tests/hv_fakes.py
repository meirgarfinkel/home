# SPDX-License-Identifier: AGPL-3.0-or-later
"""Stand-ins for cameras, for the tests: a Kasa camera (its LINKIE API over TLS, its discovery reply on UDP), an
ONVIF camera (SOAP over HTTP, with WS-Security), and an RTSP server that answers DESCRIBE. Each runs on 127.0.0.1
in threads. Not for anything else."""

import base64
import hashlib
import http.server
import json
import socket
import ssl
import subprocess
import threading
from pathlib import Path
from urllib.parse import parse_qs

from homeview_server.kasa.cipher import decrypt_json, encrypt, encrypt_json
from homeview_server.kasa.credentials import encode_password


def self_signed(folder: Path) -> tuple[Path, Path]:
    cert, key = folder / "cert.pem", folder / "key.pem"
    if not cert.exists():
        subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "2", "-subj",
                        "/CN=fake-camera", "-keyout", str(key), "-out", str(cert)],
                       check=True, capture_output=True)  # fmt: skip
    return cert, key


def free_port(kind=socket.SOCK_STREAM) -> int:
    with socket.socket(socket.AF_INET, kind) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class FakeKasa:
    """A Kasa camera. `logins` are the (username, password) it takes, with its password scheme (`encoding`).
    `calls` records each (module, method, args); `position` is where it points."""

    def __init__(self, folder: Path, logins=(("ann@example.com", "secret"),), encoding="md5", ptz=True,
                 linked=True, mac="aa:bb:cc:dd:ee:01", alias="Nursery", c_opt=(0, 1)):  # fmt: skip
        self.logins = [tuple(x) for x in logins]
        self.encoding, self.ptz, self.linked, self.mac, self.alias, self.c_opt = (
            encoding, ptz, linked, mac, alias, list(c_opt))  # fmt: skip
        self.calls: list[tuple[str, str, dict]] = []
        self.position = {"x": 0, "y": 0}
        self.uplink: dict | None = None
        self.set_target_supported = True
        cert, key = self_signed(folder)
        self.fingerprint = ""
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(cert, key)
        der = ssl.PEM_cert_to_DER_cert(cert.read_text())
        self.fingerprint = hashlib.sha256(der).hexdigest().upper()
        fake = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_POST(self):
                body = self.rfile.read(int(self.headers.get("Content-Length", 0))).decode()
                if not fake._authorized(self.headers.get("Authorization", "")):
                    self.send_response(401)
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                content = parse_qs(body)["content"][0]
                command = decrypt_json(base64.b64decode(content))
                reply = fake._answer(command)
                out = base64.b64encode(encrypt_json(reply))
                self.send_response(200)
                self.send_header("Content-Length", str(len(out)))
                self.send_header("Connection", "close")
                self.end_headers()
                self.wfile.write(out)

        self.api = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.api.socket = ctx.wrap_socket(self.api.socket, server_side=True)
        self.api.handle_error = lambda *a: None  # (a client closing early isn't news)
        self.api_port = self.api.server_address[1]
        self.udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.udp.bind(("127.0.0.1", 0))
        self.discovery_port = self.udp.getsockname()[1]
        self.answering = True
        threading.Thread(target=self.api.serve_forever, daemon=True).start()
        threading.Thread(target=self._discovery, daemon=True).start()

    def _authorized(self, header: str) -> bool:
        if not header.startswith("Basic "):
            return False
        user, _, pw = base64.b64decode(header[6:]).decode().partition(":")
        return any(user == u and pw == encode_password(p, self.encoding) for u, p in self.logins)

    def sysinfo(self) -> dict:
        return {"alias": self.alias, "model": "KC410S", "sw_ver": "2.3.27", "type": "IOT.IPCAMERA", "mac": self.mac,
                "deviceId": "DEV1", "c_opt": self.c_opt}  # fmt: skip

    def _discovery(self) -> None:
        while True:
            try:
                data, addr = self.udp.recvfrom(4096)
            except OSError:
                return
            if self.answering and decrypt_json(data) == {"system": {"get_sysinfo": {}}}:
                reply = {"system": {"get_sysinfo": {"system": self.sysinfo(), "err_code": 0}}}
                self.udp.sendto(encrypt(json.dumps(reply).encode()), addr)

    def _answer(self, command: dict) -> dict:
        command.pop("context", None)
        out: dict = {}
        for module, methods in command.items():
            out[module] = {}
            for method, args in methods.items():
                short = module.removeprefix("smartlife.cam.ipcamera.")
                self.calls.append((short, method, args))
                out[module][method] = self._one(short, method, args)
        return out

    def _one(self, module: str, method: str, args: dict) -> dict:  # noqa: C901 - one branch per command
        ok = {"err_code": 0}
        if (module, method) == ("system", "get_sysinfo"):
            return {"system": self.sysinfo(), "err_code": 0}
        if (module, method) == ("cloud", "get_info"):
            return {"binded": self.linked, "username": "", "err_code": 0}
        if module == "ptz" and not self.ptz:
            return {"err_code": -40106, "err_msg": "module not support"}
        if (module, method) == ("ptz", "get_position"):
            return {**self.position, "err_code": 0}
        if (module, method) == ("ptz", "set_target"):
            if not self.set_target_supported:
                return {"err_code": -40210, "err_msg": "method not support"}
            if not all(type(args.get(k)) is int for k in ("x", "y")):  # (as a KC410S: 12.0 is refused)
                return {"err_code": -41202, "err_msg": "The parameter format error."}
            self.position = {"x": max(-1934, min(1934, args["x"])), "y": max(-387, min(387, args["y"]))}
            return ok
        if (module, method) == ("wireless", "get_ap_list"):
            return {
                "ap_info": [
                    {"ssid": "Lee Home", "rssi": -40, "wpa_mode": "WPA2_PSK", "encryption": "AES", "band": "2G"},
                    {"ssid": "Cafe", "rssi": -70, "wpa_mode": "NONE"},
                ],
                "err_code": 0,
            }
        if (module, method) == ("wireless", "set_uplink"):
            if args.get("key_index") == "0":
                return {"err_code": -31006, "err_msg": "The parameter [key_index] error."}
            self.uplink = args
            return ok
        if (module, method) == ("cloud", "set_bind"):
            self.linked = True
            self.logins.append(("ann@example.com", args["password"]))
            return ok
        if (module, method) == ("system", "set_alias"):
            self.alias = args["value"]
        return ok

    def close(self) -> None:
        self.api.shutdown()
        self.api.server_close()
        self.udp.close()


ONVIF_PROFILES = """<GetProfilesResponse xmlns="http://www.onvif.org/ver10/media/wsdl"
 xmlns:tt="http://www.onvif.org/ver10/schema"><Profiles token="main"><tt:Name>Main</tt:Name>
 <tt:VideoEncoderConfiguration><tt:Encoding>H264</tt:Encoding><tt:Resolution><tt:Width>1920</tt:Width>
 <tt:Height>1080</tt:Height></tt:Resolution></tt:VideoEncoderConfiguration><tt:PTZConfiguration token="p"/>
 </Profiles></GetProfilesResponse>"""


class FakeOnvif:
    """An ONVIF camera taking WS-Security digest logins; answers GetServices, GetDeviceInformation, GetProfiles,
    GetStreamUri (naming another address, which must be ignored) and the PTZ calls (`moves`)."""

    def __init__(self, username="admin", password="pw"):
        self.username, self.password = username, password
        self.moves: list[str] = []
        fake = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_POST(self):
                xml = self.rfile.read(int(self.headers.get("Content-Length", 0))).decode()
                status, body = fake._answer(xml)
                out = (f'<?xml version="1.0"?><s:Envelope xmlns:s="http://www.w3.org/2003/05/soap-envelope">'
                       f"<s:Body>{body}</s:Body></s:Envelope>").encode()  # fmt: skip
                self.send_response(status)
                self.send_header("Content-Type", "application/soap+xml")
                self.send_header("Content-Length", str(len(out)))
                self.end_headers()
                self.wfile.write(out)

        self.http = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = self.http.server_address[1]
        threading.Thread(target=self.http.serve_forever, daemon=True).start()

    def _authorized(self, xml: str) -> bool:
        import re

        def tag(name):
            m = re.search(rf"<(?:\w+:)?{name}(?:\s[^>]*)?>([^<]*)<", xml)
            return m.group(1) if m else None

        user, digest, nonce, created = tag("Username"), tag("Password"), tag("Nonce"), tag("Created")
        if not (user and digest and nonce and created):
            return False
        want = base64.b64encode(hashlib.sha1(base64.b64decode(nonce) + created.encode() + self.password.encode())
                                .digest()).decode()  # fmt: skip
        return user == self.username and digest == want

    def _answer(self, xml: str) -> tuple[int, str]:
        if "GetSystemDateAndTime" in xml:
            return 200, (
                "<GetSystemDateAndTimeResponse><SystemDateAndTime><UTCDateTime><Date><Year>2026</Year>"
                "<Month>12</Month><Day>13</Day></Date><Time><Hour>4</Hour><Minute>0</Minute>"
                "<Second>0</Second></Time></UTCDateTime></SystemDateAndTime></GetSystemDateAndTimeResponse>"
            )
        if not self._authorized(xml):
            return 400, ('<s:Fault><s:Code><s:Value>s:Sender</s:Value><s:Subcode><s:Value>ter:NotAuthorized'
                         "</s:Value></s:Subcode></s:Code><s:Reason><s:Text>Sender not authorized</s:Text>"
                         "</s:Reason></s:Fault>")  # fmt: skip
        base = f"http://10.9.9.9:{self.port}"  # (the camera names another address; HomeView keeps the one it used)
        if "GetServices" in xml:
            return 200, (f"<GetServicesResponse><Service><Namespace>http://www.onvif.org/ver10/media/wsdl</Namespace>"
                         f"<XAddr>{base}/onvif/media</XAddr></Service><Service><Namespace>"
                         f"http://www.onvif.org/ver20/ptz/wsdl</Namespace><XAddr>{base}/onvif/ptz</XAddr></Service>"
                         "</GetServicesResponse>")  # fmt: skip
        if "GetDeviceInformation" in xml:
            return 200, ("<GetDeviceInformationResponse><Manufacturer>Acme</Manufacturer><Model>Cam 2</Model>"
                         "<SerialNumber>S1</SerialNumber></GetDeviceInformationResponse>")  # fmt: skip
        if "GetProfiles" in xml:
            return 200, ONVIF_PROFILES
        if "GetStreamUri" in xml:
            return 200, ("<GetStreamUriResponse><MediaUri><Uri>rtsp://10.9.9.9:8554/stream1</Uri></MediaUri>"
                         "</GetStreamUriResponse>")  # fmt: skip
        for op in ("ContinuousMove", "Stop", "RelativeMove"):
            if f"<{op}" in xml:
                self.moves.append(op)
                return 200, f"<{op}Response/>"
        return 400, "<s:Fault><s:Code><s:Value>s:Receiver</s:Value></s:Code></s:Fault>"

    def close(self) -> None:
        self.http.shutdown()
        self.http.server_close()


class FakeRtsp:
    """Answers DESCRIBE: 401 with a Digest challenge, then the SDP for the right login."""

    def __init__(self, username="admin", password="pw", codec="H264"):
        self.username, self.password, self.codec = username, password, codec
        self.sock = socket.socket()
        self.sock.bind(("127.0.0.1", 0))
        self.sock.listen()
        self.port = self.sock.getsockname()[1]
        threading.Thread(target=self._serve, daemon=True).start()

    def _serve(self) -> None:
        from homeview_server.onvif.soap import parse_challenge

        while True:
            try:
                conn, _ = self.sock.accept()
            except OSError:
                return
            with conn:
                data = conn.recv(65536).decode()
                lines = data.split("\r\n")
                uri = lines[0].split(" ")[1]
                auth = next((ln[15:] for ln in lines if ln.lower().startswith("authorization:")), "")
                ch = parse_challenge(auth) if auth.startswith("Digest") else None
                ok = False
                if ch:

                    def h(s):
                        return hashlib.md5(s.encode()).hexdigest()  # noqa: S324

                    ha1 = h(f"{self.username}:homeview-test:{self.password}")
                    ha2 = h(f"DESCRIBE:{uri}")
                    want = h(f"{ha1}:n0nce:{ch.get('nc')}:{ch.get('cnonce')}:auth:{ha2}")
                    ok = ch.get("response") == want
                if not ok:
                    conn.sendall(b'RTSP/1.0 401 Unauthorized\r\nCSeq: 1\r\nWWW-Authenticate: Digest '
                                 b'realm="homeview-test", nonce="n0nce", qop="auth"\r\n\r\n')  # fmt: skip
                    continue
                sdp = f"v=0\r\nm=video 0 RTP/AVP 96\r\na=rtpmap:96 {self.codec}/90000\r\n".encode()
                conn.sendall(b"RTSP/1.0 200 OK\r\nCSeq: 2\r\nContent-Type: application/sdp\r\nContent-Length: "
                             + str(len(sdp)).encode() + b"\r\n\r\n" + sdp)  # fmt: skip

    def close(self) -> None:
        self.sock.close()
