# SPDX-License-Identifier: AGPL-3.0-or-later
"""homeview's settings, kept in its data folder: the cameras, each with its login. The file is readable by the
person only (it holds camera logins) and saved whole through a temporary file, so a crash never leaves half a file.

Cameras are a list (several on one screen can come later); the viewer shows the first. A camera's login never
leaves the server: `Camera.public()` is what the page sees."""

import contextlib
import json
import os
import secrets
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path
from typing import Literal

Kind = Literal["kasa", "onvif", "rtsp"]


@dataclass
class Camera:
    """kasa: a Kasa camera (its LINKIE API on 10443, its stream on 19443); `encoding` is how its password goes in
    the login (md5 or base64, as the camera asked). onvif: another brand found or typed, its ONVIF service on
    `port`; `rtsp_url` the stream address it gave. rtsp: a typed stream address. `rtsp_url` never holds the login."""

    id: str
    name: str
    kind: Kind
    host: str
    username: str = ""
    password: str = ""
    encoding: str = ""
    port: int = 0
    rtsp_url: str = ""
    profile_token: str = ""
    mac: str = ""
    cert_sha256: str = ""
    ptz: bool = False
    local_only: bool = False

    def public(self) -> dict:
        """What the page may see: never the login or the stream address."""
        return {"id": self.id, "name": self.name, "kind": self.kind, "host": self.host, "ptz": self.ptz,
                "local_only": self.local_only}  # fmt: skip


def new_id() -> str:
    return "cam-" + secrets.token_hex(4)


_KNOWN = {f.name for f in fields(Camera)}


@dataclass
class Settings:
    path: Path
    cameras: list[Camera] = field(default_factory=list)

    @classmethod
    def load(cls, path: Path) -> "Settings":
        if not path.exists():
            return cls(path)
        data = json.loads(path.read_text(encoding="utf-8"))
        cams = [Camera(**{k: v for k, v in c.items() if k in _KNOWN}) for c in data.get("cameras", [])]
        return cls(path, cameras=cams)

    def camera(self, camera_id: str) -> Camera | None:
        return next((c for c in self.cameras if c.id == camera_id), None)

    def add(self, cam: Camera) -> None:
        """A new camera goes first: the viewer shows it (Change camera replaces the one shown)."""
        self.cameras = [cam, *[c for c in self.cameras if c.id != cam.id]]
        self.save()

    def remove(self, camera_id: str) -> bool:
        before = len(self.cameras)
        self.cameras = [c for c in self.cameras if c.id != camera_id]
        self.save()
        return len(self.cameras) != before

    def save(self) -> None:
        body = {"cameras": [asdict(c) for c in self.cameras]}
        tmp = self.path.with_name(self.path.name + ".tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(json.dumps(body, ensure_ascii=False, indent=2))
        with contextlib.suppress(OSError):  # (Windows: the mode is the folder's, the person's own)
            os.chmod(tmp, 0o600)
        os.replace(tmp, self.path)
