# SPDX-License-Identifier: Apache-2.0
import json
import sys
import time
from pathlib import Path

import pytest

from home_core import helper as helper_module
from home_core.helper import Helper, HelperStatus, find_helper

FAKE = str(Path(__file__).with_name("fake_helper.py"))


def fake(*steps: str) -> list[str]:
    return [sys.executable, FAKE, *steps]


def ev(**event) -> str:
    return "emit:" + json.dumps(event)


def wait_for(check, timeout=5.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if check():
            return
        time.sleep(0.02)
    raise AssertionError("timed out")


@pytest.fixture
def started():
    made = []

    def start(command, **kw):
        h = Helper(command, {}, app_name="homepix", restart_delay=0.05, **kw)
        h.start()
        made.append(h)
        return h

    yield start
    for h in made:
        h.stop()


def test_events_move_the_status_along(started):
    h = started(
        fake(
            ev(type="needs-login", url="https://login"),
            "sleep:0.3",
            ev(type="ready", url="https://homepix.t.ts.net"),
            "wait",
        )
    )
    wait_for(lambda: h.status.state == "needs-login")
    assert h.status == HelperStatus("needs-login", url="https://login")
    wait_for(lambda: h.status.state == "ready")
    assert h.status == HelperStatus("ready", url="https://homepix.t.ts.net")


def test_an_error_event_is_shown_with_its_message(started):
    h = started(fake(ev(type="error", message="The Tailscale connection stopped. Sign in again."), "wait"))
    wait_for(lambda: h.status.state == "error")
    assert h.status.message == "The Tailscale connection stopped. Sign in again."


def test_a_non_json_line_is_ignored(started):
    h = started(fake("say:hello there", ev(type="ready", url="https://x"), "wait"))
    wait_for(lambda: h.status.state == "ready")


def test_a_helper_that_stops_is_started_again(started, tmp_path, monkeypatch):
    log = tmp_path / "starts"
    monkeypatch.setenv("FAKE_HELPER_LOG", str(log))
    started(fake("sleep:0.1", "exit:1"), max_restarts=2)
    wait_for(lambda: log.exists() and log.read_text().count("start") >= 2)


def test_a_helper_that_keeps_stopping_gives_up_with_a_plain_message(started, tmp_path, monkeypatch):
    log = tmp_path / "starts"
    monkeypatch.setenv("FAKE_HELPER_LOG", str(log))
    h = started(fake("exit:1"), max_restarts=3)
    wait_for(lambda: h.status.state == "error")
    assert h.status.message == "The Tailscale part of homepix keeps stopping."
    time.sleep(0.3)
    assert log.read_text().count("start") == 4  # the first start and three more


def test_stop_closes_stdin_and_the_helper_exits(started):
    h = started(fake(ev(type="ready", url="https://x"), "wait"))
    wait_for(lambda: h.status.state == "ready")
    proc = h._proc
    t = time.monotonic()
    h.stop()
    assert proc.poll() is not None
    assert time.monotonic() - t < 5
    assert h.status.state == "off"


def test_the_helper_gets_the_normal_environment_plus_its_own(started, tmp_path, monkeypatch):
    log = tmp_path / "starts"
    monkeypatch.setenv("FAKE_HELPER_LOG", str(log))  # inherited from this process
    h = Helper(fake("wait"), {"HOME_HELPER_SECRET": "s"}, app_name="homepix")
    h.start()
    try:
        wait_for(lambda: log.exists())
    finally:
        h.stop()


def test_a_missing_helper_is_an_error_not_a_crash():
    h = Helper(None, {}, app_name="homepix")
    h.start()
    assert h.status == HelperStatus("error", message="The Tailscale part of homepix is missing.")
    h.stop()


def test_find_helper_looks_in_the_repo_while_running_from_source(tmp_path, monkeypatch):
    monkeypatch.setattr(helper_module, "REPO_ROOT", tmp_path)
    assert find_helper() is None
    name = "home-tailnet.exe" if sys.platform == "win32" else "home-tailnet"
    binary = tmp_path / "packages" / "tailnet" / "bin" / name
    binary.parent.mkdir(parents=True)
    binary.write_text("")
    assert find_helper() == binary


def test_an_error_stays_on_screen_while_the_helper_is_restarted(started):
    """The real helper exits right after an error; its message mustn't flicker back to 'starting'."""
    message = "Enable HTTPS for your tailnet in the Tailscale admin console."
    h = started(fake(ev(type="error", message=message), "exit:1"), max_restarts=100)
    wait_for(lambda: h.status.state == "error")
    seen = set()
    end = time.monotonic() + 0.5
    while time.monotonic() < end:
        seen.add(h.status)
        time.sleep(0.005)
    assert seen == {HelperStatus("error", message=message)}


def test_when_it_keeps_stopping_the_last_reason_is_kept(started):
    message = "Enable HTTPS for your tailnet in the Tailscale admin console."
    h = started(fake(ev(type="error", message=message), "exit:1"), max_restarts=2)
    wait_for(lambda: h.status.message and "keeps stopping" in h.status.message)
    assert h.status == HelperStatus("error", message=f"The Tailscale part of homepix keeps stopping. {message}")


def test_on_windows_the_helper_opens_no_console_window(monkeypatch):
    import subprocess

    from home_core import helper as helper_mod

    seen = {}

    class Proc:
        stdout = iter(())

        def poll(self):
            return 0

        def wait(self, timeout=None):
            return 0

    def fake_popen(cmd, **kw):
        seen.update(kw)
        return Proc()

    monkeypatch.setattr(helper_mod.sys, "platform", "win32")
    monkeypatch.setattr(subprocess, "CREATE_NO_WINDOW", 0x08000000, raising=False)
    monkeypatch.setattr(helper_mod.subprocess, "Popen", fake_popen)
    h = Helper(["home-tailnet"], {}, app_name="homepix", restart_delay=60)
    h._spawn()
    assert seen["creationflags"] == 0x08000000
