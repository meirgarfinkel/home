# SPDX-License-Identifier: AGPL-3.0-or-later
"""Adding documents: saved once, never overwritten, unsupported and oversize files refused."""

from homedocs_server.upload import store


def test_saves_a_document(tmp_path):
    r = store(tmp_path / "Added documents", "Ann Lee notes.txt", [b"hello ", b"world"], known=set())
    assert r == {"name": "Ann Lee notes.txt", "status": "saved", "why": None}
    assert (tmp_path / "Added documents" / "Ann Lee notes.txt").read_bytes() == b"hello world"


def test_same_bytes_twice_is_already_here(tmp_path):
    added = tmp_path / "Added documents"
    store(added, "a.txt", [b"same"], known=set())
    again = store(added, "b.txt", [b"same"], known=set())
    assert again["status"] == "already_here"
    assert sorted(p.name for p in added.iterdir()) == ["a.txt"]


def test_known_library_hash_is_already_here(tmp_path):
    import hashlib

    known = {hashlib.sha256(b"indexed").hexdigest()}
    assert store(tmp_path, "x.md", [b"indexed"], known)["status"] == "already_here"


def test_a_taken_name_gets_a_number_and_nothing_is_overwritten(tmp_path):
    added = tmp_path / "Added documents"
    store(added, "lease.txt", [b"first"], known=set())
    r = store(added, "lease.txt", [b"second"], known=set())
    assert r["name"] == "lease (2).txt"
    assert (added / "lease.txt").read_bytes() == b"first"


def test_unsupported_kind_is_refused(tmp_path):
    r = store(tmp_path, "setup.exe", [b"MZ"], known=set())
    assert r["status"] == "unsupported" and not any(tmp_path.iterdir())


def test_too_large_is_dropped(tmp_path):
    added = tmp_path / "Added documents"
    r = store(added, "big.txt", [b"x" * 10, b"x" * 10], known=set(), max_bytes=15)
    assert r["status"] == "too_large"
    assert not added.exists() or not any(added.iterdir())
