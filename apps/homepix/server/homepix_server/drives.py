# SPDX-License-Identifier: AGPL-3.0-or-later
"""Which drive a folder is on, so a library is found again after its drive is unplugged and plugged back in,
even at another mount point (Linux) or under another letter (Windows).

A library is stored as (drive id, folder inside the drive). The drive id is the filesystem's UUID on Linux
(`uuid:...`), or the mount point when a filesystem has none (`mount:/...`), and the volume GUID on Windows
(`volume:...`). On Linux the folder is relative to the filesystem's own root, not to where it's mounted, so
parts of one disk mounted in several places (btrfs subvolumes such as Fedora's `/` and `/home`, bind mounts)
are told apart.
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
    if sys.platform == "darwin":
        return _identify_mac(path)
    mount = _linux_mount_of(path)
    inside = path.relative_to(mount.point).as_posix() if path != mount.point else ""
    uuid = _linux_uuid_of(mount.source)
    label = path.name if inside else (mount.point.name or str(mount.point))
    if not uuid:
        return DriveRef(drive_id=f"mount:{mount.point}", rel_root=inside, mount=mount.point, label=label)
    rel = "/".join(p for p in (mount.fs_root.strip("/"), inside) if p)
    return DriveRef(drive_id=f"uuid:{uuid}", rel_root=rel, mount=mount.point, label=label)


def locate(drive_id: str, rel_root: str) -> Path | None:
    """The library folder's path now, or None when its drive is unplugged or the folder isn't there."""
    if sys.platform == "win32":
        mount = _locate_windows(drive_id)
        folder = (mount / rel_root if rel_root else mount) if mount else None
    elif drive_id.startswith("mount:"):
        mount = Path(drive_id[len("mount:") :])
        folder = mount / rel_root if rel_root else mount
    elif drive_id.startswith("uuid:"):
        folder = _linux_locate_uuid(drive_id[len("uuid:") :], rel_root)
    else:
        folder = None
    return folder if folder is not None and folder.is_dir() else None


# --- Linux -------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class _Mount:
    point: Path  # where it's mounted
    fs_root: str  # which folder of the filesystem is mounted there ("/" for all of it)
    source: str  # the device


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


def _read_mountinfo() -> str:
    with open("/proc/self/mountinfo", encoding="utf-8") as f:
        return f.read()


def _linux_mounts() -> list[_Mount]:
    mounts = []
    for line in _read_mountinfo().splitlines():
        left, _, right = line.partition(" - ")
        parts, after = left.split(), right.split()
        if len(parts) >= 5 and len(after) >= 2:
            mounts.append(_Mount(Path(_unescape(parts[4])), _unescape(parts[3]), _unescape(after[1])))
    return mounts


def _linux_mount_of(path: Path) -> _Mount:
    best = _Mount(Path("/"), "/", "")
    for m in _linux_mounts():
        if (path == m.point or m.point in path.parents) and len(m.point.parts) >= len(best.point.parts):
            best = m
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


def _linux_locate_uuid(uuid: str, rel_root: str) -> Path | None:
    """Where (uuid, folder inside the filesystem) is now: through the mount that shows the most specific part
    of the filesystem containing that folder."""
    best: tuple[int, Path] | None = None
    for m in _linux_mounts():
        if _linux_uuid_of(m.source) != uuid:
            continue
        root = m.fs_root.strip("/")
        if root and rel_root != root and not rel_root.startswith(root + "/"):
            continue
        rest = rel_root[len(root) :].strip("/")
        candidate = m.point / rest if rest else m.point
        if best is None or len(root) > best[0]:
            best = (len(root), candidate)
    return best[1] if best else None


# --- Mac ---------------------------------------------------------------------------------------------


def _device(path: Path) -> int:
    return os.stat(path).st_dev


def _mount_point(path: Path) -> Path:
    """The top folder of the drive a path is on: the last folder up that's still on the same drive."""
    dev = _device(path)
    while path.parent != path and _device(path.parent) == dev:
        path = path.parent
    return path


def _identify_mac(path: Path) -> DriveRef:
    """A Mac names its drives by where they're mounted (/Volumes/<name>), which stays the same each time one is
    plugged in, so the mount point is the drive's name here (the "mount:" kind of id)."""
    mount = _mount_point(path)
    inside = path.relative_to(mount).as_posix() if path != mount else ""
    label = path.name if inside else (mount.name or str(mount))
    return DriveRef(drive_id=f"mount:{mount}", rel_root=inside, mount=mount, label=label)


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
