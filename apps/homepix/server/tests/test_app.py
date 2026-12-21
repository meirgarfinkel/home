# SPDX-License-Identifier: AGPL-3.0-or-later
from dataclasses import dataclass
from urllib.parse import quote

import pytest
from starlette.testclient import TestClient

from home_core.helper import HelperStatus
from home_core.launch import LaunchContext
from home_core.places import Places
from homepix_server.app import create_app
from homepix_server.db import Index
from homepix_server.indexer import Indexer

PORT = 47250
TAILNET = "homepix.tail1.ts.net"
SECRET = "s3cret"
OWNER = {"Host": f"localhost:{PORT}"}
STARTING = HelperStatus("starting")


@dataclass
class StubHelper:
    status: HelperStatus


def client(tmp_path, status=STARTING, web_dir=None):
    helper = StubHelper(status)

    def tailnet_host():
        return TAILNET if helper.status.state == "ready" else None

    ctx = LaunchContext(places=Places("homepix"), helper=helper, secret=SECRET, port=PORT, tailnet_host=tailnet_host)
    index = Index(tmp_path / "data" / "index.db")
    indexer = Indexer(index, tmp_path / "data" / "thumbs")
    app = create_app(ctx, web_dir, index=index, indexer=indexer, thumbs_dir=indexer.thumbs_dir)
    return TestClient(app, client=("127.0.0.1", 50000))


def tailnet(name="Zoë 李雷"):
    return {
        "Host": TAILNET,
        "Home-User-Login": quote("zoe@example.com", safe=""),
        "Home-User-Name": quote(name, safe=""),
        "Home-Device": quote("Zoë's Pixel", safe=""),
        "Home-Helper-Secret": SECRET,
    }


@pytest.fixture(autouse=True)
def data_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME_DATA_DIR", str(tmp_path))


def test_health_names_the_app(tmp_path):
    assert client(tmp_path).get("/api/health", headers=OWNER).json() == {"app": "homepix"}


def test_me_for_the_owner(tmp_path):
    assert client(tmp_path).get("/api/me", headers=OWNER).json() == {"kind": "owner"}


def test_me_for_a_tailnet_visitor_keeps_their_name(tmp_path):
    c = client(tmp_path, HelperStatus("ready", url=f"https://{TAILNET}"))
    assert c.get("/api/me", headers=tailnet()).json() == {
        "kind": "tailnet",
        "login": "zoe@example.com",
        "name": "Zoë 李雷",
        "device": "Zoë's Pixel",
    }


@pytest.mark.parametrize(
    ("status", "want"),
    [
        (HelperStatus("starting"), {"state": "starting", "signInUrl": None, "address": None, "message": None}),
        (
            HelperStatus("needs-login", url="https://login.tailscale.com/a/x"),
            {"state": "needs-login", "signInUrl": "https://login.tailscale.com/a/x", "address": None, "message": None},
        ),
        (
            HelperStatus("ready", url=f"https://{TAILNET}"),
            {"state": "ready", "signInUrl": None, "address": f"https://{TAILNET}", "message": None},
        ),
        (
            HelperStatus("error", message="The Tailscale part of homepix keeps stopping."),
            {
                "state": "error",
                "signInUrl": None,
                "address": None,
                "message": "The Tailscale part of homepix keeps stopping.",
            },
        ),
    ],
)
def test_phone_reports_the_helper(tmp_path, status, want):
    assert client(tmp_path, status).get("/api/phone", headers=OWNER).json() == want


def test_phone_is_only_for_the_owner(tmp_path):
    c = client(tmp_path, HelperStatus("ready", url=f"https://{TAILNET}"))
    assert c.get("/api/phone", headers=tailnet()).status_code == 403
    assert c.get("/api/qr?for=app", headers=tailnet()).status_code == 403


def test_auto_start_is_the_owners_switch(tmp_path, monkeypatch):
    from home_core import autostart

    written = {}
    monkeypatch.setattr(autostart, "set", lambda app, command, on: written.update(app=app, command=command, on=on))
    monkeypatch.setattr(autostart, "enabled", lambda app: written.get("on", False))
    c = client(tmp_path, HelperStatus("ready", url=f"https://{TAILNET}"))
    path = "/api/start-with-computer"
    assert c.get(path, headers=tailnet()).status_code == 403
    away = {**tailnet(), "Origin": f"https://{TAILNET}"}
    assert c.put(path, json={"on": True}, headers=away).status_code == 403
    assert not written
    assert c.get(path, headers=OWNER).json() == {"on": False}
    here = {**OWNER, "Origin": f"http://localhost:{PORT}"}
    assert c.put(path, json={"on": True}, headers=here).json() == {"on": True}
    assert written["app"] == "homepix" and written["command"][-2:] == ["homepix_server", "--at-login"]


def test_qr_codes_are_svg(tmp_path):
    c = client(tmp_path, HelperStatus("ready", url=f"https://{TAILNET}"))
    for which in ("app", "pair"):
        r = c.get(f"/api/qr?for={which}", headers=OWNER)
        assert r.status_code == 200
        assert r.headers["content-type"].startswith("image/svg+xml")
        assert "<svg" in r.text
        assert 'xmlns="http://www.w3.org/2000/svg"' in r.text  # an <img> won't show an SVG without it


def test_the_pairing_qr_waits_until_ready(tmp_path):
    assert client(tmp_path).get("/api/qr?for=pair", headers=OWNER).status_code == 409


def test_an_unknown_qr_is_refused(tmp_path):
    for which in ("elsewhere", "tailscale", "address"):  # (the phone app replaced the Tailscale app's way)
        assert client(tmp_path).get(f"/api/qr?for={which}", headers=OWNER).status_code == 422


def test_the_page_and_its_files_are_served(tmp_path):
    web = tmp_path / "web"
    (web / "assets").mkdir(parents=True)
    (web / "index.html").write_text("<p>homepix</p>")
    (web / "assets" / "app.js").write_text("ok()")
    c = client(tmp_path, web_dir=web)
    assert c.get("/", headers=OWNER).text == "<p>homepix</p>"
    assert c.get("/phone", headers=OWNER).text == "<p>homepix</p>"
    assert c.get("/assets/app.js", headers=OWNER).text == "ok()"


def test_files_outside_the_page_folder_are_not_served(tmp_path):
    web = tmp_path / "web"
    web.mkdir()
    (web / "index.html").write_text("<p>homepix</p>")
    (tmp_path / "secret.txt").write_text("no")
    r = client(tmp_path, web_dir=web).get("/..%2Fsecret.txt", headers=OWNER)
    assert "no" not in r.text


def test_an_unbuilt_page_says_so(tmp_path):
    r = client(tmp_path, web_dir=tmp_path / "missing").get("/", headers=OWNER)
    assert r.status_code == 503
    assert "HomePix's web page isn't built" in r.text


def test_the_tray_icon_is_the_homepix_logo():
    from PIL import Image

    from homepix_server.__main__ import ICON, make_icon

    icon = make_icon()
    assert ICON.name == "homepix-icon.png"
    assert icon.mode == "RGBA" and icon.size[0] == icon.size[1]
    assert icon.tobytes() == Image.open(ICON).convert("RGBA").tobytes()  # the old homepix's, as it is


def test_main_knows_a_start_at_login(monkeypatch):
    from homepix_server import __main__ as entry

    seen = {}
    monkeypatch.setattr(entry, "run_app", lambda *args, **kw: seen.update(kw))
    entry.main(["homepix"])
    assert seen["at_login"] is False
    entry.main(["homepix", "--at-login"])
    assert seen["at_login"] is True


def test_the_page_sees_the_version_and_an_update_is_chosen_only_here(tmp_path):
    c = client(tmp_path)
    body = c.get("/api/update", headers=OWNER).json()
    assert body == {
        "version": None,
        "can_update": False,
        "offer": None,
        "restarts": False,
        "latest": None,
        "by_hand": None,
    }
    here = {**OWNER, "Origin": f"http://localhost:{PORT}"}
    assert c.post("/api/update", headers=here).status_code == 409  # (run from source: nothing to update)


def test_a_fresh_install_shows_the_setup(tmp_path):
    assert client(tmp_path).get("/api/setup", headers=OWNER).json() == {"finished": False}


def test_an_install_with_a_folder_is_already_set_up(tmp_path):
    Index(tmp_path / "data" / "index.db").add_library("drive-1", "Pictures", "Pictures")
    assert client(tmp_path).get("/api/setup", headers=OWNER).json() == {"finished": True}
