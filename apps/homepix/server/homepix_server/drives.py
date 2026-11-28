# SPDX-License-Identifier: AGPL-3.0-or-later
"""Which drive a folder is on, so a library is found again after its drive is unplugged and plugged back in,
even at another mount point (Linux) or under another letter (Windows).

A library is stored as (drive id, folder inside the drive). The drive id is the filesystem's UUID on Linux
(`uuid:...`), or the mount point when a filesystem has none (`mount:/...`), and the volume GUID on Windows
(`volume:...`).
"""

import os
import sys
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class DriveRef:
    drive_id: str
    rel_root: str  # the folder inside the drive, with '/' separators ('' for the drive itself)
    mount: Path
    label: str


def identify(path: Path) -> DriveRef:
    path = path.resolve()
    if sys.platform == "win32":
        return _identify_windows(path)
    mount, source = _linux_mount_of(path)
    uuid = _linux_uuid_of(source)
    drive_id = f"uuid:{uuid}" if uuid else f"mount:{mount}"
    rel = path.relative_to(mount).as_posix() if path != mount else ""
    label = path.name if rel else (mount.name or str(mount))
    return DriveRef(drive_id=drive_id, rel_root="" if rel == "." else rel, mount=mount, label=label)


def locate(drive_id: str, rel_root: str) -> Path | None:
    """The library folder's path now, or None when its drive is unplugged or the folder isn't there."""
    if sys.platform == "win32":
        mount = _locate_windows(drive_id)
    elif drive_id.startswith("mount:"):
        mount = Path(drive_id[len("mount:") :])
        if not mount.is_dir():
            mount = None
    elif drive_id.startswith("uuid:"):
        mount = _linux_mount_of_uuid(drive_id[len("uuid:") :])
    else:
        mount = None
    if mount is None:
        return None
    folder = mount / rel_root if rel_root else mount
    return folder if folder.is_dir() else None


# --- Linux -------------------------------------------------------------------------------------------


def _unescape(field: str) -> str:
    """mountinfo writes spaces and the like as octal escapes (\\040)."""
    out, i = [], 0
    while i < len(field):
        if field[i] == "\\" and i + 3 < len(field) and field[i + 1 : i + 4].isdigit():
            out.append(chr(int(field[i + 1 : i + 4], 8)))
            i += 4
        else:
            out.append(field[i])
            i += 1
    return "".join(out)


def _linux_mounts() -> list[tuple[Path, str]]:
    """(mount point, source device) for every mount, from /proc/self/mountinfo."""
    mounts = []
    with open("/proc/self/mountinfo", encoding="utf-8") as f:
        for line in f:
            left, _, right = line.partition(" - ")
            parts, after = left.split(), right.split()
            if len(parts) >= 5 and len(after) >= 2:
                mounts.append((Path(_unescape(parts[4])), _unescape(after[1])))
    return mounts


def _linux_mount_of(path: Path) -> tuple[Path, str]:
    best: tuple[Path, str] = (Path("/"), "")
    for mount, source in _linux_mounts():
        if (path == mount or mount in path.parents) and len(mount.parts) >= len(best[0].parts):
            best = (mount, source)
    return best


def _linux_uuid_of(source: str) -> str | None:
    by_uuid = Path("/dev/disk/by-uuid")
    if not source.startswith("/dev/") or not by_uuid.is_dir():
        return None
    device = os.path.realpath(source)
    for link in by_uuid.iterdir():
        if os.path.realpath(link) == device:
            return link.name
    return None


def _linux_mount_of_uuid(uuid: str) -> Path | None:
    link = Path("/dev/disk/by-uuid") / uuid
    if not link.exists():
        return None
    device = os.path.realpath(link)
    for mount, source in _linux_mounts():
        if source.startswith("/dev/") and os.path.realpath(source) == device:
            return mount
    return None


# --- Windows -----------------------------------------------------------------------------------------


def _identify_windows(path: Path) -> DriveRef:  # pragma: no cover - checked on Windows
    import ctypes

    buf = ctypes.create_unicode_buffer(260)
    ctypes.windll.kernel32.GetVolumePathNameW(str(path), buf, 260)
    mount = Path(buf.value)
    guid = ctypes.create_unicode_buffer(64)
    if ctypes.windll.kernel32.GetVolumeNameForVolumeMountPointW(str(mount), guid, 64):
        drive_id = f"volume:{guid.value}"
    else:
        drive_id = f"mount:{mount}"
    rel = path.relative_to(mount).as_posix() if path != mount else ""
    label = path.name if rel else _windows_label(mount)
    return DriveRef(drive_id=drive_id, rel_root="" if rel == "." else rel, mount=mount, label=label)


def _windows_label(mount: Path) -> str:  # pragma: no cover
    import ctypes

    name = ctypes.create_unicode_buffer(261)
    ctypes.windll.kernel32.GetVolumeInformationW(str(mount), name, 261, None, None, None, None, 0)
    return f"{str(mount).rstrip(chr(92))} {name.value}".strip()


def _locate_windows(drive_id: str) -> Path | None:  # pragma: no cover
    import ctypes

    if drive_id.startswith("mount:"):
        mount = Path(drive_id[len("mount:") :])
        return mount if mount.is_dir() else None
    if not drive_id.startswith("volume:"):
        return None
    names = ctypes.create_unicode_buffer(1024)
    length = ctypes.c_ulong(0)
    if not ctypes.windll.kernel32.GetVolumePathNamesForVolumeNameW(
        drive_id[len("volume:") :], names, 1024, ctypes.byref(length)
    ):
        return None
    first = names.value
    return Path(first) if first else None
