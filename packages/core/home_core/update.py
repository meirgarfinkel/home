# SPDX-License-Identifier: Apache-2.0
"""The update check (the installers spec): once a day an installed app looks at the project's GitHub releases for
a newer `<app>-<version>`, downloads the file for how it was installed, checks it against the release's SHA-256
list, and only then offers "Update to <Name> <version>" in the tray. Nothing installs itself: the owner chooses.

Choosing it: an AppImage is replaced where it lies and started again; on Windows the installer runs silently and
starts the app again; a .deb opens in the system's software installer (it needs the owner's password); on a Mac
the app is copied out of the new disk image over the old one and started again. A .deb on a computer with no
screen can't open an installer: its page says the command to type. Linux files are per processor (x86_64,
aarch64). An app run from source has no version and checks nothing.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import platform
import re
import shutil
import subprocess
import sys
import threading
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from .desktop import headless

log = logging.getLogger("home_core.update")

RELEASES = "https://api.github.com/repos/meirgarfinkel/home/releases?per_page=50"
FIRST_CHECK_S = 60
EVERY_S = 24 * 60 * 60
CHUNK = 1 << 20


def current_version() -> str:
    """The version an installed app was built as (version.txt in its bundle); "" when run from source."""
    if not getattr(sys, "frozen", False):
        return ""
    try:
        return (Path(getattr(sys, "_MEIPASS", "")) / "version.txt").read_text().strip()
    except OSError:
        return ""


def install_kind() -> str | None:
    """How this copy was installed: appimage, deb, windows or mac; None from source (or anything else)."""
    if not getattr(sys, "frozen", False):
        return None
    if os.environ.get("APPIMAGE"):
        return "appimage"
    if sys.platform == "win32":
        return "windows"
    if sys.platform == "darwin" and mac_bundle() is not None:
        return "mac"
    if sys.platform == "linux" and sys.executable.startswith("/opt/"):
        return "deb"
    return None


def version_key(version: str) -> tuple[int, ...] | None:
    return tuple(int(p) for p in version.split(".")) if re.fullmatch(r"\d+(\.\d+){1,3}", version) else None


def machine() -> str:
    """This computer's processor as Linux names it: x86_64, or aarch64 (a Raspberry Pi, an ARM server)."""
    found = platform.machine().lower()
    return "aarch64" if found in ("aarch64", "arm64") else found


def _arm(machine_name: str) -> bool:
    return machine_name in ("aarch64", "arm64")


def asset_name(app: str, name: str, version: str, kind: str, machine_name: str = "x86_64") -> str:
    """The release's file for how this copy was installed, on this processor (Linux: x86_64 or aarch64)."""
    arm = _arm(machine_name)
    return {
        "appimage": f"{name}-{version}-{'aarch64' if arm else 'x86_64'}.AppImage",
        "deb": f"{app}_{version}_{'arm64' if arm else 'amd64'}.deb",
        "windows": f"{name}-{version}-Setup.exe",
        "mac": f"{name}-{version}-arm64.dmg",
    }[kind]


def sums_name(kind: str, machine_name: str = "x86_64") -> str:
    """The SHA-256 list for that file: each build uploads its own to the one release."""
    if kind in ("windows", "mac"):
        return f"SHA256SUMS.{kind}"
    return "SHA256SUMS.arm64" if _arm(machine_name) else "SHA256SUMS"


def mac_bundle(executable: str | None = None) -> Path | None:
    """The .app a Mac copy runs from (<Name>.app/Contents/MacOS/<app>), or None."""
    exe = Path(executable or sys.executable)
    if len(exe.parents) > 2 and exe.parent.name == "MacOS" and exe.parents[2].suffix == ".app":
        return exe.parents[2]
    return None


@dataclass(frozen=True)
class Offer:
    version: str
    path: Path  # the downloaded, checked file


def newest(releases: list[dict], app: str, current: str) -> tuple[str, dict] | None:
    """The newest release of this app newer than the current version: (version, release)."""
    now = version_key(current)
    best: tuple[tuple[int, ...], str, dict] | None = None
    for r in releases:
        if r.get("draft") or r.get("prerelease"):
            continue
        m = re.fullmatch(rf"{re.escape(app)}-(\d+(?:\.\d+){{1,3}})", r.get("tag_name", ""))
        key = version_key(m.group(1)) if m else None
        if key and now and key > now and (best is None or key > best[0]):
            best = (key, m.group(1), r)
    return (best[1], best[2]) if best else None


def newest_release(app: str, get=None) -> str | None:
    """The newest release's version of this app, for a copy run from source (which has none of its own)."""
    with (get or _get)(RELEASES) as resp:
        found = newest(json.load(resp), app, "0.0")
    return found[0] if found else None


def expected_hash(sums: str, file: str) -> str | None:
    for line in sums.splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[1].lstrip("*") == file and re.fullmatch(r"[0-9a-f]{64}", parts[0]):
            return parts[0]
    return None


def _get(url: str, timeout: float = 30):
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": "home-apps"})
    return urllib.request.urlopen(req, timeout=timeout)  # noqa: S310 - https URLs from the constant and GitHub


class Updater:
    """Checks in the background; `offer` is set once a newer version is downloaded and checked."""

    def __init__(
        self,
        app: str,
        name: str,
        version: str,
        kind: str,
        folder: Path,
        on_change: Callable[[], None] = lambda: None,
        get=_get,
        machine_name: str | None = None,
    ) -> None:
        self.app, self.name, self.version, self.kind, self.folder = app, name, version, kind, folder
        self.machine = machine_name or machine()
        self.on_change = on_change
        self._get = get
        self.offer: Offer | None = None
        self._stop = threading.Event()
        self._checking = threading.Lock()  # (the daily check and the page's Check now: one at a time)

    def start(self) -> None:
        threading.Thread(target=self._loop, name="update-check", daemon=True).start()

    def stop(self) -> None:
        self._stop.set()

    def _loop(self) -> None:
        wait = FIRST_CHECK_S
        while not self._stop.wait(wait):
            try:
                self.check()
            except Exception:  # noqa: BLE001 - offline, GitHub busy: try again tomorrow
                log.info("update check failed", exc_info=True)
            wait = EVERY_S

    def check(self) -> Offer | None:
        """Look once; download and check a newer version if there is one."""
        with self._checking:
            return self._check()

    def _check(self) -> Offer | None:
        with self._get(RELEASES) as resp:
            found = newest(json.load(resp), self.app, self.version)
        if found is None:
            return None
        version, release = found
        if self.offer and self.offer.version == version:
            return self.offer
        assets = {a["name"]: a["browser_download_url"] for a in release.get("assets", [])}
        file = asset_name(self.app, self.name, version, self.kind, self.machine)
        sums = sums_name(self.kind, self.machine)
        if file not in assets or sums not in assets:
            return None  # (not built for this system yet)
        with self._get(assets[sums]) as resp:
            want = expected_hash(resp.read().decode("ascii", "replace"), file)
        if want is None:
            return None
        path = self._download(assets[file], file, want)
        self.offer = Offer(version, path)
        self.on_change()
        return self.offer

    def _download(self, url: str, file: str, want: str) -> Path:
        self.folder.mkdir(parents=True, exist_ok=True)
        part, done = self.folder / f"{file}.part", self.folder / file
        h = hashlib.sha256()
        with self._get(url, timeout=120) as resp, open(part, "wb") as out:
            while chunk := resp.read(CHUNK):
                h.update(chunk)
                out.write(chunk)
        if h.hexdigest() != want:
            part.unlink(missing_ok=True)
            raise ValueError(f"{file} doesn't match its SHA-256: not offered")
        os.replace(part, done)
        for old in self.folder.iterdir():  # (only the newest download is kept)
            if old != done:
                old.unlink(missing_ok=True)
        return done

    @property
    def label(self) -> str:
        return f"Update to {self.name} {self.offer.version}" if self.offer else ""

    @property
    def by_hand(self) -> str | None:
        """A .deb on a computer with no screen has no software installer to open: the command to type instead."""
        if self.kind == "deb" and self.offer is not None and headless():
            return f"sudo apt install {self.offer.path}"
        return None

    @property
    def quits(self) -> bool:
        """Whether choosing the update closes the app (it starts again updated): yes but for a .deb."""
        return self.kind in ("appimage", "windows", "mac")

    def apply(self) -> None:
        offer = self.offer
        if offer is None:
            return
        if self.kind == "appimage":
            apply_appimage(offer.path, Path(os.environ["APPIMAGE"]))
        elif self.kind == "windows":
            flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
            subprocess.Popen(  # noqa: S603 - the checked installer
                [str(offer.path), "/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART"], creationflags=flags, close_fds=True
            )
        elif self.kind == "mac":
            bundle = mac_bundle()
            if bundle is not None:
                apply_mac(offer.path, bundle, self.name)
        elif self.kind == "deb" and not headless():
            subprocess.Popen(["xdg-open", str(offer.path)], start_new_session=True)  # noqa: S603, S607


def apply_appimage(new: Path, appimage: Path) -> None:
    """Put the checked AppImage where the running one lies (the same path, so Auto start keeps
    working), then start it again once this copy has quit."""
    staged = appimage.with_name(f".{appimage.name}.new")
    shutil.copyfile(new, staged)
    staged.chmod(0o755)
    os.replace(staged, appimage)
    subprocess.Popen(  # noqa: S603, S607 - waits for this copy to let go, then starts the new one
        ["sh", "-c", 'sleep 3; exec "$0" --at-login', str(appimage)], start_new_session=True, close_fds=True
    )


# Run once this copy has quit: the disk image is opened where nobody sees it, its app copied beside the old one,
# put in its place, and started again in the tray. Should anything fail, the old app stays.
MAC_SCRIPT = r"""
pid="$1"; dmg="$2"; bundle="$3"; name="$4"
while kill -0 "$pid" 2>/dev/null; do sleep 1; done
mnt="$(mktemp -d)"
hdiutil attach -nobrowse -readonly -mountpoint "$mnt" "$dmg" >/dev/null || exit 1
new="$bundle.new"
rm -rf "$new"
if ditto "$mnt/$name.app" "$new"; then
  rm -rf "$bundle.old" && mv "$bundle" "$bundle.old" && mv "$new" "$bundle" && rm -rf "$bundle.old"
fi
hdiutil detach "$mnt" >/dev/null
rmdir "$mnt" 2>/dev/null
exec /usr/bin/open -g -a "$bundle" --args --at-login
"""


def apply_mac(dmg: Path, bundle: Path, name: str) -> None:
    """Replace the running .app from the checked disk image once this copy has quit, then start it again."""
    subprocess.Popen(  # noqa: S603, S607 - the checked disk image, the app's own bundle
        ["/bin/sh", "-c", MAC_SCRIPT, "sh", str(os.getpid()), str(dmg), str(bundle), name],
        start_new_session=True,
        close_fds=True,
    )
