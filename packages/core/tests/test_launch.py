# SPDX-License-Identifier: Apache-2.0
import json
import socket
import sys
import urllib.request
from pathlib import Path

from PIL import Image
from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route

from home_core import launch

FAKE = str(Path(__file__).with_name("fake_helper.py"))


def lan_ip() -> str | None:
    """This machine's address on its network, if it has one (no packets are sent)."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("192.0.2.1", 9))
            ip = s.getsockname()[0]
        except OSError:
            return None
    return None if ip.startswith("127.") else ip


def reachable(ip: str, port: int) -> bool:
    try:
        with socket.create_connection((ip, port), timeout=1):
            return True
    except OSError:
        return False


def test_run_app_serves_on_localhost_opens_the_browser_and_cleans_up(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME_DATA_DIR", str(tmp_path))
    ready = json.dumps({"type": "ready", "url": "https://homepix.t.ts.net"})
    monkeypatch.setenv("HOME_HELPER_COMMAND", json.dumps([sys.executable, FAKE, "emit:" + ready, "wait"]))
    opened, seen = [], {}
    monkeypatch.setattr(launch.webbrowser, "open", opened.append)

    def make_asgi(ctx):
        seen["ctx"] = ctx
        return Starlette(routes=[Route("/api/health", lambda r: JSONResponse({"app": "homepix"}))])

    def fake_tray(app_name, icon, items, stop):
        ctx = seen["ctx"]
        with urllib.request.urlopen(f"http://127.0.0.1:{ctx.port}/api/health", timeout=5) as r:
            seen["health"] = json.load(r)
        seen["labels"] = [i.label for i in items]
        ip = lan_ip()
        seen["reachable_from_network"] = reachable(ip, ctx.port) if ip else False
        for _ in range(100):
            if ctx.tailnet_host():
                break
            __import__("time").sleep(0.05)
        seen["tailnet_host"] = ctx.tailnet_host()

    monkeypatch.setattr(launch.tray, "run", fake_tray)
    launch.run_app("homepix", 0, make_asgi, Image.new("RGBA", (16, 16)))

    ctx = seen["ctx"]
    assert seen["health"] == {"app": "homepix"}
    assert seen["reachable_from_network"] is False
    assert opened == [f"http://localhost:{ctx.port}/"]
    assert seen["labels"] == ["Open homepix", "Use on your phone", "Start with this computer", "Quit"]
    assert seen["tailnet_host"] == "homepix.t.ts.net"
    assert ctx.helper.status.state == "off"
    assert not ctx.places.instance_file.exists()


def test_a_second_start_opens_the_running_copy_instead(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME_DATA_DIR", str(tmp_path))
    opened = []
    monkeypatch.setattr(launch.webbrowser, "open", opened.append)
    monkeypatch.setattr(launch, "claim", lambda places, app, port: launch.Running("http://localhost:47250/"))
    called = []
    launch.run_app("homepix", 47250, lambda ctx: called.append(ctx), Image.new("RGBA", (16, 16)))
    assert opened == ["http://localhost:47250/"]
    assert called == []


def test_started_at_login_it_waits_quietly_in_the_tray(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("HOME_HELPER_COMMAND", json.dumps([sys.executable, FAKE, "wait"]))
    opened, trayed = [], []
    monkeypatch.setattr(launch.webbrowser, "open", opened.append)
    monkeypatch.setattr(launch.tray, "run", lambda app_name, icon, items, stop: trayed.append(app_name))
    launch.run_app(
        "homepix",
        0,
        lambda ctx: Starlette(routes=[Route("/api/health", lambda r: JSONResponse({"app": "homepix"}))]),
        Image.new("RGBA", (16, 16)),
        at_login=True,
    )
    assert trayed == ["homepix"]
    assert opened == []


def test_the_autostart_command_marks_a_start_at_login(monkeypatch):
    assert launch.start_command("homepix_server")[-1] == "--at-login"
    monkeypatch.setattr(launch.sys, "frozen", True, raising=False)
    assert launch.start_command("homepix_server") == [launch.sys.executable, "--at-login"]


def test_people_see_the_apps_display_name(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("HOME_HELPER_COMMAND", json.dumps([sys.executable, FAKE, "wait"]))
    monkeypatch.setattr(launch.webbrowser, "open", lambda url: None)
    seen = {}

    def fake_tray(app_name, icon, items, stop):
        seen["title"] = app_name
        seen["first"] = items[0].label

    def make(ctx):
        seen["helper_name"] = ctx.helper.app_name
        return Starlette(routes=[Route("/api/health", lambda r: JSONResponse({"app": "homepix"}))])

    monkeypatch.setattr(launch.tray, "run", fake_tray)
    launch.run_app("homepix", 0, make, Image.new("RGBA", (16, 16)), display_name="HomePix")
    assert seen == {"title": "HomePix", "first": "Open HomePix", "helper_name": "HomePix"}


def test_start_command_from_the_appimage_is_the_appimage_itself(monkeypatch):
    """Inside an AppImage, sys.executable is in a temporary mount gone after the next login: the entry names the
    AppImage file."""
    monkeypatch.setattr(launch.sys, "frozen", True, raising=False)
    monkeypatch.setattr(launch.sys, "executable", "/tmp/.mount_HomePiXyz/HomePix")
    monkeypatch.setenv("APPIMAGE", "/home/ann/Apps/HomePix-x86_64.AppImage")
    assert launch.start_command("homepix_server") == ["/home/ann/Apps/HomePix-x86_64.AppImage", "--at-login"]


def test_start_command_with_spaces_survives_the_login_entry(tmp_path, monkeypatch):
    from home_core import autostart

    monkeypatch.setattr(launch.sys, "frozen", True, raising=False)
    monkeypatch.setenv("APPIMAGE", "/home/ann/My Apps/HomePix-x86_64.AppImage")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setattr(autostart.sys, "platform", "linux")
    launch.Autostart("homepix", launch.start_command("homepix_server")).set(True)
    text = (tmp_path / "autostart" / "homepix.desktop").read_text()
    assert 'Exec="/home/ann/My Apps/HomePix-x86_64.AppImage" --at-login' in text


def test_quit_from_the_page_stops_the_tray(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("HOME_HELPER_COMMAND", json.dumps([sys.executable, FAKE, "wait"]))
    monkeypatch.setattr(launch.webbrowser, "open", lambda url: None)
    seen = {}

    def make(ctx):
        seen["ctx"] = ctx
        return Starlette(routes=[Route("/api/health", lambda r: JSONResponse({"app": "homepix"}))])

    def fake_tray(app_name, icon, items, stop):
        assert not stop.is_set()
        seen["ctx"].quit()
        seen["stopped"] = stop.wait(5)

    monkeypatch.setattr(launch.tray, "run", fake_tray)
    launch.run_app("homepix", 0, make, Image.new("RGBA", (16, 16)))
    assert seen["stopped"] is True
    assert seen["ctx"].autostart.app_name == "homepix"


def test_without_a_tray_the_app_keeps_running_until_quit(monkeypatch):
    """No tray on this desktop (pystray can't start): the app waits for Quit from the page instead of ending."""
    import threading
    import types

    from home_core import tray

    class NoTray:
        def __init__(self, *a, **k):
            pass

        def run(self):
            raise RuntimeError("no display")

        def stop(self):
            pass

    fake = types.SimpleNamespace(Icon=NoTray, Menu=lambda *a: None, MenuItem=lambda *a, **k: None)
    monkeypatch.setitem(sys.modules, "pystray", fake)
    stop = threading.Event()
    t = threading.Thread(target=tray.run, args=("HomePix", Image.new("RGBA", (16, 16)), [], stop), daemon=True)
    t.start()
    t.join(0.3)
    assert t.is_alive()
    stop.set()
    t.join(5)
    assert not t.is_alive()


def test_context_defaults_quit_nothing_and_start_with_computer_off():
    ctx = launch.LaunchContext(places=None, helper=None, secret="s", port=1, tailnet_host=lambda: None)
    ctx.quit()
    assert ctx.autostart.enabled() is False
    ctx.autostart.set(True)
    assert ctx.autostart.enabled() is False
