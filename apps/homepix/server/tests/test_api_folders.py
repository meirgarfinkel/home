# SPDX-License-Identifier: AGPL-3.0-or-later
# Settings' library folders: Remove (HomePix forgets a folder; no file is touched), Leave out a folder…, Bring back.
import pytest
from synthetic import make_library
from test_api_timeline import OWNER, PORT, TAILNET, VISITOR, client
from test_indexer import tree_hash

from home_core.folders import PickerUnavailable
from homepix_server.db import Index
from homepix_server.indexer import Indexer

LOCAL = OWNER | {"Origin": f"http://localhost:{PORT}"}


@pytest.fixture
def built(tmp_path):
    lib = tmp_path / "Pictures"
    info = make_library(lib, 20, seed=3)
    other = tmp_path / "Other"
    make_library(other, 10, seed=4)
    index = Index(tmp_path / "data" / "index.db")
    indexer = Indexer(index, tmp_path / "data" / "thumbs")
    indexer.add_folder(lib)
    indexer.add_folder(other)
    indexer.run_pass()
    return tmp_path, lib, info, index, indexer


def test_removing_a_folder_forgets_it_and_its_photos_and_touches_no_file(built):
    tmp, lib, info, index, indexer = built
    before = tree_hash(lib)
    c = client(built)
    folders = c.get("/api/libraries", headers=OWNER).json()
    pictures = next(f for f in folders if f["label"] == "Pictures")
    assert c.post(f"/api/libraries/{pictures['id']}/remove", headers=LOCAL).json() == {"ok": True}
    assert [f["label"] for f in c.get("/api/libraries", headers=OWNER).json()] == ["Other"]
    assert index.count(pictures["id"]) == 0
    assert sum(n for _, n in index.months()) == index.count(index.libraries()[0].id) > 0
    assert tree_hash(lib) == before


def test_a_removed_folder_can_be_added_again(built):
    tmp, lib, info, index, indexer = built
    c = client(built)
    first = index.libraries()[0]
    c.post(f"/api/libraries/{first.id}/remove", headers=LOCAL)
    assert indexer.add_folder(lib).result == "added"
    indexer.run_pass()
    assert sum(n for _, n in index.months()) == info.items + index.count(index.libraries()[0].id)


def test_removing_an_unknown_folder_is_not_found(built):
    assert client(built).post("/api/libraries/999/remove", headers=LOCAL).status_code == 404


def test_a_visitor_can_remove_a_folder(built):
    tmp, lib, info, index, indexer = built
    lib_id = index.libraries()[0].id
    r = client(built).post(f"/api/libraries/{lib_id}/remove", headers=AWAY)
    assert r.status_code == 200
    assert len(index.libraries()) == 1


AWAY = VISITOR | {"Origin": f"https://{TAILNET}"}


def first_year(lib):
    return sorted(p.name for p in lib.iterdir() if p.is_dir() and not p.name.startswith("."))[0]


def pictures_id(index):
    return next(x.id for x in index.libraries() if x.label == "Pictures")


def test_libraries_list_says_where_each_folder_is_and_what_is_left_out(built):
    tmp, lib, info, index, indexer = built
    year, lib_id = first_year(lib), pictures_id(index)
    total = index.count(lib_id)
    index.leave_out(lib_id, year)
    hidden = index.hidden_count(lib_id, year)
    got = next(f for f in client(built).get("/api/libraries", headers=OWNER).json() if f["id"] == lib_id)
    assert got == {
        "id": lib_id, "label": "Pictures", "path": str(lib), "online": True, "count": total - hidden,
        "leftOut": [{"path": year, "count": hidden}],
    }  # fmt: skip


def leave(built, chosen, headers=LOCAL):
    lib_id = pictures_id(built[3])
    return client(built, pick=lambda title: chosen).post(f"/api/libraries/{lib_id}/leave-out", headers=headers)


def test_leave_out_answers(built):
    tmp, lib, info, index, indexer = built
    year = first_year(lib)
    assert leave(built, None).json() == {"result": "cancelled"}
    assert leave(built, lib / year).json() == {"result": "left-out", "label": year}
    assert leave(built, lib / year).json() == {"result": "already", "label": year}
    assert leave(built, tmp / "Other").json() == {"result": "outside", "label": "Other"}
    assert leave(built, lib).json() == {"result": "outside", "label": "Pictures"}
    got = leave(built, PickerUnavailable("This computer couldn't show a folder window.")).json()
    assert got == {"result": "unavailable", "message": "This computer couldn't show a folder window."}
    assert index.left_out(pictures_id(index)) == [year]


def test_leave_out_is_for_the_owner_only(built):
    tmp, lib, *_ = built
    assert leave(built, lib / first_year(lib), headers=AWAY).status_code == 403


def test_bring_back_from_anywhere(built):
    tmp, lib, info, index, indexer = built
    year, lib_id = first_year(lib), pictures_id(index)
    before = index.count(lib_id)
    index.leave_out(lib_id, year)
    c = client(built)
    r = c.post(f"/api/libraries/{lib_id}/bring-back", headers=AWAY, json={"path": year})
    assert r.status_code == 200
    assert index.count(lib_id) == before
    assert c.post(f"/api/libraries/{lib_id}/bring-back", headers=AWAY, json={"path": "nope"}).status_code == 404


def test_leave_out_takes_a_typed_path(built):
    tmp, lib, info, index, indexer = built
    year = first_year(lib)
    headers = OWNER | {"Origin": f"http://localhost:{PORT}"}
    c = client(built, pick=lambda title: pytest.fail("no window when a path is typed"))
    got = c.post(f"/api/libraries/{pictures_id(index)}/leave-out", headers=headers, json={"path": str(lib / year)})
    assert got.json() == {"result": "left-out", "label": year}
