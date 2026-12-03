# SPDX-License-Identifier: AGPL-3.0-or-later
# Receiving a phone's file: written as a hidden part-file, resumed where a cut left it, checked against its
# SHA-256 when whole, then given its place (its path on the phone) without ever overwriting; never outside the
# phone's own folder.
import collections
import datetime as dt
import hashlib
import os
import random
import shutil

import pytest
from synthetic import write_photo

from homepix_server import phones, receive
from homepix_server.db import Index
from homepix_server.indexer import Indexer
from homepix_server.media.fingerprint import quick_hash

WHEN = 1_700_000_000.0


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))
    lib = tmp_path / "Pictures"
    lib.mkdir()
    data = tmp_path / "data"
    index = Index(data / "index.db")
    Indexer(index, data / "thumbs").add_folder(lib)
    phone_id, token = phones.pair(index, data, "Meir's phone", "meir@example.com", "pixel")
    phone = phones.by_token(index, token)
    return index, data, phone, phones.folder(data, phone_id), tmp_path


def photo_bytes(tmp_path, seed=1) -> bytes:
    p = tmp_path / f"src-{seed}.jpg"
    write_photo(p, dt.datetime(2024, 5, 1, 10, 0, seed % 60), random.Random(seed), size=(64, 48))
    return p.read_bytes()


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def everything(folder):
    return sorted(str(p.relative_to(folder)) for p in folder.rglob("*") if p.is_file())


def test_a_file_sent_in_two_chunks_lands_whole(home):
    index, data, phone, folder, tmp = home
    b = photo_bytes(tmp)
    r = receive.Receiver(index, data)
    half = len(b) // 2
    assert r.write(phone, sha(b), "DCIM/Camera/IMG_1.jpg", WHEN, 0, len(b), [b[:half]]) == (half, False)
    assert r.write(phone, sha(b), "DCIM/Camera/IMG_1.jpg", WHEN, half, len(b), [b[half:]]) == (len(b), True)
    landed = folder / "DCIM" / "Camera" / "IMG_1.jpg"
    assert landed.read_bytes() == b
    assert landed.stat().st_mtime == WHEN
    assert everything(folder) == ["DCIM/Camera/IMG_1.jpg"]


def test_a_cut_upload_resumes(home):
    index, data, phone, folder, tmp = home
    b = photo_bytes(tmp)

    def cut():
        yield b[:1000]
        raise ConnectionError("the phone went out of range")

    with pytest.raises(ConnectionError):
        receive.Receiver(index, data).write(phone, sha(b), "IMG_1.jpg", WHEN, 0, len(b), cut())
    asked = [{"sha256": sha(b), "fingerprint": "x", "size": len(b), "path": "IMG_1.jpg", "time": WHEN}]
    again = receive.Receiver(index, data)  # (as after a restart)
    assert again.wanted(phone, asked) == [{"sha256": sha(b), "received": 1000}]
    with pytest.raises(receive.Refused) as e:
        again.write(phone, sha(b), "IMG_1.jpg", WHEN, 0, len(b), [b])
    assert (e.value.status, e.value.received) == (409, 1000)
    assert again.write(phone, sha(b), "IMG_1.jpg", WHEN, 1000, len(b), [b[1000:]]) == (len(b), True)
    assert (folder / "IMG_1.jpg").read_bytes() == b


def test_a_damaged_file_is_thrown_away(home):
    index, data, phone, folder, tmp = home
    b = photo_bytes(tmp)
    r = receive.Receiver(index, data)
    with pytest.raises(receive.Refused) as e:
        r.write(phone, sha(b"something else"), "IMG_1.jpg", WHEN, 0, len(b), [b])
    assert e.value.status == 422
    assert everything(folder) == []
    asked = [{"sha256": sha(b"something else"), "fingerprint": "x", "size": len(b), "path": "IMG_1.jpg", "time": 0}]
    assert r.wanted(phone, asked) == [{"sha256": sha(b"something else"), "received": 0}]


@pytest.mark.parametrize(
    "path",
    ["../x.jpg", "../../Pictures/x.jpg", "/etc/x.jpg", "C:\\x.jpg", "a\\..\\b.jpg", ".x.jpg", "a/.hidden/x.jpg",
     "x.jpg.part", "x.jpg.tmp", "~$x.jpg", "a//x.jpg", "./x.jpg", "a/./x.jpg", "x\x00.jpg", "x.txt", "", "x:y.jpg",
     "a" * 256 + ".jpg", "/".join(["a"] * 17) + "/x.jpg", ".receiving/x.jpg"],
)  # fmt: skip
def test_a_path_that_leaves_the_folder_is_refused(home, path):
    index, data, phone, folder, tmp = home
    b = photo_bytes(tmp)
    before = everything(tmp)
    with pytest.raises(receive.Refused) as e:
        receive.Receiver(index, data).write(phone, sha(b), path, WHEN, 0, len(b), [b])
    assert e.value.status == 400
    assert everything(tmp) == before


def test_safe_paths_are_kept():
    assert receive.safe_path("DCIM/Camera/IMG_1.jpg") == "DCIM/Camera/IMG_1.jpg"
    assert receive.safe_path("Zoë 李/VID 2.mp4") == "Zoë 李/VID 2.mp4"


def test_the_same_path_again_does_not_overwrite(home):
    index, data, phone, folder, tmp = home
    r = receive.Receiver(index, data)
    one, two = photo_bytes(tmp, 1), photo_bytes(tmp, 2)
    r.write(phone, sha(one), "IMG_1.jpg", WHEN, 0, len(one), [one])
    r.write(phone, sha(two), "IMG_1.jpg", WHEN, 0, len(two), [two])
    assert (folder / "IMG_1.jpg").read_bytes() == one
    assert (folder / "IMG_1_1.jpg").read_bytes() == two


def test_a_full_disk_is_refused_before_writing(home, monkeypatch):
    index, data, phone, folder, tmp = home
    b = photo_bytes(tmp)
    r = receive.Receiver(index, data)
    r.write(phone, sha(b), "IMG_1.jpg", WHEN, 0, len(b), [b[:100]])
    usage = collections.namedtuple("usage", "total used free")
    monkeypatch.setattr(shutil, "disk_usage", lambda p: usage(2**40, 2**40, receive.RESERVE + 10))
    with pytest.raises(receive.Refused) as e:
        r.write(phone, sha(b), "IMG_1.jpg", WHEN, 100, len(b), [b[100:]])
    assert e.value.status == 507
    asked = [{"sha256": sha(b), "fingerprint": "x", "size": len(b), "path": "IMG_1.jpg", "time": WHEN}]
    assert r.wanted(phone, asked) == [{"sha256": sha(b), "received": 100}]


def test_more_than_was_said_is_refused(home):
    index, data, phone, folder, tmp = home
    b = photo_bytes(tmp)
    with pytest.raises(receive.Refused) as e:
        receive.Receiver(index, data).write(phone, sha(b), "IMG_1.jpg", WHEN, 0, 10, [b])
    assert e.value.status == 400
    assert everything(folder) == [f".receiving/{sha(b)}.part"]
    assert (folder / ".receiving" / f"{sha(b)}.part").stat().st_size == 10


def test_wanted_leaves_out_what_is_known(home):
    index, data, phone, folder, tmp = home
    r = receive.Receiver(index, data)
    seen, in_lib, waiting, new = (photo_bytes(tmp, n) for n in (1, 2, 3, 4))
    with index.tx() as db:
        db.execute(
            "INSERT INTO import_seen (import_id, rel_path, size, mtime, sha256, op_id, seen) "
            "VALUES (?, 'old.jpg', 1, 0, ?, 5, 'now')",
            (phone.import_id, sha(seen)),
        )
    lib_photo = tmp / "Pictures" / "already.jpg"
    lib_photo.write_bytes(in_lib)
    Indexer(index, data / "thumbs").run_pass()
    r.write(phone, sha(waiting), "IMG_3.jpg", WHEN, 0, len(waiting), [waiting])
    asked = [
        {"sha256": sha(b), "fingerprint": quick_hash(p, len(b)) if p else "none", "size": len(b), "path": n,
         "time": WHEN}
        for b, p, n in ((seen, None, "a.jpg"), (in_lib, lib_photo, "b.jpg"), (waiting, None, "c.jpg"),
                        (new, None, "d.jpg"), (new, None, "d.jpg"))
    ]  # fmt: skip
    assert r.wanted(phone, asked) == [{"sha256": sha(new), "received": 0}]


def test_old_part_files_are_cleared(home):
    index, data, phone, folder, tmp = home
    b = photo_bytes(tmp)
    r = receive.Receiver(index, data)
    r.write(phone, sha(b), "IMG_1.jpg", WHEN, 0, len(b), [b[:100]])
    part = folder / ".receiving" / f"{sha(b)}.part"
    old = part.stat().st_mtime - receive.PARTS_KEPT - 1
    os.utime(part, (old, old))
    r.wanted(phone, [])
    assert not part.exists()
