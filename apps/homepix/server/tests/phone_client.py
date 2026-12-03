# SPDX-License-Identifier: AGPL-3.0-or-later
"""A stand-in for the HomePix phone app (part 2): asks what's wanted, then sends in chunks, resuming from what
the computer already has. Used by the tests only."""

import hashlib
from pathlib import Path

from homepix_server.media.fingerprint import quick_hash


class PhoneClient:
    def __init__(self, client, token: str, headers: dict):
        self.client = client
        self.headers = headers | {"Authorization": f"Bearer {token}"}

    @staticmethod
    def describe(path: Path, phone_path: str) -> dict:
        b = path.read_bytes()
        return {"sha256": hashlib.sha256(b).hexdigest(), "fingerprint": quick_hash(path, len(b)), "size": len(b),
                "path": phone_path, "time": path.stat().st_mtime}  # fmt: skip

    def have(self, files: list[tuple[Path, str]]):
        return self.client.post(
            "/api/phone/have", headers=self.headers, json={"files": [self.describe(p, n) for p, n in files]}
        )

    def send(self, path: Path, phone_path: str, chunk: int = 4096, stop_after: int | None = None) -> dict:
        """Send one file (if it's wanted), from where the computer has it up to; stop_after: that many chunks,
        then stop (a cut-off upload). Returns the last answer ({} when it isn't wanted)."""
        about = self.describe(path, phone_path)
        want = {w["sha256"]: w["received"] for w in self.have([(path, phone_path)]).json()["want"]}
        if about["sha256"] not in want:
            return {}
        b, start, sent, last = path.read_bytes(), want[about["sha256"]], 0, {}
        while start < len(b) and (stop_after is None or sent < stop_after):
            part = b[start : start + chunk]
            r = self.client.put(
                f"/api/phone/file/{about['sha256']}",
                params={"path": phone_path, "time": about["time"]},
                headers=self.headers | {"Content-Range": f"bytes {start}-{start + len(part) - 1}/{len(b)}"},
                content=part,
            )
            last = r.json() | {"status": r.status_code}
            if r.status_code != 200:
                return last
            start, sent = last["received"], sent + 1
        return last
