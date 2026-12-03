# SPDX-License-Identifier: AGPL-3.0-or-later
# The phone's routes over HTTP: only the paired phone, from its own device, with its token, can ask or send; what
# it sends lands in its own folder and the phone's import brings it into the library.
import datetime as dt
import random
import time
from urllib.parse import quote

import pytest
from phone_client import PhoneClient
from synthetic import write_photo
from test_api_timeline import OWNER, PORT, TAILNET, VISITOR, client

from home_core.places import Places
from homepix_server import phones
from homepix_server.changes import Changes
from homepix_server.db import Index
from homepix_server.importer import Importer
from homepix_server.indexer import Indexer


@pytest.fixture
def built(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME_DATA_DIR", str(tmp_path / "appdata"))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))
    lib = tmp_path / "Pictures"
    lib.mkdir()
    index = Index(tmp_path / "data" / "index.db")
    indexer = Indexer(index, tmp_path / "data" / "thumbs")
    indexer.add_folder(lib)
    indexer.run_pass()
    return tmp_path, lib, None, index, indexer


@pytest.fixture
def paired(built):
    tmp, lib, _, index, _ = built
    data = Places("homepix").data_dir
    phone_id, token = phones.pair(index, data, "Zoe's phone", "zoe@example.com", "pixel")
    shot = tmp / "camera" / "IMG_1.jpg"
    shot.parent.mkdir()
    write_photo(shot, dt.datetime(2024, 5, 1, 10, 0), random.Random(3), size=(320, 240))
    return phone_id, token, shot, phones.folder(data, phone_id)


def run_imports(built):
    tmp, lib, _, index, indexer = built
    changes = Changes(index)
    changes.start()
    try:
        ticket = Importer(index, changes, indexer, Places("homepix").data_dir).check(now=time.time())
        if ticket is not None:
            changes.wait(ticket, 30)
    finally:
        changes.stop()


def test_a_phone_sends_a_photo_into_the_library(built, paired):
    tmp, lib, _, index, _ = built
    _, token, shot, folder = paired
    with client(built) as c:
        phone = PhoneClient(c, token, VISITOR)
        assert [w["received"] for w in phone.have([(shot, "DCIM/Camera/IMG_1.jpg")]).json()["want"]] == [0]
        size = shot.stat().st_size
        last = phone.send(shot, "DCIM/Camera/IMG_1.jpg", chunk=size // 3 + 1)
        assert last == {"received": size, "done": True, "status": 200}
        assert (folder / "DCIM" / "Camera" / "IMG_1.jpg").read_bytes() == shot.read_bytes()
        run_imports(built)
        assert (lib / "Zoe's phone" / "IMG_1.jpg").read_bytes() == shot.read_bytes()
        assert sum(m["count"] for m in c.get("/api/timeline", headers=OWNER).json()["months"]) == 1
        assert phone.have([(shot, "DCIM/Camera/IMG_1.jpg")]).json() == {"want": []}


def test_a_cut_upload_resumes_over_http(built, paired):
    _, token, shot, folder = paired
    with client(built) as c:
        phone = PhoneClient(c, token, VISITOR)
        size = shot.stat().st_size
        assert phone.send(shot, "IMG_1.jpg", chunk=1000, stop_after=1) == {
            "received": 1000,
            "done": False,
            "status": 200,
        }
        assert phone.have([(shot, "IMG_1.jpg")]).json()["want"][0]["received"] == 1000
        assert phone.send(shot, "IMG_1.jpg", chunk=size)["done"] is True
    assert (folder / "IMG_1.jpg").read_bytes() == shot.read_bytes()


def test_a_wrong_start_is_answered_with_what_is_there(built, paired):
    _, token, shot, _ = paired
    with client(built) as c:
        phone = PhoneClient(c, token, VISITOR)
        phone.send(shot, "IMG_1.jpg", chunk=1000, stop_after=1)
        sha = PhoneClient.describe(shot, "IMG_1.jpg")["sha256"]
        r = c.put(f"/api/phone/file/{sha}", params={"path": "IMG_1.jpg", "time": 0}, content=b"x" * 10,
                  headers=phone.headers | {"Content-Range": f"bytes 0-9/{shot.stat().st_size}"})  # fmt: skip
        assert (r.status_code, r.json()["received"]) == (409, 1000)


OTHER_DEVICE = VISITOR | {"Home-Device": quote("laptop", safe="")}
PAGE = VISITOR | {"Origin": f"https://{TAILNET}"}


@pytest.mark.parametrize(
    ("headers", "token"),
    [(OWNER | {"Origin": f"http://localhost:{PORT}"}, "mine"), (OTHER_DEVICE, "mine"), (VISITOR, "wrong"),
     (PAGE, None), (VISITOR, "removed")],
)  # fmt: skip
def test_only_the_paired_phone_can_send(built, paired, headers, token):
    index = built[3]
    phone_id, mine, shot, folder = paired
    if token == "removed":
        index.remove_import(phones.by_token(index, mine).import_id)
    use = {"mine": mine, "removed": mine, "wrong": "x" * 43}.get(token)
    h = headers | ({"Authorization": f"Bearer {use}"} if use else {})
    sha, size = PhoneClient.describe(shot, "IMG_1.jpg")["sha256"], shot.stat().st_size
    with client(built) as c:
        r1 = c.post("/api/phone/have", headers=h, json={"files": [PhoneClient.describe(shot, "IMG_1.jpg")]})
        r2 = c.put(f"/api/phone/file/{sha}", params={"path": "IMG_1.jpg", "time": 0}, content=shot.read_bytes(),
                   headers=h | {"Content-Range": f"bytes 0-{size - 1}/{size}"})  # fmt: skip
    assert (r1.status_code, r2.status_code) == (403, 403)
    assert not any(p.is_file() for p in folder.rglob("*"))


def test_have_refuses_too_many_files(built, paired):
    _, token, shot, _ = paired
    with client(built) as c:
        h = VISITOR | {"Authorization": f"Bearer {token}"}
        one = PhoneClient.describe(shot, "IMG_1.jpg")
        assert c.post("/api/phone/have", headers=h, json={"files": [one] * 10_001}).status_code == 422


# --- pairing with a one-time code (part 2: the phone app scans it on Use on your phone) -----------------------

PAIRING = VISITOR | {"Home-Device": "homepix-pixel"}  # (the app's own tailnet device)


def pair_with(c, code, headers=PAIRING):
    return c.post("/api/phone/pair", headers=headers | {"Authorization": f"Bearer {code}"})


def test_a_code_pairs_once(built):
    tmp, lib, _, index, _ = built
    with client(built) as c:
        shown = c.get("/api/phone/pair-code", headers=OWNER).json()
        assert shown["host"] == TAILNET and shown["expires"] > time.time()
        r = pair_with(c, shown["code"])
        assert r.status_code == 200
        got = r.json()
        assert got["name"] == "pixel" and got["token"] and got["phoneId"]
        again = pair_with(c, shown["code"])
        assert again.status_code == 403
        assert again.json()["detail"] == "That code isn't valid any more. Show a new one on your computer."
    assert (lib / "pixel").is_dir()


def test_the_token_from_pairing_sends(built):
    with client(built) as c:
        token = pair_with(c, c.get("/api/phone/pair-code", headers=OWNER).json()["code"]).json()["token"]
        r = c.post("/api/phone/have", headers=PAIRING | {"Authorization": f"Bearer {token}"}, json={"files": []})
    assert r.status_code == 200


def test_a_code_expires_after_10_minutes(built, monkeypatch):
    with client(built) as c:
        code = c.get("/api/phone/pair-code", headers=OWNER).json()["code"]
        later = time.time() + 601
        monkeypatch.setattr(phones.time, "time", lambda: later)
        assert pair_with(c, code).status_code == 403


def test_a_new_code_replaces_the_old(built):
    with client(built) as c:
        old = c.get("/api/phone/pair-code", headers=OWNER).json()["code"]
        new = c.get("/api/phone/pair-code", headers=OWNER).json()["code"]
        assert old != new
        assert pair_with(c, old).status_code == 403
        assert pair_with(c, new).status_code == 200


def test_a_made_up_code_or_none_is_refused(built):
    with client(built) as c:
        c.get("/api/phone/pair-code", headers=OWNER)
        assert pair_with(c, "made-up").status_code == 403
        assert c.post("/api/phone/pair", headers=PAIRING).status_code == 403


def test_the_owner_cant_pair_itself(built):
    with client(built) as c:
        code = c.get("/api/phone/pair-code", headers=OWNER).json()["code"]
        assert pair_with(c, code, headers=OWNER).status_code == 403
        assert pair_with(c, code).status_code == 200  # (the code wasn't used up)


def test_pair_code_paired_and_its_qr_are_the_owners_only(built):
    with client(built) as c:
        for path in ("/api/phone/pair-code", "/api/phone/paired", "/api/qr?for=pair"):
            assert c.get(path, headers=VISITOR).status_code == 403, path


def test_the_pair_qr_is_a_homepix_code(built):
    with client(built) as c:
        r = c.get("/api/qr?for=pair", headers=OWNER)
        assert r.status_code == 200 and r.headers["content-type"].startswith("image/svg")
        code = c.get("/api/phone/pair-code", headers=OWNER).json()["code"]
        assert phones.pair_link(TAILNET, code) == f"homepix://pair?host={TAILNET}&code={code}"


def test_paired_says_which_phone_paired_last(built):
    with client(built) as c:
        assert c.get("/api/phone/paired", headers=OWNER).json() is None
        pair_with(c, c.get("/api/phone/pair-code", headers=OWNER).json()["code"])
        got = c.get("/api/phone/paired", headers=OWNER).json()
    assert got["name"] == "pixel" and got["id"]
