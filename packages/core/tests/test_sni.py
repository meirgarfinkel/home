# SPDX-License-Identifier: Apache-2.0
import sys

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="the Linux tray")

from jeepney import HeaderFields, MessageType  # noqa: E402
from PIL import Image  # noqa: E402

from home_core import sni  # noqa: E402
from home_core.tray import TrayItem  # noqa: E402


class FakeConn:
    def __init__(self):
        self.sent = []

    def send(self, msg):
        self.sent.append(msg)


class Call:
    def __init__(self, path, iface, member, body=()):
        class H:
            fields = {HeaderFields.path: path, HeaderFields.interface: iface, HeaderFields.member: member}
            message_type = MessageType.method_call

        self.header, self.body = H(), body


@pytest.fixture
def tray():
    done = []
    on = {"v": False}
    items = [
        TrayItem("Open Ann_App", lambda: done.append("open"), default=True),
        TrayItem("Start with this computer", lambda: on.update(v=not on["v"]), checked=lambda: on["v"]),
        TrayItem("Quit", lambda: done.append("quit"), quits=True),
    ]
    t = sni.StatusNotifier("annapp", Image.new("RGBA", (64, 64), (10, 20, 30, 255)), items, FakeConn())
    t.running = True
    t.done = done
    return t


def test_the_icon_is_argb_at_several_sizes():
    maps = sni.pixmaps(Image.new("RGBA", (8, 8), (1, 2, 3, 255)))
    assert [w for w, _, _ in maps] == list(sni.ICON_SIZES)
    w, h, data = maps[0]
    assert len(data) == w * h * 4 and data[:4] == bytes([255, 1, 2, 3])


def test_the_panel_reads_the_item(tray):
    sig, (props,) = tray.answer(Call(sni.ITEM_PATH, sni.PROPS_IFACE, "GetAll", ("org.kde.StatusNotifierItem",)))
    assert sig == "a{sv}" and props["Menu"] == ("o", "/MenuBar") and props["ItemIsMenu"] == ("b", False)
    assert props["ToolTip"][1][2] == ""  # no hover tooltip


def test_the_menu_layout(tray):
    sig, (rev, (root, _props, children)) = tray.answer(Call(sni.MENU_PATH, sni.MENU_IFACE, "GetLayout", (0, -1, [])))
    assert sig == "u(ia{sv}av)" and root == 0
    labels = [c[1][1]["label"][1] for c in children]
    assert labels == ["Open Ann__App", "Start with this computer", "Quit"]  # (an underscore isn't a shortcut)
    assert children[1][1][1]["toggle-state"] == ("i", 0)


def test_left_click_opens(tray):
    assert tray.answer(Call(sni.ITEM_PATH, sni.ITEM_IFACE, "Activate", (0, 0))) == ("", ())
    assert tray.done == ["open"]


def test_choosing_a_switch_updates_the_menu(tray):
    tray.answer(Call(sni.MENU_PATH, sni.MENU_IFACE, "Event", (2, "clicked", ("i", 0), 0)))
    _, (rev, (_, _, children)) = tray.answer(Call(sni.MENU_PATH, sni.MENU_IFACE, "GetLayout", (0, -1, [])))
    assert children[1][1][1]["toggle-state"] == ("i", 1) and rev == 2
    assert tray.conn.sent[-1].header.fields[HeaderFields.member] == "LayoutUpdated"


def test_quit_stops_it(tray):
    tray.answer(Call(sni.MENU_PATH, sni.MENU_IFACE, "Event", (3, "clicked", ("i", 0), 0)))
    assert tray.done == ["quit"] and tray.running is False


def test_the_page_can_stop_it_from_another_thread(tray):
    tray.stop()
    assert tray.running is False
    wake = tray.conn.sent[-1]
    assert wake.header.fields[HeaderFields.member] == "Ping"
    assert wake.header.fields[HeaderFields.destination] == tray.name
    assert tray.answer(Call(sni.ITEM_PATH, "org.freedesktop.DBus.Peer", "Ping")) == ("", ())


def test_an_unknown_call_is_refused(tray):
    assert tray.answer(Call(sni.ITEM_PATH, sni.ITEM_IFACE, "Explode")) is None


def test_an_item_can_change_its_words_and_show_only_when_wanted():
    offer = {"v": None}
    item = TrayItem(lambda: f"Update to Ann App {offer['v']}", lambda: None, visible=lambda: offer["v"] is not None)
    t = sni.StatusNotifier("annapp", Image.new("RGBA", (8, 8)), [item], FakeConn())
    assert t.menu.props(1)["visible"] == ("b", False)
    offer["v"] = "0.2.0"
    t.refresh()
    assert t.menu.props(1)["visible"] == ("b", True) and t.menu.props(1)["label"] == ("s", "Update to Ann App 0.2.0")
    assert t.conn.sent[-1].header.fields[HeaderFields.member] == "LayoutUpdated"
