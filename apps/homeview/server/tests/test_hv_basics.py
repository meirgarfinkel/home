# SPDX-License-Identifier: AGPL-3.0-or-later
"""The settings file, go2rtc's config and sources, the Kasa cipher and password schemes, and the pan-and-tilt hold."""

import base64
import hashlib
import json
import stat
import sys
import threading
import time
from pathlib import Path

from homeview_server import go2rtc
from homeview_server.kasa import cipher, credentials
from homeview_server.kasa.setup import camera_time_zone, parse_ap_list
from homeview_server.ptz import Hold
from homeview_server.settings import Camera, Settings

FAKE = [sys.executable, str(Path(__file__).with_name("fake_go2rtc.py"))]


def kasa(**kw) -> Camera:
    return Camera(**{"id": "cam-1", "name": "Nursery", "kind": "kasa", "host": "192.168.1.20",
                     "username": "ann@example.com", "password": "s3cret/+=", "encoding": "base64", **kw})  # fmt: skip


def test_settings_keep_cameras_in_a_file_only_the_person_reads(tmp_path):
    s = Settings.load(tmp_path / "settings.json")
    s.add(kasa())
    assert stat.S_IMODE((tmp_path / "settings.json").stat().st_mode) == 0o600
    again = Settings.load(tmp_path / "settings.json")
    assert again.cameras[0].password == "s3cret/+="
    assert "password" not in again.cameras[0].public() and "username" not in again.cameras[0].public()


def test_a_new_camera_goes_first(tmp_path):
    s = Settings(tmp_path / "s.json")
    s.add(kasa(id="a"))
    s.add(kasa(id="b"))
    assert [c.id for c in s.cameras] == ["b", "a"]
    assert s.remove("b") and [c.id for c in s.cameras] == ["a"]


def test_kasa_source_escapes_the_encoded_password():
    src = go2rtc.source_for(kasa())
    b64 = base64.b64encode(b"s3cret/+=").decode()
    assert src.startswith("kasa://ann%40example.com:") and src.endswith("@192.168.1.20:19443/https/stream/mixed")
    assert "/" not in src.split("@")[0].removeprefix("kasa://") and b64 != src  # (the slash is escaped)
    md5 = go2rtc.source_for(kasa(encoding="md5"))
    assert hashlib.md5(b"s3cret/+=").hexdigest() in md5  # noqa: S324


def test_rtsp_source_puts_the_escaped_login_in():
    cam = Camera(id="c", name="x", kind="rtsp", host="10.0.0.5", username="ad min", password="p@ss/${HOME}",
                 rtsp_url="rtsp://10.0.0.5:554/live?ch=1")  # fmt: skip
    assert go2rtc.source_for(cam) == "rtsp://ad%20min:p%40ss%2F%24%7BHOME%7D@10.0.0.5:554/live?ch=1"


def test_config_listens_on_this_computer_only():
    text = go2rtc.config_text(41000, [kasa()])
    assert 'listen: "127.0.0.1:41000"' in text
    assert text.count('listen: ""') == 3  # rtsp, webrtc, srtp off
    assert '"cam-1": "kasa://' in text
    assert "streams: {}" in go2rtc.config_text(41000, [])


def test_go2rtc_runs_as_a_child_and_its_config_is_private(tmp_path):
    g = go2rtc.Go2rtc(tmp_path, command=FAKE)
    try:
        g.apply([kasa()])
        assert g.running and g.problem is None
        assert stat.S_IMODE((tmp_path / "go2rtc.yaml").stat().st_mode) == 0o600
        g.apply([])
        assert not g.running
    finally:
        g.close()


def test_go2rtc_missing_is_said_in_words(tmp_path, monkeypatch):
    monkeypatch.setattr(go2rtc, "find_go2rtc", lambda: None)
    g = go2rtc.Go2rtc(tmp_path)
    g.apply([kasa()])
    assert not g.running and "isn't part of this copy" in g.problem


def test_go2rtc_is_started_again_when_it_stops(tmp_path):
    g = go2rtc.Go2rtc(tmp_path, command=FAKE)
    try:
        g.apply([kasa()])
        first = g._proc.pid
        time.sleep(2.5)  # (started on its own thread: it outlives the thread that asked)
        assert g.running and g._proc.pid == first
        g._proc.kill()
        end = time.monotonic() + 15
        while time.monotonic() < end and not (g.running and g._proc.pid != first):
            threading.Event().wait(0.1)
        assert g.running and g._proc.pid != first
    finally:
        g.close()


def test_cipher_round_trips():
    data = {"system": {"get_sysinfo": {}}}
    assert cipher.decrypt_json(cipher.encrypt_json(data)) == data
    assert cipher.encrypt(b"{")[0] == 0xAB ^ ord("{")


def test_password_schemes_follow_the_camera():
    assert credentials.encodings_for([0, 1]) == ["md5", "base64"]
    assert credentials.encodings_for([0]) == ["base64", "md5"]
    assert credentials.encodings_for(None) == ["md5", "base64"]
    header = credentials.basic_auth("a@b.c", "pw", "base64")
    assert base64.b64decode(header[6:]).decode() == "a@b.c:" + base64.b64encode(b"pw").decode()


def test_camera_clock_is_a_fixed_offset():
    from datetime import UTC, datetime

    summer = datetime(2026, 7, 1, tzinfo=UTC)
    assert camera_time_zone("Asia/Kolkata", summer) == {"timezone": "UTC+5:30", "area": "Asia/Kolkata"}
    assert camera_time_zone("America/New_York", summer)["timezone"] == "UTC-4:00"
    assert camera_time_zone("Not/AZone", summer)["area"] == "Not/AZone"


def test_wifi_list_keeps_the_strongest_of_each_name():
    nets = parse_ap_list({"ap_info": [{"ssid": "A", "rssi": -80, "wpa_mode": "WPA2_PSK"},
                                      {"ssid": "A", "rssi": -50, "wpa_mode": "WPA2_PSK"},
                                      {"ssid": "B", "rssi": -60, "wpa_mode": "NONE"}, {"ssid": ""}]})  # fmt: skip
    assert [(n.ssid, n.rssi, n.open) for n in nets] == [("A", -50, False), ("B", -60, True)]


class Recorder:
    def __init__(self, slow_start=0.0):
        self.calls: list[str] = []
        self.slow_start = slow_start

    def start(self, d):
        time.sleep(self.slow_start)
        self.calls.append(f"start {d}")

    def renew(self, d):
        self.calls.append(f"renew {d}")

    def stop(self):
        self.calls.append("stop")


def test_hold_starts_once_renews_and_stops():
    r = Recorder()
    h = Hold(r, timeout=5)
    h.move("left")
    h.move("left")
    h.move("up")
    h.stop()
    assert r.calls == ["start left", "renew left", "start up", "stop"]


def test_hold_stops_the_camera_when_moves_stop_coming():
    r = Recorder()
    Hold(r, timeout=0.3).move("right")
    time.sleep(0.8)
    assert r.calls == ["start right", "stop"]


def test_a_stop_during_a_slow_start_is_sent_again_after_it():
    r = Recorder(slow_start=0.3)
    h = Hold(r, timeout=5)
    t = threading.Thread(target=h.move, args=("down",))
    t.start()
    time.sleep(0.1)
    h.stop()  # (doesn't wait for the start)
    assert r.calls == ["stop"]
    t.join()
    assert r.calls == ["stop", "start down", "stop"]


def test_the_page_never_sees_a_login():
    cam = kasa()
    assert set(json.dumps(cam.public())).isdisjoint({"s3cret"}) and "s3cret" not in json.dumps(cam.public())
