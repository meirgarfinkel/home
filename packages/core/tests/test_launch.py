# SPDX-License-Identifier: Apache-2.0
import json
import socket
import sys
import threading
import urllib.request
from pathlib import Path

import pytest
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

    def fake_tray(app_name, icon, items, on_ready=None):
        ctx = seen["ctx"]
        with urllib.request.urlopen(f"http://127.0.0.1:{ctx.port}/api/health", timeout=5) as r:
            seen["health"] = json.load(r)
        seen["labels"] = [i.text() for i in items]
        ip = lan_ip()
        seen["reachable_from_network"] = reachable(ip, ctx.port) if ip else False
        for _ in range(100):
            if ctx.tailnet_host():
                break
            __import__("time").sleep(0.05)
        seen["tailnet_host"] = ctx.tailnet_host()
        stopped = []
        on_ready(lambda: None, lambda: stopped.append(True))
        ctx.updates.stop_app()
        seen["stops_the_tray"] = stopped == [True]

    monkeypatch.setattr(launch.tray, "run", fake_tray)
    launch.run_app("homepix", 0, make_asgi, Image.new("RGBA", (16, 16)))

    ctx = seen["ctx"]
    assert seen["health"] == {"app": "homepix"}
    assert seen["reachable_from_network"] is False
    assert opened == [f"http://localhost:{ctx.port}/"]
    assert seen["labels"] == ["Open homepix", "Use on your phone", "Auto start", "Quit"]
    assert seen["tailnet_host"] == "homepix.t.ts.net"
    assert ctx.updates.status()["can_update"] is False
    assert ctx.updates.status()["version"] is None
    assert seen["stops_the_tray"]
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
    monkeypatch.setattr(launch.tray, "run", lambda app_name, icon, items, on_ready=None: trayed.append(app_name))
    launch.run_app(
        "homepix",
        0,
        lambda ctx: Starlette(routes=[Route("/api/health", lambda r: JSONResponse({"app": "homepix"}))]),
        Image.new("RGBA", (16, 16)),
        at_login=True,
    )
    assert trayed == ["homepix"]
    assert opened == []


def test_from_source_the_autostart_command_is_the_repos_own_python(tmp_path, monkeypatch):
    monkeypatch.setattr(launch, "REPO", tmp_path)
    monkeypatch.setattr(launch.sys, "platform", "linux")
    monkeypatch.setattr(launch.sys, "executable", "/cache/uv/passing/bin/python")
    assert launch.start_command("homepix_server")[0] == "/cache/uv/passing/bin/python"  # (no other to use)
    own = tmp_path / ".venv" / "bin" / "python"
    own.parent.mkdir(parents=True)
    own.touch()
    assert launch.start_command("homepix_server") == [str(own), "-m", "homepix_server", "--at-login"]


def test_the_autostart_command_marks_a_start_at_login(monkeypatch):
    assert launch.start_command("homepix_server")[-1] == "--at-login"
    monkeypatch.setattr(launch.sys, "frozen", True, raising=False)
    assert launch.start_command("homepix_server") == [launch.sys.executable, "--at-login"]


def test_people_see_the_apps_display_name(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("HOME_HELPER_COMMAND", json.dumps([sys.executable, FAKE, "wait"]))
    monkeypatch.setattr(launch.webbrowser, "open", lambda url: None)
    seen = {}

    def fake_tray(app_name, icon, items, on_ready=None):
        seen["title"] = app_name
        seen["first"] = items[0].text()

    def make(ctx):
        seen["helper_name"] = ctx.helper.app_name
        return Starlette(routes=[Route("/api/health", lambda r: JSONResponse({"app": "homepix"}))])

    monkeypatch.setattr(launch.tray, "run", fake_tray)
    launch.run_app("homepix", 0, make, Image.new("RGBA", (16, 16)), display_name="HomePix")
    assert seen == {"title": "HomePix", "first": "Open HomePix", "helper_name": "HomePix"}


def test_headless_is_linux_without_a_display(monkeypatch):
    from home_core import desktop

    monkeypatch.setattr(desktop.sys, "platform", "linux")
    assert not desktop.headless()
    monkeypatch.delenv("DISPLAY")
    assert desktop.headless()
    monkeypatch.setenv("WAYLAND_DISPLAY", "wayland-0")
    assert not desktop.headless()
    monkeypatch.delenv("WAYLAND_DISPLAY")
    monkeypatch.setattr(desktop.sys, "platform", "darwin")
    assert not desktop.headless()


def test_without_a_screen_it_runs_with_no_tray_or_browser_until_stopped(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("HOME_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("HOME_HELPER_COMMAND", json.dumps([sys.executable, FAKE, "wait"]))
    monkeypatch.setattr(launch, "headless", lambda: True)
    opened = []
    monkeypatch.setattr(launch.webbrowser, "open", opened.append)
    monkeypatch.setattr(launch.tray, "run", lambda *a, **k: pytest.fail("no tray without a screen"))
    seen = {}

    def make(ctx):
        seen["ctx"] = ctx
        # the update closing the app is how this run ends (a signal does the same)
        threading.Timer(0.3, lambda: ctx.updates.stop_app()).start()
        return Starlette(routes=[Route("/api/health", lambda r: JSONResponse({"app": "homepix"}))])

    launch.run_app("homepix", 0, make, Image.new("RGBA", (16, 16)), display_name="HomePix")
    port = seen["ctx"].port
    out = capsys.readouterr().out
    assert opened == []
    assert f"HomePix is running at http://localhost:{port}/" in out
    assert f"ssh -L {port}:localhost:{port}" in out
    assert not seen["ctx"].places.instance_file.exists()


def test_without_a_screen_a_second_start_says_where_the_first_is(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("HOME_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(launch, "headless", lambda: True)
    opened = []
    monkeypatch.setattr(launch.webbrowser, "open", opened.append)
    monkeypatch.setattr(launch, "claim", lambda places, app, port: launch.Running("http://localhost:47250/"))
    launch.run_app("homepix", 47250, lambda ctx: None, Image.new("RGBA", (16, 16)), display_name="HomePix")
    assert opened == []
    assert "HomePix is already running at http://localhost:47250/" in capsys.readouterr().out
