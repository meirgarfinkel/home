# SPDX-License-Identifier: AGPL-3.0-or-later
"""Other brands against fakes: ONVIF's login, profiles, stream address (always at the address HomeView used) and
pan and tilt; discovery's answers; an RTSP address checked with its Digest login."""

import pytest
from hv_fakes import FakeOnvif, FakeRtsp

from homeview_server.onvif.device import Device, OnvifMover, Profile, pick_profile
from homeview_server.onvif.discovery import parse_matches
from homeview_server.onvif.rtsp import RtspError, clean_url, describe
from homeview_server.onvif.soap import OnvifAuthError, OnvifUnreachable, digest_authorization, parse_challenge


@pytest.fixture
def onvif():
    f = FakeOnvif()
    yield f
    f.close()


def test_onvif_login_profiles_and_stream_at_the_known_address(onvif):
    d = Device.connect("127.0.0.1", onvif.port, "admin", "pw")
    assert d.info()["Model"] == "Cam 2"
    profiles = d.profiles()
    assert [(p.token, p.codec, p.height) for p in profiles] == [("main", "h264", 1080)]
    assert d.stream_uri("main") == "rtsp://127.0.0.1:8554/stream1"
    assert d.ptz_url == f"http://127.0.0.1:{onvif.port}/onvif/ptz"


def test_onvif_wrong_login(onvif):
    with pytest.raises(OnvifAuthError):
        Device.connect("127.0.0.1", onvif.port, "admin", "wrong")


def test_onvif_refuses_an_address_off_the_home_network():
    with pytest.raises(OnvifUnreachable):
        Device.connect("8.8.8.8", 80, "a", "b")


def test_onvif_pan_and_tilt(onvif):
    d = Device.connect("127.0.0.1", onvif.port, "admin", "pw")
    m = OnvifMover(lambda: d, "main")
    m.start("left")
    m.stop()
    assert onvif.moves == ["ContinuousMove", "Stop"]


def test_profile_choice_prefers_1080p_and_h264():
    big = Profile("a", "4K", "h265", 3840, 2160)
    hd264, hd265 = Profile("b", "HD", "h264", 1920, 1080), Profile("c", "HD", "h265", 1920, 1080)
    assert pick_profile([big, hd265, hd264]).token == "b"
    assert pick_profile([Profile("x", "", "other", 1, 1)]) is None


def test_discovery_keeps_home_cameras_only():
    xml = """<e:Envelope xmlns:e="http://www.w3.org/2003/05/soap-envelope"
      xmlns:d="http://schemas.xmlsoap.org/ws/2005/04/discovery" xmlns:a="http://schemas.xmlsoap.org/ws/2004/08/addressing">
      <e:Body><d:ProbeMatches>
        <d:ProbeMatch><a:EndpointReference><a:Address>urn:uuid:1</a:Address></a:EndpointReference>
          <d:Scopes>onvif://www.onvif.org/name/Porch%20Cam onvif://www.onvif.org/hardware/Acme</d:Scopes>
          <d:XAddrs>http://192.168.1.30:8080/onvif/device_service</d:XAddrs></d:ProbeMatch>
        <d:ProbeMatch><a:EndpointReference><a:Address>urn:uuid:2</a:Address></a:EndpointReference>
          <d:XAddrs>http://8.8.8.8/onvif/device_service</d:XAddrs></d:ProbeMatch>
      </d:ProbeMatches></e:Body></e:Envelope>"""
    found = parse_matches(xml)
    assert [(f.host, f.port, f.name) for f in found] == [("192.168.1.30", 8080, "Acme Porch Cam")]


def test_xml_with_entities_is_not_read():
    with pytest.raises(ValueError):
        parse_matches('<!DOCTYPE x [<!ENTITY a "b">]><x/>')


def test_rtsp_address_checked_with_its_login():
    f = FakeRtsp()
    try:
        url = f"rtsp://127.0.0.1:{f.port}/live"
        assert describe(url, "admin", "pw") == "h264"
        with pytest.raises(RtspError) as e:
            describe(url, "admin", "nope")
        assert e.value.code == "camera-login"
    finally:
        f.close()


def test_rtsp_addresses_with_a_login_or_off_the_home_network_are_refused():
    for bad in ("rtsp://a:b@192.168.1.2/x", "rtsp://8.8.8.8/x", "http://192.168.1.2/x", "nonsense"):
        with pytest.raises(RtspError):
            clean_url(bad)
    assert clean_url("rtsp://192.168.1.2/live") == "rtsp://192.168.1.2:554/live"


def test_digest_answer_has_the_parts_a_camera_checks():
    ch = parse_challenge('Digest realm="r", nonce="n", qop="auth", opaque="o"')
    auth = digest_authorization(ch, "POST", "/onvif", "ann", "pw")
    assert 'username="ann"' in auth and "qop=auth" in auth and 'opaque="o"' in auth
