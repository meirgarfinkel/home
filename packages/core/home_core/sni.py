# SPDX-License-Identifier: Apache-2.0
"""The tray icon on Linux desktops, as a StatusNotifierItem with its menu over D-Bus (com.canonical.dbusmenu).

pystray's Linux menus need PyGObject (GTK), which pip can't install without the system's build headers; without it
pystray falls back to an X11 icon with no menu. Xfce, KDE, Cinnamon, MATE, Budgie and GNOME (with its
AppIndicator extension) all show StatusNotifierItems, menus included, so the apps speak it directly, with jeepney
(pure Python). Where no desktop takes them (no StatusNotifierWatcher on the session bus), tray.run uses pystray.
"""

from __future__ import annotations

import logging
import os
import threading
from collections.abc import Sequence
from typing import TYPE_CHECKING

from jeepney import (
    DBusAddress,
    HeaderFields,
    MatchRule,
    MessageType,
    new_error,
    new_method_call,
    new_method_return,
    new_signal,
)
from jeepney.bus_messages import message_bus
from jeepney.io.blocking import DBusConnection, open_dbus_connection
from PIL import Image

if TYPE_CHECKING:
    from .tray import TrayItem

log = logging.getLogger("home_core.sni")

WATCHER = "org.kde.StatusNotifierWatcher"
ITEM_PATH = "/StatusNotifierItem"
MENU_PATH = "/MenuBar"
ITEM_IFACE = "org.kde.StatusNotifierItem"
MENU_IFACE = "com.canonical.dbusmenu"
PROPS_IFACE = "org.freedesktop.DBus.Properties"
INTROSPECT_IFACE = "org.freedesktop.DBus.Introspectable"
PEER_IFACE = "org.freedesktop.DBus.Peer"
ICON_SIZES = (16, 22, 24, 32, 48, 64)


def pixmaps(icon: Image.Image) -> list[tuple[int, int, bytes]]:
    """The icon at the sizes panels use, each ARGB32 in network byte order (the spec's IconPixmap)."""
    out = []
    for size in ICON_SIZES:
        r, g, b, a = icon.convert("RGBA").resize((size, size), Image.Resampling.LANCZOS).split()
        out.append((size, size, Image.merge("RGBA", (a, r, g, b)).tobytes()))
    return out


class Menu:
    """The menu as dbusmenu lays it out: the root (0), then the items (1…n) in order."""

    def __init__(self, items: Sequence[TrayItem]) -> None:
        self.items = list(items)
        self.revision = 1

    def props(self, item_id: int) -> dict:
        if item_id == 0:
            return {"children-display": ("s", "submenu")}
        item = self.items[item_id - 1]
        p = {"label": ("s", item.text().replace("_", "__")), "enabled": ("b", True), "visible": ("b", item.shown())}
        if item.checked is not None:
            p["toggle-type"] = ("s", "checkmark")
            p["toggle-state"] = ("i", 1 if item.checked() else 0)
        return p

    def layout(self, parent: int = 0) -> tuple:
        if parent != 0:
            return (parent, self.props(parent), [])
        children = [("(ia{sv}av)", (i, self.props(i), [])) for i in range(1, len(self.items) + 1)]
        return (0, self.props(0), children)

    def item(self, item_id: int) -> TrayItem | None:
        return self.items[item_id - 1] if 1 <= item_id <= len(self.items) else None


class StatusNotifier:
    """One tray icon on the session bus; run() answers the panel until an item that quits is chosen."""

    def __init__(self, app_name: str, icon: Image.Image, items: Sequence[TrayItem], conn: DBusConnection) -> None:
        self.app_name = app_name
        self.menu = Menu(items)
        self.icon = pixmaps(icon)
        self.conn = conn
        self.name = f"org.kde.StatusNotifierItem-{os.getpid()}-1"
        self.running = False
        self._send_lock = threading.Lock()

    # What the panel reads.
    def item_props(self) -> dict:
        return {
            "Category": ("s", "ApplicationStatus"),
            "Id": ("s", self.app_name),
            "Title": ("s", self.app_name),
            "Status": ("s", "Active"),
            "WindowId": ("i", 0),
            "IconName": ("s", ""),
            "IconPixmap": ("a(iiay)", self.icon),
            "OverlayIconName": ("s", ""),
            "AttentionIconName": ("s", ""),
            "AttentionIconPixmap": ("a(iiay)", []),
            "ToolTip": ("(sa(iiay)ss)", ("", [], "", "")),  # (no hover tooltips: the menu says what it is)
            "ItemIsMenu": ("b", False),
            "Menu": ("o", MENU_PATH),
        }

    @staticmethod
    def menu_props() -> dict:
        return {
            "Version": ("u", 3),
            "TextDirection": ("s", "ltr"),
            "Status": ("s", "normal"),
            "IconThemePath": ("as", []),
        }

    # Choosing.
    def choose(self, item: TrayItem | None) -> None:
        if item is None:
            return
        try:
            item.action()
        except Exception:  # noqa: BLE001 - a failed action mustn't take the tray down
            log.exception("tray action %r failed", item.text())
        if item.quitting():
            self.running = False
            return
        self.refresh()  # (a checked item may have changed)

    def refresh(self) -> None:
        """Tell the panel the menu changed (from any thread)."""
        self.menu.revision += 1
        menu = DBusAddress(MENU_PATH, interface=MENU_IFACE)
        self.send(new_signal(menu, "LayoutUpdated", "ui", (self.menu.revision, 0)))

    def send(self, msg) -> None:
        with self._send_lock:  # (the menu's loop and the update check both send)
            self.conn.send(msg)

    def activate(self) -> None:
        """A left click: the default item (Open)."""
        self.choose(next((i for i in self.menu.items if i.default), None))

    # Answering.
    def answer(self, msg) -> tuple[str, tuple] | None:
        """The reply's signature and body for a method call, or None for "no such method"."""
        f = msg.header.fields
        path, iface, member = f.get(HeaderFields.path), f.get(HeaderFields.interface), f.get(HeaderFields.member)
        if iface == PROPS_IFACE:
            return self.answer_props(path, member, msg.body)
        if iface == PEER_IFACE:
            return ("", ()) if member == "Ping" else None
        if iface == INTROSPECT_IFACE or member == "Introspect":
            return ("s", (INTROSPECTION.get(path, "<node/>"),))
        if path == ITEM_PATH:
            return self.answer_item(member)
        if path == MENU_PATH:
            return self.answer_menu(member, msg.body)
        return None

    def answer_props(self, path, member, body) -> tuple[str, tuple] | None:
        props = self.item_props() if path == ITEM_PATH else self.menu_props() if path == MENU_PATH else {}
        if member == "GetAll":
            return ("a{sv}", (props,))
        if member == "Get" and body[1] in props:
            return ("v", (props[body[1]],))
        return None

    def answer_item(self, member) -> tuple[str, tuple] | None:
        if member == "Activate":
            self.activate()
        elif member not in ("SecondaryActivate", "ContextMenu", "Scroll", "ProvideXdgActivationToken"):
            return None
        return ("", ())

    def answer_menu(self, member, body) -> tuple[str, tuple] | None:
        m = self.menu
        match member:
            case "GetLayout":
                return ("u(ia{sv}av)", (m.revision, m.layout(body[0])))
            case "GetGroupProperties":
                ids = body[0] or list(range(len(m.items) + 1))
                return ("a(ia{sv})", ([(i, m.props(i)) for i in ids if i == 0 or m.item(i)],))
            case "GetProperty":
                return ("v", (m.props(body[0])[body[1]],))
            case "Event":
                if body[1] == "clicked":
                    self.choose(m.item(body[0]))
                return ("", ())
            case "EventGroup":
                for item_id, event, _data, _time in body[0]:
                    if event == "clicked":
                        self.choose(m.item(item_id))
                return ("ai", ([],))
            case "AboutToShow":
                return ("b", (False,))
            case "AboutToShowGroup":
                return ("aiai", ([], []))
        return None

    # The bus.
    def stop(self) -> None:
        """End run() from another thread (the page chose the update): a call to itself wakes the loop."""
        self.running = False
        me = DBusAddress(ITEM_PATH, bus_name=self.name, interface=PEER_IFACE)
        self.send(new_method_call(me, "Ping"))

    def register(self) -> None:
        """Tell the panel's watcher about this icon (sent, not waited on: the watcher calls back at once)."""
        watcher = DBusAddress("/StatusNotifierWatcher", bus_name=WATCHER, interface=WATCHER)
        self.send(new_method_call(watcher, "RegisterStatusNotifierItem", "s", (self.name,)))

    def run(self) -> None:
        self.conn.send_and_get_reply(message_bus.RequestName(self.name))
        rule = MatchRule(type="signal", sender="org.freedesktop.DBus", member="NameOwnerChanged")
        rule.add_arg_condition(0, WATCHER)
        self.conn.send_and_get_reply(message_bus.AddMatch(rule))
        self.register()
        self.running = True
        while self.running:
            msg = self.conn.receive()
            kind = msg.header.message_type
            if kind == MessageType.method_call:
                self.reply(msg)
            elif kind == MessageType.signal and msg.body[2:3] and msg.body[2]:
                self.register()  # (NameOwnerChanged: the panel restarted, a new watcher)

    def reply(self, msg) -> None:
        try:
            got = self.answer(msg)
        except Exception as e:  # noqa: BLE001 - a bad call gets an error, not a dead tray
            log.exception("tray call failed")
            self.send(new_error(msg, "org.freedesktop.DBus.Error.Failed", "s", (str(e),)))
            return
        if got is None:
            member = msg.header.fields.get(HeaderFields.member)
            self.send(new_error(msg, "org.freedesktop.DBus.Error.UnknownMethod", "s", (f"No {member} here",)))
        else:
            self.send(new_method_return(msg, *got))


def watcher_present(conn: DBusConnection) -> bool:
    reply = conn.send_and_get_reply(message_bus.NameHasOwner(WATCHER), timeout=2)
    return bool(reply.body[0])


def run(app_name: str, icon: Image.Image, items: Sequence[TrayItem], on_ready=None) -> bool:
    """Show the icon if this desktop takes StatusNotifierItems, and block until an item that quits is chosen (or
    the stop function given to `on_ready`, with the redraw one, is called).
    False (at once) if it doesn't, or there's no session bus."""
    try:
        conn = open_dbus_connection(bus="SESSION")
    except Exception:  # noqa: BLE001 - no session bus: not this way
        return False
    try:
        if not watcher_present(conn):
            return False
        tray = StatusNotifier(app_name, icon, items, conn)
        if on_ready:
            on_ready(tray.refresh, tray.stop)
        tray.run()
        return True
    finally:
        conn.close()


INTROSPECTION = {
    "/": f'<node><node name="{ITEM_PATH[1:]}"/><node name="{MENU_PATH[1:]}"/></node>',
    ITEM_PATH: f"""<node><interface name="{ITEM_IFACE}">
<method name="Activate"><arg type="i" direction="in"/><arg type="i" direction="in"/></method>
<method name="SecondaryActivate"><arg type="i" direction="in"/><arg type="i" direction="in"/></method>
<method name="ContextMenu"><arg type="i" direction="in"/><arg type="i" direction="in"/></method>
<method name="Scroll"><arg type="i" direction="in"/><arg type="s" direction="in"/></method>
<property name="Category" type="s" access="read"/><property name="Id" type="s" access="read"/>
<property name="Title" type="s" access="read"/><property name="Status" type="s" access="read"/>
<property name="WindowId" type="i" access="read"/><property name="IconName" type="s" access="read"/>
<property name="IconPixmap" type="a(iiay)" access="read"/><property name="ItemIsMenu" type="b" access="read"/>
<property name="Menu" type="o" access="read"/><property name="ToolTip" type="(sa(iiay)ss)" access="read"/>
</interface></node>""",
    MENU_PATH: f"""<node><interface name="{MENU_IFACE}">
<method name="GetLayout"><arg type="i" direction="in"/><arg type="i" direction="in"/><arg type="as" direction="in"/>
<arg type="u" direction="out"/><arg type="(ia{{sv}}av)" direction="out"/></method>
<method name="GetGroupProperties"><arg type="ai" direction="in"/><arg type="as" direction="in"/>
<arg type="a(ia{{sv}})" direction="out"/></method>
<method name="Event"><arg type="i" direction="in"/><arg type="s" direction="in"/><arg type="v" direction="in"/>
<arg type="u" direction="in"/></method>
<method name="AboutToShow"><arg type="i" direction="in"/><arg type="b" direction="out"/></method>
<signal name="LayoutUpdated"><arg type="u"/><arg type="i"/></signal>
<property name="Version" type="u" access="read"/>
</interface></node>""",
}
