# SPDX-License-Identifier: AGPL-3.0-or-later
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote

import pytest
from starlette.testclient import TestClient
from synthetic import make_library

from home_core.folders import PickerUnavailable
from home_core.helper import HelperStatus
from home_core.launch import LaunchContext
from home_core.places import Places
from homepix_server import thumbs
from homepix_server.app import create_app
from homepix_server.db import Index
from homepix_server.indexer import Indexer

PORT = 47250
TAILNET = "homepix.tail1.ts.net"
OWNER = {"Host": f"localhost:{PORT}"}
VISITOR = {
    "Host": TAILNET,
    "Home-User-Login": quote("zoe@example.com", safe=""),
    "Home-User-Name": "Zoe",
    "Home-Device": "pixel",
    "Home-Helper-Secret": "s",
}


@dataclass
class StubHelper:
    status: HelperStatus


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("api")
    lib = tmp / "Pictures"
    info = make_library(lib, 30, seed=8)
    index = Index(tmp / "data" / "index.db")
    indexer = Indexer(index, tmp / "data" / "thumbs")
    indexer.add_folder(lib)
    indexer.run_pass()
    return tmp, lib, info, index, indexer


def client(built, pick=lambda title: None):
    tmp, lib, info, index, indexer = built
    ctx = LaunchContext(
        places=Places("homepix"), helper=StubHelper(HelperStatus("ready", url=f"https://{TAILNET}")),
        secret="s", port=PORT, tailnet_host=lambda: TAILNET,
    )  # fmt: skip
    app = create_app(ctx, None, index=index, indexer=indexer, thumbs_dir=indexer.thumbs_dir, pick=pick)
    return TestClient(app, client=("127.0.0.1", 50000))


@pytest.fixture(autouse=True)
def data_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME_DATA_DIR", str(tmp_path))


def test_the_timeline_is_months_newest_first_with_status(built):
    _, _, info, index, _ = built
    body = client(built).get("/api/timeline", headers=VISITOR).json()
    months = [m["month"] for m in body["months"]]
    assert months == sorted(months, reverse=True)
    assert sum(m["count"] for m in body["months"]) == info.items
    assert body["months"][0]["month"][4] == "-"
    assert body["status"] == {
        "state": "idle", "done": 0, "total": 0, "scanning": None, "offline": [], "unreadable": 1, "message": None,
    }  # fmt: skip
    assert body["thumbs"] == {"format": thumbs.FORMAT, "sizes": list(thumbs.SIZES)}


def test_a_month_is_compact(built):
    c = client(built)
    month = c.get("/api/timeline", headers=OWNER).json()["months"][0]
    body = c.get(f"/api/timeline/{month['month']}", headers=OWNER).json()
    assert len(body["ids"]) == len(body["fingerprints"]) == len(body["kinds"]) == month["count"]
    assert set(body["kinds"]) <= set("pvl")
    assert c.get("/api/timeline/1999-01", headers=OWNER).status_code == 404
    assert c.get("/api/timeline/not-a-month", headers=OWNER).status_code in (404, 422)


def test_thumbnails_are_cached_forever(built):
    c = client(built)
    month = c.get("/api/timeline", headers=OWNER).json()["months"][0]["month"]
    fp = c.get(f"/api/timeline/{month}", headers=OWNER).json()["fingerprints"][0]
    r = c.get(f"/thumbs/{fp}-256.{thumbs.FORMAT}", headers=VISITOR)
    assert r.status_code == 200
    assert r.headers["cache-control"] == "public, max-age=31536000, immutable"
    assert r.headers["content-type"] == f"image/{thumbs.FORMAT}"


@pytest.mark.parametrize("name", ["..%2F..%2Fsecret-256.webp", "zz-256.webp", f"{'a' * 40}-999.webp", "x"])
def test_anything_else_under_thumbs_is_not_found(built, name):
    assert client(built).get(f"/thumbs/{name}", headers=OWNER).status_code == 404


def test_add_folder_is_for_the_owner_only(built):
    r = client(built, pick=lambda t: Path("/nowhere")).post(
        "/api/libraries/pick", headers=VISITOR | {"Origin": f"https://{TAILNET}"}
    )
    assert r.status_code == 403


def post_pick(built, pick):
    return client(built, pick=pick).post("/api/libraries/pick", headers=OWNER | {"Origin": f"http://localhost:{PORT}"})


def test_add_folder_answers(built):
    _, lib, *_ = built
    assert post_pick(built, lambda t: None).json() == {"result": "cancelled"}
    assert post_pick(built, lambda t: lib).json() == {"result": "already", "label": "Pictures"}
    assert post_pick(built, lambda t: lib / "2015").json() == {"result": "overlaps", "label": "Pictures"}
    assert post_pick(built, lambda t: lib / ".private").json() == {"result": "hidden", "label": ".private"}
    got = post_pick(built, lambda t: PickerUnavailable("This computer couldn't show a folder window.")).json()
    assert got == {"result": "unavailable", "message": "This computer couldn't show a folder window."}


def test_libraries_are_listed_with_their_counts(built):
    _, lib, info, *_ = built
    assert client(built).get("/api/libraries", headers=OWNER).json() == [
        {"id": 1, "label": "Pictures", "path": str(lib), "online": True, "count": info.items, "leftOut": []}
    ]


def test_without_a_folder_window_a_typed_path_adds_the_folder(built):
    tmp, *_ = built
    (tmp / "More").mkdir()
    c = client(built, pick=lambda t: pytest.fail("no window when a path is typed"))
    here = OWNER | {"Origin": f"http://localhost:{PORT}"}
    assert c.post("/api/libraries/pick", headers=here, json={"path": str(tmp / "More")}).json() == {
        "result": "added",
        "label": "More",
    }
    got = c.post("/api/libraries/pick", headers=here, json={"path": str(tmp / "Nope")}).json()
    assert got == {"result": "not-a-folder", "message": f"There's no folder {tmp / 'Nope'} on this computer."}
