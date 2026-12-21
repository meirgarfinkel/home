# SPDX-License-Identifier: AGPL-3.0-or-later
"""homeview's routes: the owner sets up and changes cameras, a phone watches and moves them; the live stream goes
through homeview only, one camera at a time; setup checks each kind of camera before saving it."""

import json
import sys
import time
from pathlib import Path

import pytest
from hv_fakes import FakeKasa, FakeOnvif, FakeRtsp
from starlette.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from home_core.launch import LaunchContext
from home_core.places import Places
from homeview_server.app import create_app
from homeview_server.go2rtc import Go2rtc
from homeview_server.kasa.onboarding import Timing
from homeview_server.kasa.wifi import Manual
from homeview_server.settings import Camera, Settings

PORT = 47270
SECRET = "s3cret"
TAILNET = "homeview.tail1.ts.net"
OWNER = {"Host": f"localhost:{PORT}", "Origin": f"http://localhost:{PORT}"}
AWAY = {"Host": TAILNET, "Home-Helper-Secret": SECRET, "Origin": f"https://{TAILNET}"}
FAKE = [sys.executable, str(Path(__file__).with_name("fake_go2rtc.py"))]


class Recorder:
    def __init__(self):
        self.calls = []

    def start(self, d):
        self.calls.append(f"start {d}")

    def renew(self, d):
        self.calls.append(f"renew {d}")

    def stop(self):
        self.calls.append("stop")


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME_DATA_DIR", str(tmp_path / "data"))
    places = Places("homeview")
    ctx = LaunchContext(places=places, helper=None, secret=SECRET, port=PORT, tailnet_host=lambda: TAILNET)
    settings = Settings.load(places.data_dir / "settings.json")
    go2rtc = Go2rtc(places.data_dir, command=FAKE)
    mover = Recorder()
    from homeview_server.cameras import Holds

    wiring = []
    asgi = create_app(ctx, None, settings=settings, go2rtc=go2rtc, holds=Holds(lambda cam: mover), wiring=wiring)
    w = wiring[0]
    w.search_seconds = 0.5
    w.switch = Manual
    with TestClient(asgi, client=("127.0.0.1", 50000)) as c:
        c.settings, c.go2rtc, c.mover, c.wiring = settings, go2rtc, mover, w
        yield c
    go2rtc.close()


def add(c, **kw):
    cam = Camera(**{"id": "cam-1", "name": "Nursery", "kind": "rtsp", "host": "192.168.1.9", "username": "admin",
                    "password": "pw", "rtsp_url": "rtsp://192.168.1.9:554/live", "ptz": True, **kw})  # fmt: skip
    c.settings.add(cam)
    c.go2rtc.apply(c.settings.cameras)
    return cam


def test_status_and_settings_never_show_a_login(app):
    assert app.get("/api/status", headers=AWAY).json() == {
        "first_run_done": False,
        "tailnet_url": f"https://{TAILNET}/",
    }
    add(app)
    body = app.get("/api/settings", headers=AWAY).text
    assert "Nursery" in body and "pw" not in json.loads(body)["cameras"][0].values() and "rtsp://" not in body
    assert app.get("/api/status", headers=OWNER).json()["first_run_done"] is True


def test_only_the_owner_removes_or_sets_up_a_camera(app):
    add(app)
    assert app.delete("/api/cameras/cam-1", headers=AWAY).status_code == 403
    assert app.post("/api/setup/kasa/scan", headers=AWAY).status_code == 403
    assert app.post("/api/setup/other/add", json={"rtsp_url": "rtsp://192.168.1.2/x"}, headers=AWAY).status_code == 403
    r = app.delete("/api/cameras/cam-1", headers=OWNER)
    assert r.status_code == 200 and r.json()["cameras"] == []


def test_a_phone_moves_and_stops_the_camera(app):
    add(app)
    assert app.post("/api/cameras/cam-1/move", json={"direction": "left"}, headers=AWAY).status_code == 200
    assert app.post("/api/cameras/cam-1/move", json={"direction": "left"}, headers=AWAY).status_code == 200
    assert app.post("/api/cameras/cam-1/stop", headers=AWAY).status_code == 200
    assert app.mover.calls == ["start left", "renew left", "stop"]
    assert app.post("/api/cameras/cam-1/move", json={"direction": "sideways"}, headers=AWAY).status_code == 422
    assert app.post("/api/cameras/nope/move", json={"direction": "up"}, headers=AWAY).status_code == 404


def test_a_camera_that_doesnt_move(app):
    add(app, ptz=False)
    assert app.post("/api/cameras/cam-1/move", json={"direction": "up"}, headers=OWNER).status_code == 409


def test_another_site_cant_move_the_camera(app):
    add(app)
    r = app.post("/api/cameras/cam-1/move", json={"direction": "up"}, headers={**OWNER, "Origin": "https://evil.test"})
    assert r.status_code == 403 and app.mover.calls == []


def wait_running(app):
    end = time.monotonic() + 10
    while not app.go2rtc.running and time.monotonic() < end:
        time.sleep(0.05)


def test_live_stream_passes_on_only_the_stream(app):
    add(app)
    wait_running(app)
    with app.websocket_connect("/api/cameras/cam-1/live", headers=AWAY) as ws:
        ws.send_text(json.dumps({"type": "mse", "value": "avc1.640029,flac"}))
        assert json.loads(ws.receive_text()) == {"type": "mse", "value": 'video/mp4; codecs="avc1.640029,flac"'}
        assert [ws.receive_bytes() for _ in range(3)] == [bytes([i]) * 16 for i in range(3)]
    asked = (app.go2rtc.config_file.with_suffix(".asked")).read_text().splitlines()
    assert json.loads(asked[0]) == {"src": "cam-1", "type": "mse", "value": "avc1.640029,flac"}


def test_go2rtcs_error_text_never_reaches_the_page(app):
    add(app, id="cam-broken")
    wait_running(app)
    with app.websocket_connect("/api/cameras/cam-broken/live", headers=OWNER) as ws:
        ws.send_text(json.dumps({"type": "mse", "value": "avc1.640029"}))
        assert json.loads(ws.receive_text()) == {"type": "error"}


def test_only_a_stream_request_goes_up(app):
    add(app)
    wait_running(app)
    with app.websocket_connect("/api/cameras/cam-1/live", headers=OWNER) as ws:
        ws.send_text(json.dumps({"type": "webrtc/offer", "value": "x"}))
        with pytest.raises(WebSocketDisconnect):
            ws.receive_text()


def test_live_stream_from_another_site_is_refused(app):
    add(app)
    with (
        pytest.raises(WebSocketDisconnect),
        app.websocket_connect("/api/cameras/cam-1/live", headers={**OWNER, "Origin": "https://evil.test"}) as ws,
    ):
        ws.receive_text()


def test_a_working_kasa_camera_is_found_and_saved(app, tmp_path):
    cam = FakeKasa(tmp_path)
    try:
        w = app.wiring
        w.kasa_port, w.kasa_discovery_port, w.kasa_targets = cam.api_port, cam.discovery_port, ["127.0.0.1"]
        r = app.post("/api/setup/kasa/add", json={"username": "ann@example.com", "password": "nope"}, headers=OWNER)
        assert r.status_code == 401 and "Kasa app" in r.json()["detail"]
        r = app.post("/api/setup/kasa/add", json={"username": "ann@example.com", "password": "secret"}, headers=OWNER)
        assert r.status_code == 200, r.text
        assert r.json()["camera"]["name"] == "Nursery" and r.json()["camera"]["ptz"] is True
        saved = app.settings.cameras[0]
        assert (saved.encoding, saved.mac, saved.cert_sha256) == ("md5", "aa:bb:cc:dd:ee:01", cam.fingerprint)
        assert "kasa://ann%40example.com:" in app.go2rtc.config_file.read_text()
    finally:
        cam.close()


def test_no_kasa_camera_on_the_network(app):
    app.wiring.kasa_targets, app.wiring.kasa_discovery_port = ["127.0.0.1"], 9
    r = app.post("/api/setup/kasa/add", json={"username": "a@b.c", "password": "x"}, headers=OWNER)
    assert r.status_code == 404


def test_a_new_kasa_camera_through_the_page(app, tmp_path):
    cam = FakeKasa(tmp_path, logins=[("admin", "admin")], linked=False)
    try:
        w = app.wiring
        w.kasa_port, w.kasa_discovery_port, w.kasa_targets = cam.api_port, cam.discovery_port, ["127.0.0.1"]
        w.onboarding_timing = Timing(camera_wifi=3, home=3, poll=0.1, scan_settle=0, discover=0.3)
        assert app.post("/api/setup/kasa/new", json={"mode": "account"}, headers=OWNER).status_code == 400
        assert app.post("/api/setup/kasa/new", json={"mode": "local"}, headers=OWNER).json()["phase"] == "reset-camera"
        app.post("/api/setup/kasa/new/answer", json={"type": "camera-reset"}, headers=OWNER)
        status = poll(app, "choose-wifi")
        assert status["networks"][0]["ssid"] == "Lee Home"
        app.post("/api/setup/kasa/new/answer", json={"type": "wifi", "ssid": "Lee Home", "passphrase": "pw123456",
                                                      "name": "Porch"}, headers=OWNER)  # fmt: skip
        assert poll(app, "done")["result"]["name"] == "Porch"
        assert app.settings.cameras[0].name == "Porch" and app.settings.cameras[0].local_only
    finally:
        cam.close()


def poll(app, phase):
    end = time.monotonic() + 15
    while time.monotonic() < end:
        s = app.get("/api/setup/kasa/new", headers=OWNER).json()
        if s["phase"] in (phase, "failed"):
            return s
        time.sleep(0.05)
    return s


def test_another_brand_by_onvif(app):
    f = FakeOnvif()
    try:
        r = app.post("/api/setup/other/add", json={"host": "127.0.0.1", "port": f.port, "username": "admin",
                                                    "password": "wrong"}, headers=OWNER)  # fmt: skip
        assert r.status_code == 401
        r = app.post("/api/setup/other/add", json={"host": "127.0.0.1", "port": f.port, "username": "admin",
                                                    "password": "pw"}, headers=OWNER)  # fmt: skip
        assert r.status_code == 200 and r.json()["camera"]["name"] == "Acme Cam 2" and r.json()["camera"]["ptz"]
        saved = app.settings.cameras[0]
        assert saved.rtsp_url == "rtsp://127.0.0.1:8554/stream1" and saved.profile_token == "main"
    finally:
        f.close()


def test_another_brand_by_stream_address(app):
    f = FakeRtsp()
    try:
        body = {"rtsp_url": f"rtsp://127.0.0.1:{f.port}/live", "username": "admin", "password": "pw", "name": "Yard"}
        r = app.post("/api/setup/other/add", json=body, headers=OWNER)
        assert r.status_code == 200 and r.json()["camera"]["name"] == "Yard"
        r = app.post("/api/setup/other/add", json={**body, "rtsp_url": "rtsp://8.8.8.8/x"}, headers=OWNER)
        assert r.status_code == 400
    finally:
        f.close()


def test_a_fresh_install_shows_the_setup(app):
    assert app.get("/api/setup", headers=OWNER).json() == {"finished": False}
    assert app.post("/api/setup/finish", headers=AWAY).status_code == 403
    assert app.post("/api/setup/finish", headers=OWNER).json() == {"finished": True}


def test_an_install_with_a_camera_is_already_set_up(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME_DATA_DIR", str(tmp_path / "data"))
    settings = Settings.load(Places("homeview").data_dir / "settings.json")
    settings.add(Camera(id="cam-1", name="Porch", kind="rtsp", host="192.168.1.9", username="admin", password="pw",
                        rtsp_url="rtsp://192.168.1.9:554/live", ptz=False))  # fmt: skip
    from home_core.setup import SetupFlag

    assert SetupFlag(Places("homeview").data_dir, lambda: bool(settings.cameras)).finished is True
