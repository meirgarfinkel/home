# SPDX-License-Identifier: Apache-2.0
import plistlib
import sys

import pytest

from home_core import autostart

linux_only = pytest.mark.skipif(sys.platform != "linux", reason="Linux autostart")
windows_only = pytest.mark.skipif(sys.platform != "win32", reason="Windows autostart")


@linux_only
def test_linux_writes_and_removes_an_autostart_entry(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    assert not autostart.enabled("homepix")
    autostart.set("homepix", ["/opt/homepix/homepix"], True)
    entry = tmp_path / "autostart" / "homepix.desktop"
    assert "Exec=/opt/homepix/homepix" in entry.read_text()
    assert autostart.enabled("homepix")
    autostart.set("homepix", ["/opt/homepix/homepix"], False)
    assert not entry.exists()
    assert not autostart.enabled("homepix")


@linux_only
def test_linux_quotes_a_command_with_spaces(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    autostart.set("homepix", ["/home/zoë/my apps/python", "-m", "homepix_server"], True)
    text = (tmp_path / "autostart" / "homepix.desktop").read_text()
    assert 'Exec="/home/zoë/my apps/python" -m homepix_server' in text


@windows_only
def test_windows_adds_and_removes_a_run_entry():
    autostart.set("homepix-test", ["C:\\Program Files\\homepix\\homepix.exe"], True)
    try:
        assert autostart.enabled("homepix-test")
    finally:
        autostart.set("homepix-test", ["x"], False)
    assert not autostart.enabled("homepix-test")


def test_a_mac_writes_and_removes_a_launch_agent(tmp_path, monkeypatch):
    monkeypatch.setattr(autostart.sys, "platform", "darwin")
    monkeypatch.setattr(autostart.Path, "home", lambda: tmp_path)
    exe = "/Applications/HomePix.app/Contents/MacOS/homepix"
    assert not autostart.enabled("homepix")
    autostart.set("homepix", [exe, "--at-login"], True)
    entry = tmp_path / "Library" / "LaunchAgents" / "home.homepix.plist"
    plist = plistlib.loads(entry.read_bytes())
    assert plist["Label"] == "home.homepix" and plist["RunAtLoad"] is True
    assert plist["ProgramArguments"] == [
        "/usr/bin/open", "-g", "-a", "/Applications/HomePix.app", "--args", "--at-login",
    ]  # fmt: skip
    assert autostart.enabled("homepix")
    autostart.set("homepix", [exe, "--at-login"], False)
    assert not entry.exists() and not autostart.enabled("homepix")


def test_a_mac_runs_python_itself_when_run_from_source(tmp_path, monkeypatch):
    monkeypatch.setattr(autostart.sys, "platform", "darwin")
    monkeypatch.setattr(autostart.Path, "home", lambda: tmp_path)
    autostart.set("homepix", ["/usr/local/bin/python3", "-m", "homepix_server", "--at-login"], True)
    plist = plistlib.loads((tmp_path / "Library" / "LaunchAgents" / "home.homepix.plist").read_bytes())
    assert plist["ProgramArguments"] == ["/usr/local/bin/python3", "-m", "homepix_server", "--at-login"]
