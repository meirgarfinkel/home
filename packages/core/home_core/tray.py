# SPDX-License-Identifier: Apache-2.0
"""The tray icon (ADR 0013): the app's only window of its own."""

import sys
from collections.abc import Callable
from dataclasses import dataclass

from PIL.Image import Image


@dataclass(frozen=True)
class TrayItem:
    label: str | Callable[[], str]  # (a function: the words can change, e.g. "Update to HomePix 0.2.0")
    action: Callable[[], None]
    checked: Callable[[], bool] | None = None
    default: bool = False
    quits: bool | Callable[[], bool] = False
    visible: Callable[[], bool] | None = None  # (shown only while it gives True)

    def text(self) -> str:
        return self.label() if callable(self.label) else self.label

    def shown(self) -> bool:
        return self.visible() if self.visible else True

    def quitting(self) -> bool:
        return self.quits() if callable(self.quits) else self.quits


def run(
    app_name: str,
    icon: Image,
    items: list[TrayItem],
    on_ready: Callable[[Callable[[], None], Callable[[], None]], None] | None = None,
) -> None:
    """Show the tray icon and block until an item that quits is chosen. On Linux, a StatusNotifierItem with its
    menu (sni.py) where the desktop takes one; otherwise pystray. `on_ready` is given two functions, callable from
    any thread: one redraws the menu (an item's words or visibility changed), the other ends the tray as Quit does
    (the page chose the update)."""
    if sys.platform == "linux":
        from . import sni

        if sni.run(app_name, icon, items, on_ready):
            return
    import pystray  # loaded here: it needs a desktop, which tests and CI don't have

    def menu_item(item: TrayItem) -> pystray.MenuItem:
        def act(tray_icon, _menu_item) -> None:
            item.action()
            if item.quitting():
                tray_icon.stop()

        checked = (lambda _menu_item: item.checked()) if item.checked else None
        return pystray.MenuItem(
            lambda _menu_item: item.text(), act, checked=checked, default=item.default,
            visible=lambda _menu_item: item.shown(),
        )  # fmt: skip

    tray_icon = pystray.Icon(app_name, icon, app_name, menu=pystray.Menu(*(menu_item(i) for i in items)))
    if on_ready:
        on_ready(tray_icon.update_menu, tray_icon.stop)
    tray_icon.run()
