# SPDX-License-Identifier: AGPL-3.0-or-later
"""The settings, status and library routes: the owner changes things; a phone sees and can't change them."""

import pytest
from starlette.testclient import TestClient

from home_core.launch import LaunchContext
from home_core.places import Places
from homedocs_server import routes
from homedocs_server.app import create_app
from homedocs_server.engine import ROLES, Engine
from homedocs_server.settings import Settings

PORT = 47260
SECRET = "s3cret"
TAILNET = "homedocs.tail1.ts.net"
OWNER = {"Host": f"localhost:{PORT}", "Origin": f"http://localhost:{PORT}"}
AWAY = {"Host": TAILNET, "Home-Helper-Secret": SECRET, "Origin": f"https://{TAILNET}"}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setattr(routes, "start_index", lambda engine: None)  # no background indexing in these tests
    places = Places("homedocs")
    ctx = LaunchContext(places=places, helper=None, secret=SECRET, port=PORT, tailnet_host=lambda: TAILNET)
    settings = Settings.load(places.data_dir / "settings.json")
    engine = Engine(places.data_dir, settings.folders, settings.left_out, models=dict.fromkeys(ROLES))
    app = create_app(ctx, None, engine=engine, settings=settings)
    with TestClient(app, client=("127.0.0.1", 50000)) as c:
        yield c
    engine.close()


def test_status_is_open_to_the_phone(client):
    assert client.get("/api/status", headers=AWAY).status_code == 200


def test_owner_adds_a_folder_with_a_non_ascii_name(client, tmp_path):
    folder = tmp_path / "Ann Lee – père"
    folder.mkdir()
    r = client.post("/api/folders", json={"path": str(folder)}, headers=OWNER)
    assert r.status_code == 200 and str(folder) in r.json()["folders"]
    assert client.get("/api/settings", headers=OWNER).json()["folders"] == [str(folder)]


def test_phone_cannot_change_folders(client, tmp_path):
    r = client.post("/api/folders", json={"path": str(tmp_path)}, headers=AWAY)
    assert r.status_code == 403
    assert client.get("/api/settings", headers=OWNER).json()["folders"] == []


def test_adding_a_missing_folder_is_refused(client, tmp_path):
    r = client.post("/api/folders", json={"path": str(tmp_path / "nope")}, headers=OWNER)
    assert r.status_code == 400


def test_left_out_and_back_in(client, tmp_path):
    sub = str(tmp_path / "sub")
    assert client.post("/api/left-out", json={"path": sub}, headers=OWNER).json()["left_out"] == [sub]
    back = client.request("DELETE", "/api/left-out", json={"path": sub}, headers=OWNER)
    assert back.json()["left_out"] == []


def test_first_run_adds_the_added_folder_and_settings_survive_restart(client):
    r = client.post("/api/first-run/done", headers=OWNER).json()
    assert r["first_run_done"] is True and r["added_folder"].endswith("Added documents")
    assert r["added_folder"] in r["folders"]
    assert Settings.load(Places("homedocs").data_dir / "settings.json").first_run_done is True


def test_library_is_empty_at_first(client):
    r = client.get("/api/library", headers=OWNER).json()
    assert r == {"files": {"indexed": 0, "pending": 0, "failed": 0, "skipped": 0, "offline": 0},
                 "unreadable": [], "passages": 0}  # fmt: skip


def test_ask_on_an_empty_library_says_so(client):
    r = client.post("/api/ask", json={"question": "What is the deductible?"}, headers=OWNER)
    assert r.status_code == 200 and r.json()["status"] == "empty"


def test_phone_adds_a_document_and_the_same_again_is_already_here(client):
    headers = {**AWAY, "Content-Type": "application/octet-stream"}
    first = client.post("/api/documents?name=Lease%20%C3%A9t%C3%A9.txt", content=b"the lease", headers=headers)
    assert first.json()["status"] == "saved"
    again = client.post("/api/documents?name=copy.txt", content=b"the lease", headers=headers)
    assert again.json()["status"] == "already_here"
