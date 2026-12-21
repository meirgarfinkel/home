# SPDX-License-Identifier: Apache-2.0
"""Auto start: a per-person autostart entry, no admin rights needed. Linux: an XDG autostart
.desktop file, or with no screen (desktop.headless) a systemd user service started at boot (linger, so before
anyone logs in); Windows: the Run key; a Mac: a LaunchAgent."""

import contextlib
import os
import plistlib
import subprocess
import sys
from pathlib import Path

from .desktop import headless

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def _linux_entry(app_name: str) -> Path:
    config = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return config / "autostart" / f"{app_name}.desktop"


def _linux_service(app_name: str) -> Path:
    config = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return config / "systemd" / "user" / f"{app_name}.service"


def _systemd(*command: str) -> None:
    """Best effort: without systemd (or with linger refused) the file is still there for the next login."""
    with contextlib.suppress(OSError, subprocess.SubprocessError):
        subprocess.run(list(command), check=False, capture_output=True, timeout=30)  # noqa: S603


def _mac_entry(app_name: str) -> Path:
    return Path.home() / "Library" / "LaunchAgents" / f"{mac_label(app_name)}.plist"


def mac_label(app_name: str) -> str:
    return f"home.{app_name}"


def _mac_arguments(command: list[str]) -> list[str]:
    """A built app is started the Mac way, in the background (`open -g`), so the Dock and the tray know it."""
    exe = Path(command[0])
    bundle = exe.parents[2] if len(exe.parents) > 2 else None
    if bundle is not None and bundle.suffix == ".app" and exe.parent.name == "MacOS":
        return ["/usr/bin/open", "-g", "-a", str(bundle), "--args", *command[1:]]
    return command


def enabled(app_name: str) -> bool:
    if sys.platform == "win32":
        import winreg

        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
                winreg.QueryValueEx(key, app_name)
        except OSError:
            return False
        return True
    if sys.platform == "darwin":
        return _mac_entry(app_name).is_file()
    return _linux_entry(app_name).is_file() or _linux_service(app_name).is_file()


def set(app_name: str, command: list[str], on: bool) -> None:  # noqa: A001 - autostart.set reads well
    if sys.platform == "win32":
        import winreg

        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            if on:
                winreg.SetValueEx(key, app_name, 0, winreg.REG_SZ, subprocess.list2cmdline(command))
            else:
                with contextlib.suppress(FileNotFoundError):
                    winreg.DeleteValue(key, app_name)
        return
    if sys.platform == "darwin":
        entry = _mac_entry(app_name)
        if not on:
            entry.unlink(missing_ok=True)
            return
        entry.parent.mkdir(parents=True, exist_ok=True)
        plist = {"Label": mac_label(app_name), "ProgramArguments": _mac_arguments(command), "RunAtLoad": True}
        entry.write_bytes(plistlib.dumps(plist))
        return
    service = _linux_service(app_name)
    if service.is_file() and not on:
        _systemd("systemctl", "--user", "disable", service.name)
        service.unlink()
        _systemd("systemctl", "--user", "daemon-reload")
    if on and headless():
        _set_service(app_name, service, command)
        return
    entry = _linux_entry(app_name)
    if not on:
        entry.unlink(missing_ok=True)
        return
    entry.parent.mkdir(parents=True, exist_ok=True)
    exec_line = " ".join(_desktop_quote(part) for part in command)
    entry.write_text(
        f"[Desktop Entry]\nType=Application\nName={app_name}\nExec={exec_line}\nX-GNOME-Autostart-enabled=true\n"
    )


def _set_service(app_name: str, service: Path, command: list[str]) -> None:
    """Restart=always: an update that closes the app (an AppImage replaced) comes back as the new version."""
    service.parent.mkdir(parents=True, exist_ok=True)
    exec_line = " ".join(_desktop_quote(part) for part in command)  # (systemd reads the same quoting)
    service.write_text(
        f"[Unit]\nDescription={app_name}\nAfter=network-online.target\nWants=network-online.target\n\n"
        f"[Service]\nExecStart={exec_line}\nRestart=always\nRestartSec=5\n\n"
        "[Install]\nWantedBy=default.target\n"
    )
    _systemd("systemctl", "--user", "daemon-reload")
    _systemd("systemctl", "--user", "enable", service.name)
    _systemd("loginctl", "enable-linger")


def _desktop_quote(part: str) -> str:
    """Quote one argument for a .desktop Exec line (double quotes, as the spec asks)."""
    if part and all(c.isalnum() or c in "/._-=:" for c in part):
        return part
    escaped = part.replace("\\", "\\\\").replace('"', '\\"').replace("`", "\\`").replace("$", "\\$")
    return f'"{escaped}"'
