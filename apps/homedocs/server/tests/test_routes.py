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
    tailnet = {"host": TAILNET}  # a test can set it to None: Tailscale not ready yet
    monkeypatch.setenv("HOME_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setattr(routes, "start_index", lambda engine: None)  # no background indexing in these tests
    places = Places("homedocs")
    ctx = LaunchContext(places=places, helper=None, secret=SECRET, port=PORT, tailnet_host=lambda: tailnet["host"])
    settings = Settings.load(places.data_dir / "settings.json")
    engine = Engine(places.data_dir, settings.folders, settings.left_out, models=dict.fromkeys(ROLES))
    app = create_app(ctx, None, engine=engine, settings=settings)
    with TestClient(app, client=("127.0.0.1", 50000)) as c:
        c.tailnet = tailnet
        c.engine = engine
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


def test_qr_shows_the_tailnet_address(client):
    r = client.get("/api/qr", headers=AWAY)
    assert r.status_code == 200 and r.headers["content-type"] == "image/svg+xml"


def test_qr_waits_for_tailscale(client):
    client.tailnet["host"] = None
    assert client.get("/api/qr", headers=OWNER).status_code == 409


def test_start_with_computer_is_the_owners_switch(client, monkeypatch):
    from home_core import autostart

    written = {}
    monkeypatch.setattr(autostart, "set", lambda app, command, on: written.update(app=app, on=on))
    monkeypatch.setattr(autostart, "enabled", lambda app: written.get("on", False))
    assert client.put("/api/start-with-computer", json={"on": True}, headers=AWAY).status_code == 403
    r = client.put("/api/start-with-computer", json={"on": True}, headers=OWNER)
    assert r.json()["start_with_computer"] is True and written == {"app": "homedocs", "on": True}


def test_model_download_reports_and_is_owner_only(client, monkeypatch):
    from homedocs_server import download

    monkeypatch.setattr(download.Downloader, "pending", lambda self: [object()])
    monkeypatch.setattr(download.Downloader, "_run", lambda self: None)  # the thread does nothing here
    assert client.post("/api/models/download", headers=AWAY).status_code == 403
    assert client.post("/api/models/download", headers=OWNER).json()["state"] == "downloading"
    assert client.get("/api/models", headers=AWAY).json()["state"] == "downloading"


def test_a_pages_own_address_serves_the_page(tmp_path, monkeypatch):
    web = tmp_path / "dist"
    web.mkdir()
    (web / "index.html").write_text("<!doctype html><title>HomeDocs</title>")
    monkeypatch.setenv("HOME_DATA_DIR", str(tmp_path / "data"))
    places = Places("homedocs")
    ctx = LaunchContext(places=places, helper=None, secret=SECRET, port=PORT, tailnet_host=lambda: None)
    settings = Settings.load(places.data_dir / "settings.json")
    engine = Engine(places.data_dir, [], [], models=dict.fromkeys(ROLES))
    with TestClient(create_app(ctx, web, engine=engine, settings=settings), client=("127.0.0.1", 50000)) as c:
        assert "HomeDocs" in c.get("/settings", headers=OWNER).text
        assert c.get("/api/nothing", headers=OWNER).status_code == 404
    engine.close()


def test_the_folder_window_adds_the_chosen_folder(client, tmp_path, monkeypatch):
    folder = tmp_path / "Papers"
    folder.mkdir()
    monkeypatch.setattr(routes, "pick_folder", lambda title: folder)
    assert client.post("/api/folders/pick", headers=AWAY).status_code == 403
    r = client.post("/api/folders/pick", headers=OWNER).json()
    assert r["result"] == "added" and r["folders"] == [str(folder)]


def test_leaving_out_needs_a_folder_inside_a_searched_one(client, tmp_path, monkeypatch):
    folder, inside = tmp_path / "Papers", tmp_path / "Papers" / "Old"
    inside.mkdir(parents=True)
    monkeypatch.setattr(routes, "pick_folder", lambda title: folder)
    client.post("/api/folders/pick", headers=OWNER)
    assert client.post("/api/left-out/pick", headers=OWNER).json()["result"] == "unavailable"  # the folder itself
    monkeypatch.setattr(routes, "pick_folder", lambda title: inside)
    r = client.post("/api/left-out/pick", headers=OWNER).json()
    assert r["result"] == "left-out" and r["left_out"] == [str(inside)]


def test_the_phone_apps_codes(client):
    for which in ("app", "connect", "address"):
        r = client.get(f"/api/qr?for={which}", headers=OWNER)
        assert r.status_code == 200 and r.headers["content-type"] == "image/svg+xml"
    client.tailnet["host"] = None
    assert client.get("/api/qr?for=app", headers=OWNER).status_code == 200  # (the download needs no Tailscale)
    assert client.get("/api/qr?for=connect", headers=OWNER).status_code == 409


def test_the_page_sees_the_version_and_only_the_computer_can_update(client):
    body = client.get("/api/update", headers=AWAY).json()
    assert body == {
        "version": None,
        "can_update": False,
        "offer": None,
        "restarts": False,
        "latest": None,
        "by_hand": None,
    }
    assert client.post("/api/update", headers=AWAY).status_code == 403
    assert client.post("/api/update", headers=OWNER).status_code == 409  # (run from source: nothing to update)


def _file_row(client, path, offline=0) -> int:
    db = client.engine.lib.db
    cur = db.execute(
        "INSERT INTO files (path, name, size, mtime, status, offline) VALUES (?, ?, 1, 0, 'indexed', ?)",
        (str(path), path.name, offline),
    )
    db.commit()
    return cur.lastrowid


def test_a_document_opens_by_its_number(client, tmp_path):
    doc = tmp_path / "Home insurance – 2024.pdf"
    doc.write_bytes(b"%PDF-1.4 a policy")
    n = _file_row(client, doc)
    for headers in (OWNER, AWAY):
        r = client.get(f"/api/file/{n}", headers=headers)
        assert r.status_code == 200 and r.content == b"%PDF-1.4 a policy"
        assert r.headers["content-type"] == "application/pdf"
        assert r.headers["content-disposition"].startswith("inline")
        assert "2024.pdf" in r.headers["content-disposition"]


def test_a_text_document_is_shown_as_text(client, tmp_path):
    doc = tmp_path / "notes.md"
    doc.write_text("# Notes", encoding="utf-8")
    r = client.get(f"/api/file/{_file_row(client, doc)}", headers=OWNER)
    assert r.headers["content-type"] == "text/markdown; charset=utf-8"


def test_a_missing_or_unplugged_document_isnt_sent(client, tmp_path):
    gone = tmp_path / "gone.pdf"
    unplugged = tmp_path / "unplugged.pdf"
    unplugged.write_bytes(b"x")
    for n in (999, _file_row(client, gone), _file_row(client, unplugged, offline=1)):
        r = client.get(f"/api/file/{n}", headers=OWNER)
        assert r.status_code == 404 and r.json()["detail"] == "This document isn't here now."


def test_a_fresh_install_shows_the_setup(client):
    assert client.get("/api/setup", headers=OWNER).json() == {"finished": False}
    assert client.post("/api/setup/finish", headers=AWAY).status_code == 403
    assert client.post("/api/setup/finish", headers=OWNER).json() == {"finished": True}
    assert client.get("/api/setup", headers=AWAY).json() == {"finished": True}
