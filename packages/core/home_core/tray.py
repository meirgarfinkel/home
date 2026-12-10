# SPDX-License-Identifier: Apache-2.0
"""The tray icon (ADR 0013): the app's only window of its own."""

import sys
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


def run(app_name: str, icon: Image, items: list[TrayItem]) -> None:
    """Show the tray icon and block until an item that quits is chosen. On Linux, a StatusNotifierItem with its
    menu (sni.py) where the desktop takes one; otherwise pystray."""
    if sys.platform == "linux":
        from . import sni

        if sni.run(app_name, icon, items):
            return
    import pystray  # loaded here: it needs a desktop, which tests and CI don't have

    def menu_item(item: TrayItem) -> pystray.MenuItem:
        def act(tray_icon, _menu_item) -> None:
            item.action()
            if item.quits:
                tray_icon.stop()

        checked = (lambda _menu_item: item.checked()) if item.checked else None
        return pystray.MenuItem(item.label, act, checked=checked, default=item.default)

    pystray.Icon(app_name, icon, app_name, menu=pystray.Menu(*(menu_item(i) for i in items))).run()
