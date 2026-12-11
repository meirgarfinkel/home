# SPDX-License-Identifier: Apache-2.0
"""Start with this computer: a per-person autostart entry, no admin rights needed. Linux: an XDG autostart
.desktop file; Windows: the Run key; a Mac: a LaunchAgent."""

import contextlib
import os
import plistlib
import subprocess
import sys
from pathlib import Path

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def _linux_entry(app_name: str) -> Path:
    config = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return config / "autostart" / f"{app_name}.desktop"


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
    return _linux_entry(app_name).is_file()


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
    entry = _linux_entry(app_name)
    if not on:
        entry.unlink(missing_ok=True)
        return
    entry.parent.mkdir(parents=True, exist_ok=True)
    exec_line = " ".join(_desktop_quote(part) for part in command)
    entry.write_text(
        f"[Desktop Entry]\nType=Application\nName={app_name}\nExec={exec_line}\nX-GNOME-Autostart-enabled=true\n"
    )


def _desktop_quote(part: str) -> str:
    """Quote one argument for a .desktop Exec line (double quotes, as the spec asks)."""
    if part and all(c.isalnum() or c in "/._-=:" for c in part):
        return part
    escaped = part.replace("\\", "\\\\").replace('"', '\\"').replace("`", "\\`").replace("$", "\\$")
    return f'"{escaped}"'
