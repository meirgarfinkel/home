# SPDX-License-Identifier: AGPL-3.0-or-later
# Pairing a phone: it gets an import of its own, whose Comes from is a folder HomePix keeps and whose Goes into is
# a new folder in the library named after the phone; what lands there is imported at once (no settling).
import datetime as dt
import random
import time

import pytest
from synthetic import write_photo

from homepix_server import imports, phones
from homepix_server.changes import Changes
from homepix_server.db import Index
from homepix_server.importer import Importer
from homepix_server.indexer import Indexer


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))
    lib = tmp_path / "Pictures"
    lib.mkdir()
    data = tmp_path / "data"
    index = Index(data / "index.db")
    indexer = Indexer(index, data / "thumbs")
    indexer.add_folder(lib)
    changes = Changes(index)
    indexer.held = changes.held
    changes.start()
    yield index, indexer, changes, lib, data
    changes.stop()


def test_pairing_makes_an_import_into_a_new_library_folder(home):
    index, _, _, lib, data = home
    phone_id, token = phones.pair(index, data, "Meir's phone", "meir@example.com", "pixel")
    phone = phones.by_token(index, token)
    assert phone.id == phone_id and (phone.login, phone.device) == ("meir@example.com", "pixel")
    row = index.import_(phone.import_id)
    assert (row.name, row.phone, row.empty_after, row.tidy, row.ask_first, row.paused) == (
        "Meir's phone", True, True, False, False, False,
    )  # fmt: skip
    assert (lib / "Meir's phone").is_dir()
    assert imports.goes_into(index, row) == lib / "Meir's phone"
    assert imports.comes_from(row) == phones.folder(data, phone_id).resolve()
    assert imports.problem(index, row, data) is None
    assert phones.by_token(index, "other") is None
    assert len(token) >= 40


def test_pairing_needs_a_library(tmp_path):
    index = Index(tmp_path / "index.db")
    with pytest.raises(ValueError, match="Add a library folder first."):
        phones.pair(index, tmp_path / "data", "Meir's phone", "meir@example.com", "pixel")
    assert index.imports() == []


@pytest.mark.parametrize(
    ("name", "folder"),
    [
        ("a/b:c", "a_b_c"),
        (" .. ", "Phone"),
        ("", "Phone"),
        ('x*?"<>|\\y', "x_______y"),
        ("Zoë's\x01Pixel", "Zoë's_Pixel"),
    ],
)
def test_folder_name_is_safe(name, folder):
    assert phones.folder_name(name) == folder


def test_a_phones_file_is_imported_at_once(home):
    index, _, changes, lib, data = home
    phone_id, token = phones.pair(index, data, "Meir's phone", "meir@example.com", "pixel")
    sent = phones.folder(data, phone_id) / "DCIM" / "Camera"
    sent.mkdir(parents=True)
    write_photo(sent / "IMG_1.jpg", dt.datetime(2024, 5, 1, 10, 0), random.Random(7), size=(64, 48))
    importer = Importer(index, changes, home[1], data)
    ticket = importer.check(now=time.time())  # (just arrived: no waiting for it to settle)
    assert ticket is not None
    changes.wait(ticket, 30)
    assert (lib / "Meir's phone" / "IMG_1.jpg").is_file()
    assert not (sent / "IMG_1.jpg").exists()
    assert index.months() == [(202405, 1)]
