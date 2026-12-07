# SPDX-License-Identifier: Apache-2.0
"""Start with this computer: a per-person autostart entry, no admin rights needed."""

import contextlib
import os
import subprocess
import sys
from pathlib import Path

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def _linux_entry(app_name: str) -> Path:
    config = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return config / "autostart" / f"{app_name}.desktop"


def enabled(app_name: str) -> bool:
    if sys.platform == "win32":
        import winreg

        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
                winreg.QueryValueEx(key, app_name)
        except OSError:
            return False
        return True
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
    entry = _linux_entry(app_name)
    if not on:
        entry.unlink(missing_ok=True)
        return
    entry.parent.mkdir(parents=True, exist_ok=True)
    exec_line = desktop_exec(command)
    entry.write_text(
        f"[Desktop Entry]\nType=Application\nName={app_name}\nExec={exec_line}\nX-GNOME-Autostart-enabled=true\n"
    )


def desktop_exec(command: list[str]) -> str:
    """A command as a .desktop file's Exec line."""
    return " ".join(_desktop_quote(part) for part in command)


def _desktop_quote(part: str) -> str:
    """Quote one argument for a .desktop Exec line (double quotes, as the spec asks)."""
    if part and all(c.isalnum() or c in "/._-=:" for c in part):
        return part
    escaped = part.replace("\\", "\\\\").replace('"', '\\"').replace("`", "\\`").replace("$", "\\$")
    return f'"{escaped}"'
