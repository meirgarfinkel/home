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


class FakeAutostart:
    def __init__(self):
        self.on, self.sets = False, []

    def enabled(self):
        return self.on

    def set(self, on):
        self.sets.append(on)
        self.on = on


def client(tmp_path, status=STARTING, web_dir=None, quits=None, autostart=None):
    helper = StubHelper(status)

    def tailnet_host():
        return TAILNET if helper.status.state == "ready" else None

    extra = {}
    if quits is not None:
        extra["quit"] = lambda: quits.append(1)
    if autostart is not None:
        extra["autostart"] = autostart
    ctx = LaunchContext(
        places=Places("homepix"), helper=helper, secret=SECRET, port=PORT, tailnet_host=tailnet_host, **extra
    )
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


def test_app_info_for_the_owner(tmp_path):
    starts = FakeAutostart()
    starts.on = True
    got = client(tmp_path, autostart=starts).get("/api/app", headers=OWNER).json()
    assert got == {"version": "0.1.0", "startWithComputer": True}


WRITES = OWNER | {"Origin": f"http://localhost:{PORT}"}  # (a change must come from the page itself)


def test_start_with_computer_turns_on_and_off(tmp_path):
    starts = FakeAutostart()
    c = client(tmp_path, autostart=starts)
    put = lambda on: c.put("/api/app/start-with-computer", json={"on": on}, headers=WRITES).json()  # noqa: E731
    assert put(True)["startWithComputer"] is True
    assert put(False)["startWithComputer"] is False
    assert starts.sets == [True, False]


def test_quit_from_the_owner_quits(tmp_path):
    quits = []
    assert client(tmp_path, quits=quits).post("/api/app/quit", headers=WRITES).json() == {"ok": True}
    assert quits == [1]


def test_app_routes_refuse_a_phone(tmp_path):
    quits, starts = [], FakeAutostart()
    c = client(tmp_path, quits=quits, autostart=starts)
    assert c.get("/api/app", headers=tailnet()).status_code == 403
    away = tailnet() | {"Origin": f"https://{TAILNET}"}  # (from the phone's own page: past the gatekeeper)
    assert c.put("/api/app/start-with-computer", json={"on": True}, headers=away).status_code == 403
    assert c.post("/api/app/quit", headers=away).status_code == 403
    assert quits == [] and starts.sets == []
