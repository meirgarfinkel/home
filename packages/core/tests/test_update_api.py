# SPDX-License-Identifier: Apache-2.0
from pathlib import Path

from fastapi import FastAPI
from starlette.testclient import TestClient

from home_core import update_api
from home_core.gatekeeper import Gatekeeper
from home_core.update import Offer

PORT = 47250


class FakeUpdater:
    def __init__(self, kind="appimage", found=None, fails=False):
        self.kind, self.found, self.fails = kind, found, fails
        self.offer = None
        self.applied = 0

    @property
    def quits(self):
        return self.kind != "deb"

    def check(self):
        if self.fails:
            raise OSError("offline")
        if self.found:
            self.offer = Offer(self.found, Path("/nowhere"))
        return self.offer

    def apply(self):
        self.applied += 1


def client(updates, owner=True):
    api = FastAPI()
    update_api.register(api, updates, "HomePix")
    app = Gatekeeper(api, secret="s", port=lambda: PORT, tailnet_host=lambda: "homepix.t.ts.net")
    if owner:
        return TestClient(
            app,
            base_url=f"http://localhost:{PORT}",
            client=("127.0.0.1", 50000),
            headers={"Origin": f"http://localhost:{PORT}"},
        )
    visitor = {"Home-User-Login": "ann%40example.com", "Home-User-Name": "Ann", "Home-Helper-Secret": "s"}
    visitor["Origin"] = "https://homepix.t.ts.net"
    return TestClient(app, base_url="http://homepix.t.ts.net", headers=visitor, client=("127.0.0.1", 50000))


def test_a_copy_run_from_source_has_no_version_and_no_updates():
    body = client(None).get("/api/update").json()
    assert body == {
        "version": None,
        "can_update": False,
        "offer": None,
        "restarts": False,
        "latest": None,
        "by_hand": None,
    }


def test_check_now_from_source_says_the_newest_release():
    updates = update_api.Updates(None, "", latest_release=lambda: "0.2.0")
    c = client(updates)
    assert c.post("/api/update/check").json()["latest"] == "0.2.0"
    assert c.get("/api/update").json()["latest"] == "0.2.0"


def test_an_installed_copy_shows_its_version_and_the_offer_once_one_is_ready():
    updater = FakeUpdater(found="1.2.0")
    updates = update_api.Updates(updater, "1.1.0")
    c = client(updates)
    assert c.get("/api/update").json() == {
        "version": "1.1.0",
        "can_update": True,
        "offer": None,
        "restarts": True,
        "latest": None,
        "by_hand": None,
    }
    assert c.post("/api/update/check").json()["offer"] == "1.2.0"
    assert c.get("/api/update").json()["offer"] == "1.2.0"


def test_check_now_says_so_when_github_cant_be_reached():
    updates = update_api.Updates(FakeUpdater(fails=True), "1.1.0")
    r = client(updates).post("/api/update/check")
    assert r.status_code == 502
    assert "couldn't reach" in r.json()["detail"]


def test_updating_applies_the_offer_and_then_closes_the_app():
    updater = FakeUpdater(found="1.2.0")
    updater.check()
    updates = update_api.Updates(updater, "1.1.0", delay=0)
    closed = []
    updates.stop_app = lambda: closed.append(True)
    r = client(updates).post("/api/update")
    assert r.status_code == 200
    assert r.json()["restarts"] is True
    updates.closing.join(timeout=5)
    assert updater.applied == 1
    assert closed == [True]


def test_a_deb_update_opens_the_installer_and_the_app_stays_open():
    updater = FakeUpdater(kind="deb", found="1.2.0")
    updater.check()
    updates = update_api.Updates(updater, "1.1.0", delay=0)
    closed = []
    updates.stop_app = lambda: closed.append(True)
    assert client(updates).post("/api/update").json()["restarts"] is False
    assert updater.applied == 1
    assert updates.closing is None
    assert closed == []


def test_without_an_offer_there_is_nothing_to_update():
    updates = update_api.Updates(FakeUpdater(), "1.1.0")
    r = client(updates).post("/api/update")
    assert r.status_code == 409


def test_only_the_computer_itself_can_check_or_update():
    updater = FakeUpdater(found="1.2.0")
    updater.check()
    updates = update_api.Updates(updater, "1.1.0", delay=0)
    phone = client(updates, owner=False)
    assert phone.get("/api/update").status_code == 200
    assert phone.post("/api/update/check").status_code == 403
    assert phone.post("/api/update").status_code == 403
    assert updater.applied == 0


def test_a_deb_without_a_screen_shows_the_command_to_update_it(tmp_path, monkeypatch):
    from home_core import update

    monkeypatch.setattr(update, "headless", lambda: True)
    u = update.Updater("homepix", "HomePix", "0.1.0", "deb", tmp_path)
    u.offer = update.Offer("0.2.0", tmp_path / "homepix_0.2.0_arm64.deb")
    status = update_api.Updates(u, "0.1.0").status()
    assert status["by_hand"] == f"sudo apt install {tmp_path / 'homepix_0.2.0_arm64.deb'}"
    assert status["restarts"] is False
