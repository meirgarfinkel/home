# SPDX-License-Identifier: Apache-2.0
from fastapi import FastAPI
from starlette.testclient import TestClient

from home_core import setup
from home_core.gatekeeper import Gatekeeper
from home_core.setup import SetupFlag

PORT = 47250


def client(flag, owner=True):
    api = FastAPI()
    setup.register(api, flag)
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


def test_fresh_install_not_finished(tmp_path):
    assert SetupFlag(tmp_path, lambda: False).finished is False


def test_already_set_up_counts_as_finished(tmp_path):
    assert SetupFlag(tmp_path, lambda: True).finished is True


def test_decided_once(tmp_path):
    """A folder added mid-setup (and the page reloaded) doesn't skip the rest of it."""
    state = {"set_up": False}
    flag = SetupFlag(tmp_path, lambda: state["set_up"])
    assert flag.finished is False
    state["set_up"] = True
    assert flag.finished is False
    assert SetupFlag(tmp_path, lambda: state["set_up"]).finished is False


def test_finish_persists(tmp_path):
    SetupFlag(tmp_path, lambda: False).finish()
    assert SetupFlag(tmp_path, lambda: False).finished is True


def test_a_damaged_file_starts_over(tmp_path):
    (tmp_path / "setup.json").write_text("{not json")
    assert SetupFlag(tmp_path, lambda: False).finished is False


def test_routes(tmp_path):
    c = client(SetupFlag(tmp_path, lambda: False))
    assert c.get("/api/setup").json() == {"finished": False}
    assert c.post("/api/setup/finish").json() == {"finished": True}
    assert c.get("/api/setup").json() == {"finished": True}


def test_finish_owner_only(tmp_path):
    flag = SetupFlag(tmp_path, lambda: False)
    r = client(flag, owner=False).post("/api/setup/finish")
    assert r.status_code == 403
    assert flag.finished is False
