# SPDX-License-Identifier: Apache-2.0
"""The tray icon (ADR 0013): the app's only window of its own. Some desktops show no tray icons (plain GNOME): then
the app keeps running until Quit from its page (the ☰ menu)."""

import logging
import threading
from collections.abc import Callable
from dataclasses import dataclass

from PIL.Image import Image


@dataclass(frozen=True)
class TrayItem:
    label: str
    action: Callable[[], None]
    checked: Callable[[], bool] | None = None
    default: bool = False
    quits: bool = False


log = logging.getLogger(__name__)


def run(app_name: str, icon: Image, items: list[TrayItem], stop: threading.Event) -> None:
    """Show the tray icon and block until an item that quits is chosen or `stop` is set (Quit from the page)."""
    try:
        import pystray  # loaded here: it needs a desktop, which tests and CI don't have
    except Exception as e:  # noqa: BLE001 - no tray of any kind here
        log.warning("no tray icon (%s): quit from the page", e)
        stop.wait()
        return

    def menu_item(item: TrayItem) -> pystray.MenuItem:
        def act(tray_icon, _menu_item) -> None:
            item.action()
            if item.quits:
                tray_icon.stop()

        checked = (lambda _menu_item: item.checked()) if item.checked else None
        return pystray.MenuItem(item.label, act, checked=checked, default=item.default)

    tray_icon = pystray.Icon(app_name, icon, app_name, menu=pystray.Menu(*(menu_item(i) for i in items)))

    def watch() -> None:
        stop.wait()
        tray_icon.stop()

    threading.Thread(target=watch, daemon=True, name="tray-stop").start()
    try:
        tray_icon.run()
    except Exception as e:  # noqa: BLE001 - no tray on this desktop
        log.warning("no tray icon (%s): quit from the page", e)
        stop.wait()
    stop.set()  # (the watcher ends too)
