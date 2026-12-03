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
