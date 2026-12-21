# SPDX-License-Identifier: AGPL-3.0-or-later
# Imports in Settings: list, new, edit, pause, Check now, remove, Review. Add and Choose… are the computer's;
# the rest work from anywhere. A Review thumbnail is only ever of a file in that import's own waiting batch.
import datetime as dt
import random

import pytest
from synthetic import write_photo
from test_api_timeline import OWNER, PORT, TAILNET, VISITOR, client

from home_core.folders import PickerUnavailable
from homepix_server import imports as imports_mod
from homepix_server import incoming
from homepix_server.db import Index
from homepix_server.indexer import Indexer

LOCAL = OWNER | {"Origin": f"http://localhost:{PORT}"}
AWAY = VISITOR | {"Origin": f"https://{TAILNET}"}


@pytest.fixture
def built(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME_DATA_DIR", str(tmp_path / "appdata"))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))
    monkeypatch.setattr(incoming, "SETTLE", 0)
    lib = tmp_path / "Pictures"
    (lib / "Imported").mkdir(parents=True)
    write_photo(lib / "x.jpg", dt.datetime(2020, 1, 1), random.Random(1), size=(64, 48))
    (tmp_path / "Inbox").mkdir()
    index = Index(tmp_path / "data" / "index.db")
    indexer = Indexer(index, tmp_path / "data" / "thumbs")
    indexer.add_folder(lib)
    indexer.run_pass()
    return tmp_path, lib, None, index, indexer


def body(tmp, **more):
    return {"name": "Inbox", "comesFrom": str(tmp / "Inbox"), "goesInto": str(tmp / "Pictures" / "Imported"),
            "tidy": False, "emptyAfter": True, "askFirst": False} | more  # fmt: skip


def drop(folder, *names):
    for i, name in enumerate(names):
        write_photo(folder / name, dt.datetime(2024, 5, 1, 10, 0, i), random.Random(100 + i), size=(64, 48))


def test_new_import_is_listed(built):
    tmp, *_ = built
    with client(built) as c:
        r = c.post("/api/imports", headers=LOCAL, json=body(tmp))
        assert r.json() == {"ok": True, "id": r.json()["id"]}
        got = c.get("/api/imports", headers=OWNER).json()
    assert got == [{
        "id": r.json()["id"], "name": "Inbox", "comesFrom": str(tmp / "Inbox"), "comesFromLabel": "Inbox",
        "goesInto": "Pictures/Imported", "goesIntoPath": str(tmp / "Pictures" / "Imported"), "tidy": False,
        "emptyAfter": True, "askFirst": False, "paused": False, "checked": got[0]["checked"], "imported": None,
        "importedCount": None, "waiting": None, "pending": 0, "phone": False,
    }]  # fmt: skip


def test_a_problem_is_said_in_words(built):
    tmp, *_ = built
    with client(built) as c:
        assert c.post("/api/imports", headers=LOCAL, json=body(tmp, name=" ")).json() == {
            "problem": "Give it a name (step 3)."
        }
        got = c.post("/api/imports", headers=LOCAL, json=body(tmp, goesInto=str(tmp / "Inbox"))).json()
        assert got == {"problem": "Choose where in your library they should go (step 2)."}


def test_comes_from_inside_the_library_asks_then_leaves_it_out(built):
    tmp, lib, _, index, _ = built
    (lib / "Inbox").mkdir()
    with client(built) as c:
        got = c.post("/api/imports", headers=LOCAL, json=body(tmp, comesFrom=str(lib / "Inbox"))).json()
        assert got == {
            "confirm": "That folder is inside your library (Pictures). HomePix will hide it from the library and "
            "show its photos once they're imported."
        }
        assert index.imports() == []
        got = c.post("/api/imports", headers=LOCAL, json=body(tmp, comesFrom=str(lib / "Inbox"), confirmLeaveOut=True))
        assert got.json()["ok"] is True
    assert index.left_out(index.libraries()[0].id) == ["Inbox"]


def test_edit_keeps_its_status_and_pause_and_remove_work_from_anywhere(built):
    tmp, lib, _, index, _ = built
    with client(built) as c:
        i = c.post("/api/imports", headers=LOCAL, json=body(tmp)).json()["id"]
        assert c.put(f"/api/imports/{i}", headers=LOCAL, json=body(tmp, name="iCloud", tidy=True)).json()["ok"]
        assert (index.import_(i).name, index.import_(i).tidy) == ("iCloud", True)
        assert c.post(f"/api/imports/{i}/pause", headers=AWAY, json={"paused": True}).status_code == 200
        assert index.import_(i).paused is True
        assert c.post(f"/api/imports/{i}/check", headers=AWAY).status_code == 200
        assert c.delete(f"/api/imports/{i}", headers=AWAY).status_code == 200
        assert index.imports() == []
        assert c.delete(f"/api/imports/{i}", headers=AWAY).status_code == 404


def test_setting_up_is_for_the_computer_only(built):
    tmp, *_ = built
    with client(built) as c:
        assert c.post("/api/imports", headers=AWAY, json=body(tmp)).status_code == 403
        i = c.post("/api/imports", headers=LOCAL, json=body(tmp)).json()["id"]
        assert c.put(f"/api/imports/{i}", headers=AWAY, json=body(tmp)).status_code == 403
        assert c.post("/api/imports/pick-from", headers=AWAY).status_code == 403
        assert c.post("/api/imports/pick-into", headers=AWAY).status_code == 403


def test_choosing_folders(built):
    tmp, *_ = built
    titles = []

    def pick(title):
        titles.append(title)
        return tmp / "Inbox"

    with client(built, pick=pick) as c:
        assert c.post("/api/imports/pick-from", headers=LOCAL).json() == {
            "result": "chosen",
            "path": str(tmp / "Inbox"),
        }
        c.post("/api/imports/pick-into", headers=LOCAL)
    assert titles == ["Choose the folder new photos arrive in", "Choose where in your library they go"]
    with client(built, pick=lambda t: None) as c:
        assert c.post("/api/imports/pick-from", headers=LOCAL).json() == {"result": "cancelled"}
    with client(built, pick=lambda t: PickerUnavailable("No window.")) as c:
        got = c.post("/api/imports/pick-into", headers=LOCAL).json()
        assert got == {"result": "unavailable", "message": "No window."}


def test_check_now_imports(built):
    tmp, lib, _, index, _ = built
    drop(tmp / "Inbox", "a.jpg")
    with client(built) as c:
        i = c.post("/api/imports", headers=LOCAL, json=body(tmp)).json()["id"]
        assert c.post(f"/api/imports/{i}/check", headers=AWAY).json() == {"ok": True}
        assert c.get("/api/changes/last", headers=OWNER).json()["summary"] == "Imported 1 photo from Inbox"
    assert (lib / "Imported" / "a.jpg").is_file()


def test_review_lists_unticks_and_imports(built):
    tmp, lib, _, index, _ = built
    drop(tmp / "Inbox", "a.jpg", "b.jpg")
    with client(built) as c:
        i = c.post("/api/imports", headers=LOCAL, json=body(tmp, askFirst=True)).json()["id"]
        c.post(f"/api/imports/{i}/check", headers=AWAY)
        assert c.get("/api/imports", headers=AWAY).json()[0]["pending"] == 2
        files = c.get(f"/api/imports/{i}/review", headers=AWAY).json()["files"]
        assert files == [
            {"path": str(tmp / "Inbox" / "a.jpg"), "goesTo": "Pictures/Imported/a.jpg", "kind": "photo"},
            {"path": str(tmp / "Inbox" / "b.jpg"), "goesTo": "Pictures/Imported/b.jpg", "kind": "photo"},
        ]
        thumb = c.get(f"/api/imports/{i}/review/thumb", headers=AWAY, params={"path": files[0]["path"]})
        assert thumb.status_code == 200 and thumb.headers["content-type"] == "image/jpeg"
        r = c.post(f"/api/imports/{i}/review", headers=AWAY, json={"unticked": [files[1]["path"]]})
        assert r.json() == {"ok": True}
        assert c.get(f"/api/imports/{i}/review", headers=AWAY).json() == {"files": []}
    assert (lib / "Imported" / "a.jpg").is_file() and (tmp / "Inbox" / "b.jpg").is_file()


def test_review_cancel_leaves_everything(built):
    tmp, lib, _, index, _ = built
    drop(tmp / "Inbox", "a.jpg")
    with client(built) as c:
        i = c.post("/api/imports", headers=LOCAL, json=body(tmp, askFirst=True)).json()["id"]
        c.post(f"/api/imports/{i}/check", headers=AWAY)
        assert c.post(f"/api/imports/{i}/review/cancel", headers=AWAY).json() == {"ok": True}
        assert c.get("/api/imports", headers=AWAY).json()[0]["pending"] == 0
    assert (tmp / "Inbox" / "a.jpg").is_file()


def test_review_thumb_only_for_pending_files(built):
    tmp, lib, _, index, _ = built
    drop(tmp / "Inbox", "a.jpg")
    with client(built) as c:
        i = c.post("/api/imports", headers=LOCAL, json=body(tmp, askFirst=True)).json()["id"]
        c.post(f"/api/imports/{i}/check", headers=AWAY)
        for path in (str(lib / "x.jpg"), str(tmp / "Inbox" / ".." / "Pictures" / "x.jpg"), "/etc/passwd"):
            got = c.get(f"/api/imports/{i}/review/thumb", headers=AWAY, params={"path": path})
            assert got.status_code == 404
        assert c.get("/api/imports/999/review/thumb", headers=AWAY, params={"path": "x"}).status_code == 404


def test_a_phones_import_is_shown_as_one(built):
    from home_core.places import Places
    from homepix_server import phones

    tmp, lib, _, index, _ = built
    data = Places("homepix").data_dir
    phone_id, token = phones.pair(index, data, "Zoe's phone", "zoe@example.com", "pixel")
    import_id = phones.by_token(index, token).import_id
    part = phones.folder(data, phone_id) / ".receiving" / f"{'a' * 64}.part"
    part.parent.mkdir()
    part.write_bytes(b"half")
    with client(built) as c:
        got = [i for i in c.get("/api/imports", headers=OWNER).json() if i["id"] == import_id][0]
        assert (got["phone"], got["name"], got["goesInto"]) == (True, "Zoe's phone", "Pictures/Zoe's phone")
        r = c.put(f"/api/imports/{import_id}", headers=LOCAL,
                  json={"name": "Zoe", "comesFrom": None, "goesInto": None, "emptyAfter": False})  # fmt: skip
        assert r.json() == {"ok": True, "id": import_id}
        row = index.import_(import_id)
        assert (row.name, row.phone, row.empty_after) == ("Zoe", True, True)
        assert imports_mod.comes_from(row) == phones.folder(data, phone_id).resolve()
        assert c.delete(f"/api/imports/{import_id}", headers=AWAY).json() == {"ok": True}
    assert phones.by_token(index, token) is None
    assert not part.exists()


# --- defaults, so nobody has to work out which folder (the owner, 2026-12-03) ---------------------------------


def test_suggestions_offer_photo_sync_folders_found_and_the_libraries(built, monkeypatch):
    tmp, lib, *_ = built
    monkeypatch.setenv("HOME", str(tmp))
    (tmp / "Pictures" / "iCloud Photos" / "Photos").mkdir(parents=True)
    (tmp / "Dropbox" / "Camera Uploads").mkdir(parents=True)
    with client(built) as c:
        got = c.get("/api/imports/suggest", params={"name": "Meir's iCloud"}, headers=OWNER).json()
        assert c.get("/api/imports/suggest", params={"name": "x"}, headers=AWAY).status_code == 403
    assert got["found"] == [
        {"label": "iCloud Photos", "path": str(tmp / "Pictures" / "iCloud Photos" / "Photos")},
        {"label": "Dropbox Camera Uploads", "path": str(tmp / "Dropbox" / "Camera Uploads")},
    ]
    assert got["newFolder"] == str(tmp / "HomePix imports" / "Meir's iCloud")
    assert got["newFolderIn"] == str(tmp / "HomePix imports")
    assert [(x["label"], x["path"]) for x in got["libraries"]] == [("Pictures", str(lib))]


def test_nothing_found_still_suggests_a_new_folder(built, monkeypatch):
    tmp, *_ = built
    monkeypatch.setenv("HOME", str(tmp / "home"))
    with client(built) as c:
        got = c.get("/api/imports/suggest", params={"name": "a/b"}, headers=OWNER).json()
    assert got["found"] == [] and got["newFolder"] == str(tmp / "home" / "HomePix imports" / "a_b")


def test_a_new_folder_named_after_the_import_is_made_on_saving(built, monkeypatch):
    tmp, lib, _, index, _ = built
    monkeypatch.setenv("HOME", str(tmp / "home"))
    with client(built) as c:
        lib_id = index.libraries()[0].id
        sent = body(tmp, name="Scans", comesFrom=None, newFolder=True, goesInto=None, intoLibrary=lib_id)
        r = c.post("/api/imports", headers=LOCAL, json=sent)
        assert r.json()["ok"] is True
    made = tmp / "home" / "HomePix imports" / "Scans"
    assert made.is_dir() and (lib / "Scans").is_dir()
    row = index.import_(r.json()["id"])
    assert (row.from_label, row.into_rel, row.tidy) == ("Scans", "Scans", False)


def test_renamed_by_date_goes_into_the_librarys_year_folders(built):
    tmp, lib, _, index, _ = built
    with client(built) as c:
        r = c.post("/api/imports", headers=LOCAL, json=body(tmp, tidy=True, goesInto=None,
                                                            intoLibrary=index.libraries()[0].id))  # fmt: skip
    row = index.import_(r.json()["id"])
    assert (row.into_rel, row.tidy) == ("", True)
    assert not (lib / "Inbox").exists()


def test_a_problem_leaves_no_new_folder_behind(built, monkeypatch):
    tmp, _, _, index, _ = built
    monkeypatch.setenv("HOME", str(tmp / "home"))
    with client(built) as c:
        r = c.post("/api/imports", headers=LOCAL, json=body(tmp, name="Scans", comesFrom=None, newFolder=True,
                                                            goesInto=None, intoLibrary=999))  # fmt: skip
    assert "problem" in r.json()
    assert not (tmp / "home" / "HomePix imports" / "Scans").exists()


def test_choosing_a_folder_by_its_typed_path(built):
    tmp, *_ = built
    (tmp / "Inbox").mkdir(exist_ok=True)
    with client(built, pick=lambda t: pytest.fail("no window when a path is typed")) as c:
        got = c.post("/api/imports/pick-from", headers=LOCAL, json={"path": str(tmp / "Inbox")}).json()
        assert got == {"result": "chosen", "path": str(tmp / "Inbox")}
        got = c.post("/api/imports/pick-into", headers=LOCAL, json={"path": "Inbox"}).json()
        assert got == {"result": "not-a-folder", "message": "Type the folder's whole path, starting with /."}
