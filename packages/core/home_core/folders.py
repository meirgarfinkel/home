# SPDX-License-Identifier: Apache-2.0
"""Opening the computer's own folder window, so people choose folders the way they always do (phase 3 design).

Linux: the desktop portal (the standard picker of whatever desktop is running), then zenity, then kdialog.
Windows: the system folder dialog. A Mac: the Finder's folder window (osascript). Each way is a function taking
the window's title and returning the chosen folder, None when cancelled, or raising Unavailable when it can't be
shown here. A computer with no screen (desktop.headless) shows none.

Where no window can be shown, the page asks for the folder's path instead (`choose` with what was typed).
"""

import secrets
import shutil
import subprocess
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote, urlparse

from .desktop import headless


class Unavailable(Exception):
    """This way of showing a folder window doesn't work on this computer."""


@dataclass(frozen=True)
class PickerUnavailable:
    reason: str


@dataclass(frozen=True)
class NotAFolder:
    """A typed path that isn't a folder on this computer; the reason, to show beside it."""

    reason: str


Backend = Callable[[str], Path | None]
Picker = Callable[[str], "Path | None | PickerUnavailable"]


def choose(pick: Picker, title: str, typed: str | None) -> Path | None | PickerUnavailable | NotAFolder:
    """The folder typed on the page if there is one (no window could be shown), else the folder window's."""
    if typed is None:
        return pick(title)
    path = Path(typed.strip()).expanduser()
    if not path.is_absolute():
        return NotAFolder("Type the folder's whole path, starting with /.")
    if not path.is_dir():
        return NotAFolder(f"There's no folder {path} on this computer.")
    return path


def pick_folder(title: str, backends: Sequence[Backend] | None = None) -> Path | None | PickerUnavailable:
    if backends is None and headless():
        return PickerUnavailable("This computer has no screen to show a folder window on.")
    for backend in backends if backends is not None else default_backends():
        try:
            return backend(title)
        except Unavailable:
            continue
    return PickerUnavailable("This computer couldn't show a folder window.")


def default_backends() -> list[Backend]:
    if sys.platform == "win32":
        return [windows]
    if sys.platform == "darwin":
        return [mac]
    return [portal, zenity, kdialog]


# --- Linux: the desktop portal -----------------------------------------------------------------------


def _portal_call(title: str) -> tuple[int, list[str]]:
    """Ask org.freedesktop.portal.FileChooser for a folder and wait for the answer: (response, uris)."""
    try:
        from jeepney import DBusAddress, MatchRule, message_bus, new_method_call
        from jeepney.io.blocking import open_dbus_connection
    except ImportError as e:
        raise Unavailable("jeepney isn't installed") from e
    try:
        conn = open_dbus_connection(bus="SESSION")
    except Exception as e:
        raise Unavailable(f"no session bus: {e}") from e
    with conn:
        token = "home" + secrets.token_hex(8)
        sender = conn.unique_name.lstrip(":").replace(".", "_")
        handle = f"/org/freedesktop/portal/desktop/request/{sender}/{token}"
        rule = MatchRule(type="signal", interface="org.freedesktop.portal.Request", member="Response", path=handle)
        conn.send_and_get_reply(message_bus.AddMatch(rule))
        chooser = DBusAddress(
            "/org/freedesktop/portal/desktop",
            bus_name="org.freedesktop.portal.Desktop",
            interface="org.freedesktop.portal.FileChooser",
        )
        options = {"handle_token": ("s", token), "directory": ("b", True), "modal": ("b", True)}
        with conn.filter(rule) as queue:
            reply = conn.send_and_get_reply(new_method_call(chooser, "OpenFile", "ssa{sv}", ("", title, options)))
            if reply.header.message_type.name == "error":
                raise Unavailable(f"the portal said no: {reply.body}")
            signal = conn.recv_until_filtered(queue)
    response, results = signal.body
    uris = results.get("uris", ("as", []))[1]
    return response, list(uris)


def portal(title: str, call: Callable[[str], tuple[int, list[str]]] = _portal_call) -> Path | None:
    response, uris = call(title)
    if response != 0 or not uris:
        return None
    return Path(unquote(urlparse(uris[0]).path))


# --- Linux: zenity and kdialog -----------------------------------------------------------------------


def _ask(cmd: list[str], run, which) -> Path | None:
    if which(cmd[0]) is None:
        raise Unavailable(f"{cmd[0]} isn't installed")
    done = run(cmd, capture_output=True, text=True)
    if done.returncode != 0:
        return None
    chosen = done.stdout.strip()
    return Path(chosen) if chosen else None


def zenity(title: str, run=subprocess.run, which=shutil.which) -> Path | None:
    return _ask(["zenity", "--file-selection", "--directory", f"--title={title}"], run, which)


def kdialog(title: str, run=subprocess.run, which=shutil.which) -> Path | None:
    return _ask(["kdialog", "--getexistingdirectory", str(Path.home()), "--title", title], run, which)


# --- Mac -----------------------------------------------------------------------------------------------


def mac(title: str, run=subprocess.run, which=shutil.which) -> Path | None:
    """The Finder's folder window, in front of the browser. Cancelling makes osascript fail (error -128)."""
    script = (
        "on run argv\n"
        "  tell application (path to frontmost application as text)\n"
        "    return POSIX path of (choose folder with prompt (item 1 of argv))\n"
        "  end tell\n"
        "end run"
    )
    chosen = _ask(["osascript", "-e", script, title], run, which)
    return Path(str(chosen).rstrip("/") or "/") if chosen else None


# --- Windows -----------------------------------------------------------------------------------------


def windows(title: str) -> Path | None:  # pragma: no cover - checked by hand on Windows (phase 3's Windows run)
    try:
        import tkinter
        from tkinter import filedialog
    except ImportError as e:
        raise Unavailable("no folder dialog available") from e
    root = tkinter.Tk()
    root.withdraw()
    root.attributes("-topmost", True)  # in front of the browser
    try:
        chosen = filedialog.askdirectory(title=title, mustexist=True, parent=root)
    finally:
        root.destroy()
    return Path(chosen) if chosen else None
