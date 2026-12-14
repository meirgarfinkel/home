# SPDX-License-Identifier: AGPL-3.0-or-later
"""Kasa cameras against a fake one: the API's login and certificate pin, discovery, pan and tilt, and setup of a
new or reset camera (the onboarding job)."""

import time

import pytest
from hv_fakes import FakeKasa

from homeview_server.kasa import discovery
from homeview_server.kasa.linkie import CameraAuthError, CameraUnreachable, Linkie
from homeview_server.kasa.onboarding import Onboarding, Timing
from homeview_server.kasa.ptz import KasaMover, has_ptz
from homeview_server.kasa.wifi import Manual, looks_like_camera, parse_wifi_list, split_terse


@pytest.fixture
def cam(tmp_path_factory):
    c = FakeKasa(tmp_path_factory.mktemp("cert"))
    yield c
    c.close()


def client(cam, **kw) -> Linkie:
    args = {"username": "ann@example.com", "password": "secret", "port": cam.api_port} | kw
    return Linkie("127.0.0.1", **args)


def test_the_login_finds_the_cameras_password_scheme(cam):
    c = client(cam)
    assert c.sysinfo()["model"] == "KC410S"
    assert c.encoding == "md5"


def test_a_wrong_login_is_refused(cam):
    with pytest.raises(CameraAuthError):
        client(cam, password="nope").sysinfo()


def test_another_device_at_the_cameras_address_never_gets_the_login(cam):
    c = client(cam, cert_sha256="00" * 32)
    with pytest.raises(CameraUnreachable):
        c.sysinfo()
    assert cam.calls == []
    assert client(cam, cert_sha256=cam.fingerprint).sysinfo()["alias"] == "Nursery"


def test_discovery_finds_the_camera_and_its_mac(cam):
    found = discovery.cameras(1.0, ["127.0.0.1"], cam.discovery_port)
    assert [(f.host, f.mac, f.alias) for f in found] == [("127.0.0.1", "aa:bb:cc:dd:ee:01", "Nursery")]


def test_only_home_network_addresses_count():
    assert discovery.is_home_address("192.168.1.4") and discovery.is_home_address("10.0.0.2")
    assert not discovery.is_home_address("8.8.8.8") and not discovery.is_home_address("example.com")


def test_held_joystick_glides_to_the_edge_and_stops(cam):
    m = KasaMover(client(cam))
    m.start("right")
    assert cam.position["x"] == 1934
    m.stop()
    assert [c[1] for c in cam.calls if c[0] == "ptz"] == ["get_position", "set_target", "set_stop"]


def test_a_camera_without_set_target_steps(cam):
    cam.set_target_supported = False
    m = KasaMover(client(cam))
    m.start("up")
    m.renew("up")  # (too soon: no second step)
    time.sleep(0.65)
    m.renew("up")
    moves = [c for c in cam.calls if c[1] == "set_move"]
    assert [c[2]["direction"] for c in moves] == ["top", "top"]


def test_a_camera_that_doesnt_move_says_so(tmp_path):
    c = FakeKasa(tmp_path, ptz=False)
    try:
        assert not has_ptz(client(c))
    finally:
        c.close()


def test_nmcli_lines_and_camera_networks():
    assert split_terse(r"Ann\:s Wi-Fi:80:WPA2") == ["Ann:s Wi-Fi", "80", "WPA2"]
    nets = parse_wifi_list("Kasa_Camera_1:40:\nHome:90:WPA2\nHome:50:WPA2\n")
    assert [(n.ssid, n.signal) for n in nets] == [("Home", 90), ("Kasa_Camera_1", 40)]
    assert looks_like_camera("Kasa_Camera_1A2B") and not looks_like_camera("Lee Home")


def wait_for(job, phase, seconds=10):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        s = job.status()
        if s["phase"] in (phase, "failed"):
            return s
        time.sleep(0.02)
    return job.status()


def onboarding(cam, mode="local", account=None, saved=None):
    return Onboarding(
        mode,
        account,
        Manual(),
        (saved if saved is not None else []).append,
        "Europe/London",
        api_port=cam.api_port,
        discovery_port=cam.discovery_port,
        discovery_targets=["127.0.0.1"],
        timing=Timing(camera_wifi=3, home=3, poll=0.1, scan_settle=0, discover=0.3),
    )


def test_a_reset_camera_joins_the_home_wifi_without_an_account(tmp_path):
    cam = FakeKasa(tmp_path, logins=[("admin", "admin")], linked=False)
    saved = []
    try:
        job = onboarding(cam, saved=saved)
        assert job.status()["phase"] == "reset-camera"
        job.answer({"type": "camera-reset"})
        s = wait_for(job, "choose-wifi")
        assert s["phase"] == "choose-wifi" and s["networks"][0]["ssid"] == "Lee Home"
        job.answer({"type": "wifi", "ssid": "Lee Home", "passphrase": "pw123456", "name": "Nursery"})
        s = wait_for(job, "done")
        assert s["phase"] == "done", s
        assert s["result"]["linked"] is False
        assert cam.uplink["ssid"] == "Lee Home" and "key_index" not in cam.uplink
        assert not any(c[1] == "set_bind" for c in cam.calls)
        assert saved[0].username == "admin" and saved[0].cert_sha256 == cam.fingerprint and not saved[0].linked
        assert ("system", "set_onboarding_status", {"value": "done"}) in cam.calls
    finally:
        cam.close()


def test_a_reset_camera_is_linked_with_an_account(tmp_path):
    cam = FakeKasa(tmp_path, logins=[("admin", "admin")], linked=False)
    saved = []
    try:
        job = onboarding(cam, mode="account", account=("ann@example.com", "secret"), saved=saved)
        job.answer({"type": "camera-reset"})
        wait_for(job, "choose-wifi")
        job.answer({"type": "wifi", "ssid": "Lee Home", "passphrase": "pw123456", "name": ""})
        s = wait_for(job, "done")
        assert s["phase"] == "done" and s["result"]["linked"] is True
        assert saved[0].username == "ann@example.com"
        # (the account's login is never tried on the camera's setup network)
        first_bind = next(i for i, c in enumerate(cam.calls) if c[1] == "set_bind")
        assert cam.calls[first_bind][2]["username"] == "ann@example.com"
    finally:
        cam.close()


def test_a_camera_that_never_answers_fails_in_words(tmp_path):
    cam = FakeKasa(tmp_path)
    cam.answering = False
    try:
        job = onboarding(cam)
        job.answer({"type": "camera-reset"})
        s = wait_for(job, "failed")
        assert s["phase"] == "failed" and "No camera answered" in s["error"]["message"]
        job.answer({"type": "retry"})
        assert wait_for(job, "failed")["phase"] in ("join-camera-wifi", "failed")
        job.cancel()
    finally:
        cam.close()


def test_answers_out_of_turn_are_refused(tmp_path):
    from homeview_server.kasa.onboarding import WrongStep

    cam = FakeKasa(tmp_path)
    try:
        with pytest.raises(WrongStep):
            onboarding(cam).answer({"type": "wifi", "ssid": "x"})
    finally:
        cam.close()


def test_a_camera_with_a_new_address_is_followed_only_with_its_certificate(cam, tmp_path):
    from homeview_server.follow import follow_once
    from homeview_server.settings import Camera, Settings

    s = Settings(tmp_path / "s.json")
    s.add(Camera(id="c", name="n", kind="kasa", host="127.0.0.2", mac=cam.mac, cert_sha256="00" * 32))
    changed = []
    args = {"port": cam.discovery_port, "api_port": cam.api_port, "targets": ["127.0.0.1"]}
    assert not follow_once(s, lambda: changed.append(1), **args)
    assert s.cameras[0].host == "127.0.0.2"
    s.cameras[0].cert_sha256 = cam.fingerprint
    assert follow_once(s, lambda: changed.append(1), **args)
    assert s.cameras[0].host == "127.0.0.1" and changed == [1]
