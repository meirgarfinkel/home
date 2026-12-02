# SPDX-License-Identifier: AGPL-3.0-or-later
# Remove in the ☰ menu: the opposite of Add folder. HomePix forgets the folder and its photos; no file is touched.
import pytest
from synthetic import make_library
from test_api_timeline import OWNER, PORT, TAILNET, VISITOR, client
from test_indexer import tree_hash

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


def test_removing_a_folder_is_for_the_owner_only(built):
    tmp, lib, info, index, indexer = built
    lib_id = index.libraries()[0].id
    r = client(built).post(f"/api/libraries/{lib_id}/remove", headers=VISITOR | {"Origin": f"https://{TAILNET}"})
    assert r.status_code == 403
    assert len(index.libraries()) == 2
