"""Indexing: files found, read, split and saved; unchanged ones skipped, changed ones read again, moved ones
keeping their passages, deleted ones dropped; unreachable folders kept as offline; stopping and crashing
partway losing nothing."""

import os
import sqlite3
import time

import pytest
from samples import make_docx, make_pdf, para

from homedocs_server import indexer, store
from homedocs_server.db import Library
from homedocs_server.indexer import Stopped


@pytest.fixture
def lib(tmp_path):
    lib = Library(tmp_path / "data")
    yield lib
    lib.close()


@pytest.fixture
def docs(tmp_path):
    """A folder being searched, with a file of each kind."""
    root = tmp_path / "docs"
    (root / "insurance").mkdir(parents=True)
    make_pdf(root / "insurance" / "Car insurance.pdf", ["The deductible is five hundred dollars per claim."])
    make_docx(root / "lease.docx", para("Rent is due on the first of the month."))
    (root / "notes.md").write_text("# Wifi\n\nThe password is on the router.\n", encoding="utf-8")
    (root / "todo.txt").write_text("Renew the passport before June.\n", encoding="utf-8")
    return root


@pytest.fixture
def db(lib):
    return lib.db


@pytest.fixture
def index_pass(lib, docs):
    """A pass over the docs folder (left: what's left out)."""

    def run(left=(), **kw):
        return indexer.index_pass(lib, [str(docs)], list(left), **kw)

    return run


def found(db, words):
    return sorted({os.path.basename(r["path"]) for r in _search(db, words)})


def _search(db, words):
    return db.execute(
        "SELECT f.path FROM files f JOIN chunks c ON c.file_id = f.id WHERE c.id IN "
        f"({','.join(str(r['id']) for r in store.keyword_search(db, words)) or 'NULL'})"
    ).fetchall()


def statuses(db):
    return {os.path.basename(r["path"]): r["status"] for r in db.execute("SELECT path, status FROM files")}


def index_is_sound(db):
    with db:  # (an INSERT, for sqlite3: committed, so it doesn't hold the write lock)
        db.execute("INSERT INTO chunks_fts(chunks_fts, rank) VALUES ('integrity-check', 1)")  # raises if not
    return True


def touch(path, later=10):
    st = os.stat(path)
    os.utime(path, (st.st_atime, st.st_mtime + later))


def test_every_kind_of_file_is_read_and_searchable(docs, db, index_pass):
    info = index_pass()
    assert info["read"] == 4 and info["failed"] == 0
    assert set(statuses(db).values()) == {"indexed"}
    assert found(db, "deductible") == ["Car insurance.pdf"]
    assert found(db, "rent") == ["lease.docx"]
    assert found(db, "router password") == ["notes.md"]
    assert found(db, "car") == ["Car insurance.pdf"]  # the file name is searched too
    assert found(db, "renewing") == ["todo.txt"]  # (words match their other forms: renew, renewing)
    assert index_is_sound(db)


def test_hidden_unsupported_and_lock_files_are_left_alone(docs, db, index_pass):
    (docs / ".secret.txt").write_text("hidden file")
    (docs / ".git").mkdir()
    (docs / ".git" / "readme.md").write_text("hidden folder")
    (docs / "photo.jpg").write_bytes(b"\xff\xd8")
    (docs / "~$lease.docx").write_bytes(b"Word's lock file")
    index_pass()
    assert sorted(statuses(db)) == ["Car insurance.pdf", "lease.docx", "notes.md", "todo.txt"]


def test_unchanged_files_are_not_read_again(docs, db, index_pass, monkeypatch):
    index_pass()
    read = []
    real = indexer.parsers.read
    monkeypatch.setattr(indexer.parsers, "read", lambda p: read.append(p) or real(p))
    assert index_pass()["read"] == 0 and read == []
    touch(docs / "todo.txt")  # touched, same contents: still not read
    assert index_pass()["read"] == 0 and read == []


def test_a_changed_file_is_read_again(docs, db, index_pass):
    index_pass()
    (docs / "todo.txt").write_text("Book the dentist.\n")
    touch(docs / "todo.txt")
    assert index_pass()["read"] == 1
    assert found(db, "passport") == [] and found(db, "dentist") == ["todo.txt"]
    assert index_is_sound(db)


def test_a_moved_file_keeps_its_passages(docs, db, index_pass, monkeypatch):
    index_pass()
    before = db.execute("SELECT id FROM chunks ORDER BY id").fetchall()
    (docs / "archive").mkdir()
    os.rename(docs / "lease.docx", docs / "archive" / "flat lease.docx")
    monkeypatch.setattr(indexer.parsers, "read", lambda p: pytest.fail("read again"))
    info = index_pass()
    assert info["moved"] == 1 and info["read"] == 0 and info["removed"] == 0
    assert db.execute("SELECT id FROM chunks ORDER BY id").fetchall() == before
    assert found(db, "flat") == ["flat lease.docx"]  # found by its new name
    assert index_is_sound(db)


def test_a_deleted_file_is_dropped_with_its_passages(docs, db, index_pass):
    index_pass()
    os.remove(docs / "notes.md")
    assert index_pass()["removed"] == 1
    assert "notes.md" not in statuses(db) and found(db, "router") == []
    assert db.execute("SELECT COUNT(*) FROM chunks WHERE file_id NOT IN (SELECT id FROM files)").fetchone()[0] == 0
    assert index_is_sound(db)


def test_a_folder_out_of_reach_is_kept_as_offline(docs, db, index_pass, tmp_path):
    index_pass()
    away = tmp_path / "unplugged"
    os.rename(docs, away)
    assert index_pass()["offline"] == 4
    assert db.execute("SELECT COUNT(*) FROM files WHERE offline = 1").fetchone()[0] == 4
    assert found(db, "deductible") == ["Car insurance.pdf"]  # still searchable
    docs.mkdir()  # an empty mount point, as an unplugged drive leaves: still offline, nothing deleted
    assert index_pass()["offline"] == 4 and len(statuses(db)) == 4
    docs.rmdir()
    os.rename(away, docs)
    index_pass()
    assert db.execute("SELECT COUNT(*) FROM files WHERE offline = 1").fetchone()[0] == 0


def test_a_file_that_cant_be_read_says_why_and_waits_until_it_changes(docs, db, index_pass, monkeypatch):
    make_pdf(docs / "scan.pdf", [""])
    (docs / "broken.docx").write_bytes(b"PK broken")
    info = index_pass()
    assert info["failed"] == 2
    errors = dict(db.execute("SELECT name, error FROM files WHERE status = 'failed'").fetchall())
    assert "scanned image" in errors["scan.pdf"] and "damaged" in errors["broken.docx"]
    touch(docs / "scan.pdf")  # touched only: still failed, not tried again
    monkeypatch.setattr(indexer.parsers, "read", lambda p: pytest.fail("tried again"))
    index_pass()
    assert statuses(db)["scan.pdf"] == "failed"


def test_a_file_too_big_is_skipped(docs, db, index_pass, monkeypatch):
    monkeypatch.setattr(indexer, "MAX_FILE_MB", 40 / (1024 * 1024))  # 40 bytes
    index_pass()
    assert statuses(db)["Car insurance.pdf"] == "skipped"
    assert "wasn't read" in db.execute("SELECT error FROM files WHERE status = 'skipped'").fetchone()[0]


def test_stopping_partway_carries_on_next_time(docs, db, index_pass):
    seen = []
    with pytest.raises(Stopped):
        index_pass(should_stop=lambda: len(seen) > 2, report=lambda **i: seen.append(i))
    assert "pending" in statuses(db).values()
    assert index_pass()["read"] >= 1
    assert set(statuses(db).values()) == {"indexed"}


def test_a_crash_while_saving_leaves_the_file_as_it_was(docs, db, index_pass, monkeypatch):
    index_pass()
    (docs / "todo.txt").write_text("Book the dentist.\n")
    touch(docs / "todo.txt")
    real = store.save_passages

    def crash(db, file_id, parts):
        real(db, file_id, parts)
        raise sqlite3.OperationalError("disk I/O error")

    monkeypatch.setattr(store, "save_passages", crash)
    with pytest.raises(sqlite3.OperationalError):
        index_pass()
    assert found(db, "passport") == ["todo.txt"] and found(db, "dentist") == []  # the old passages, whole
    assert statuses(db)["todo.txt"] == "pending" and index_is_sound(db)
    monkeypatch.setattr(store, "save_passages", real)
    index_pass()
    assert found(db, "dentist") == ["todo.txt"]


def test_newest_files_are_read_first(docs, db, index_pass):
    for i, name in enumerate(["todo.txt", "notes.md", "lease.docx"]):
        os.utime(docs / name, (time.time(), time.time() + 100 * (i + 1)))
    order = []
    index_pass(report=lambda **i: i.get("file") and order.append(os.path.basename(i["file"])))
    assert order[:3] == ["lease.docx", "notes.md", "todo.txt"]


def test_a_folder_no_longer_searched_drops_its_files(docs, db, lib):
    indexer.index_pass(lib, [str(docs)], [])
    assert indexer.index_pass(lib, [], [])["removed"] == 4
    assert statuses(db) == {} and db.execute("SELECT COUNT(*) FROM chunks").fetchone()[0] == 0
    assert index_is_sound(db)
    assert docs.joinpath("todo.txt").exists()  # nothing on disk touched


def test_left_out_places_arent_read(docs, db, index_pass):
    index_pass()
    assert index_pass(left=[str(docs / "insurance"), str(docs / "todo.txt")])["removed"] == 2
    assert sorted(statuses(db)) == ["lease.docx", "notes.md"] and found(db, "deductible") == []
    index_pass()
    assert found(db, "deductible") == ["Car insurance.pdf"]


def test_a_password_or_an_empty_pdf_fails_and_the_rest_is_read(docs, db, index_pass):
    make_pdf(docs / "aaa-empty.pdf", [""])
    (docs / "aaa-locked.pdf").write_bytes(locked_pdf())
    info = index_pass()
    assert info["failed"] == 2 and info["read"] == 4
    errors = dict(db.execute("SELECT name, error FROM files WHERE status = 'failed'").fetchall())
    assert errors["aaa-empty.pdf"] and errors["aaa-locked.pdf"]
    assert found(db, "deductible") == ["Car insurance.pdf"]


def test_only_one_pass_at_a_time(docs, lib, index_pass):
    held = indexer.IndexLock(lib.data_dir)
    assert held.acquire()
    try:
        assert index_pass() == {"elsewhere": True}
    finally:
        held.release()
    assert index_pass()["read"] == 4


def locked_pdf() -> bytes:
    """A one-page PDF that needs a password (made once with pikepdf; the user password is "secret")."""
    import base64

    return base64.b64decode(LOCKED_PDF)


LOCKED_PDF = (
    "JVBERi0xLjYKJb/3ov4KMSAwIG9iago8PCAvUGFnZXMgMiAwIFIgL1R5cGUgL0NhdGFsb2cgPj4KZW5kb2JqCjIgMCBvYmoKPDwg"
    "L0NvdW50IDEgL0tpZHMgWyAzIDAgUiBdIC9UeXBlIC9QYWdlcyA+PgplbmRvYmoKMyAwIG9iago8PCAvQ29udGVudHMgNCAwIFIg"
    "L01lZGlhQm94IFsgMCAwIDEwMCAxMDAgXSAvUGFyZW50IDIgMCBSIC9SZXNvdXJjZXMgPDwgPj4gL1R5cGUgL1BhZ2UgPj4KZW5k"
    "b2JqCjQgMCBvYmoKPDwgL0xlbmd0aCAzMiAvRmlsdGVyIC9GbGF0ZURlY29kZSA+PgpzdHJlYW0KyP/msGjeN5WS88SdFyL1R0wE"
    "DnmakIoYyxJu27xwZokKZW5kc3RyZWFtCmVuZG9iago1IDAgb2JqCjw8IC9DRiA8PCAvU3RkQ0YgPDwgL0F1dGhFdmVudCAvRG9j"
    "T3BlbiAvQ0ZNIC9BRVNWMiAvTGVuZ3RoIDE2ID4+ID4+IC9GaWx0ZXIgL1N0YW5kYXJkIC9MZW5ndGggMTI4IC9PIDwyYzYyZDYy"
    "NWFiMjM3MTU1MWU3ZDdlODYxMTg3NmQ3OTZlZGRlZDczMTQ5ODliNTdiYzFjZjU1YzA1YzFmMjc5PiAvT0UgPD4gL1AgLTEwMjgg"
    "L1IgNCAvU3RtRiAvU3RkQ0YgL1N0ckYgL1N0ZENGIC9VIDw1MjdkY2MwZjE5YjRhMWY1ZGI4OWU0MjcwMDkwNjcwNTAwMjE0NDY5"
    "OTBiOWU0MTE0MDcxYTRkOTEwNDk4NGMxPiAvVUUgPD4gL1YgNCA+PgplbmRvYmoKeHJlZgowIDYKMDAwMDAwMDAwMCA2NTUzNSBm"
    "IAowMDAwMDAwMDE1IDAwMDAwIG4gCjAwMDAwMDAwNjQgMDAwMDAgbiAKMDAwMDAwMDEyMyAwMDAwMCBuIAowMDAwMDAwMjI5IDAw"
    "MDAwIG4gCjAwMDAwMDAzMzIgMDAwMDAgbiAKdHJhaWxlciA8PCAvUm9vdCAxIDAgUiAvU2l6ZSA2IC9JRCBbPDkwNzNlZDZiNGIz"
    "ODY4OTg2MGVmNmQyYWQ5MTVkMjQxPjw5MDczZWQ2YjRiMzg2ODk4NjBlZjZkMmFkOTE1ZDI0MT5dIC9FbmNyeXB0IDUgMCBSID4+"
    "CnN0YXJ0eHJlZgo2NDgKJSVFT0YK"
)


# --- vectors and expanded words ----------------------------------------------------------------------


def test_every_passage_gets_a_vector_and_copies_are_embedded_once(docs, db, lib, index_pass):
    import shutil

    from fakes import FakeEmbedder

    (docs / "backup").mkdir()
    shutil.copy(docs / "todo.txt", docs / "backup" / "todo.txt")  # the same name and text: one run, one vector
    index_pass()
    e = FakeEmbedder()
    done = indexer.dense_pass(lib, e)
    passages = db.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
    assert done == passages
    assert db.execute("SELECT COUNT(*) FROM dense WHERE model = ?", (e.key,)).fetchone()[0] == passages
    assert e.calls == passages - 1
    a, b = (
        r[0]
        for r in db.execute(
            "SELECT d.vec FROM dense d JOIN chunks c ON c.id = d.chunk_id JOIN files f ON f.id = c.file_id "
            "WHERE f.name = 'todo.txt'"
        )
    )
    assert a == b
    assert indexer.dense_pass(lib, e) == 0  # nothing left to do


def test_copies_differing_only_in_file_name_are_embedded_apart(docs, db, lib, index_pass):
    """The model reads the file name with the passage, so two names are two texts."""
    import shutil

    from fakes import FakeEmbedder

    shutil.copy(docs / "todo.txt", docs / "errands.txt")
    index_pass()
    e = FakeEmbedder()
    indexer.dense_pass(lib, e)
    assert e.calls == db.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]


def test_every_passage_gets_its_expanded_words(docs, db, lib, index_pass):
    from fakes import FakeSparse

    index_pass()
    s = FakeSparse()
    assert indexer.sparse_pass(lib, s) == db.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
    assert indexer.sparse_pass(lib, s) == 0


def test_two_models_vectors_sit_side_by_side(docs, db, lib, index_pass):
    from fakes import FakeEmbedder

    index_pass()
    a, b = FakeEmbedder(), FakeEmbedder()
    b.key = "another"
    indexer.dense_pass(lib, a)
    indexer.dense_pass(lib, b)
    assert db.execute("SELECT COUNT(DISTINCT model) FROM dense").fetchone()[0] == 2


def test_dense_index_int8_finds_the_same_as_float32(tmp_path):
    import numpy as np

    rng = np.random.default_rng(1)
    vecs = rng.normal(size=(200, 64)).astype(np.float32)
    vecs /= np.linalg.norm(vecs, axis=1, keepdims=True)
    ids = list(range(1, 201))
    full, small = store.DenseIndex(64, int8=False), store.DenseIndex(64, int8=True)
    full.append(ids, vecs)
    small.append(ids, vecs)
    for q in vecs[:20]:
        a, b = full.search(q, 5), small.search(q, 5)
        assert a[0][0] == b[0][0]  # the same best match
        scores = dict(b)
        assert all(abs(score - scores.get(i, score)) < 0.01 for i, score in a)  # ties may swap; scores barely move


def test_the_sparse_index_finds_wages_for_income(docs, db, lib, index_pass):
    from fakes import FakeSparse, word_id

    (docs / "w2.txt").write_text("Box 1. Wages, tips, other compensation: 41,250.\n")
    index_pass()
    s = FakeSparse()
    indexer.sparse_pass(lib, s)
    idx = store.SparseIndex.load(db, s.key)
    (best, score), *_ = idx.search({word_id("income"): 1.0}, 3)
    name = db.execute("SELECT f.name FROM chunks c JOIN files f ON f.id = c.file_id WHERE c.id = ?", (best,))
    assert name.fetchone()[0] == "w2.txt" and score > 0


def test_loading_the_dense_index_holds_little_more_than_the_index(tmp_path):
    import sqlite3
    import tracemalloc

    import numpy as np

    db = sqlite3.connect(tmp_path / "d.db")
    db.execute("CREATE TABLE dense (chunk_id INTEGER, model TEXT, vec BLOB)")
    rng = np.random.default_rng(2)
    db.executemany(
        "INSERT INTO dense VALUES (?, 'm', ?)",
        ((i, rng.normal(size=256).astype(np.float32).tobytes()) for i in range(20000)),
    )
    tracemalloc.start()
    index = store.DenseIndex.load(db, "m", 256)
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    size = index.rows.nbytes + index.ids.nbytes
    assert len(index) == 20000 and peak < 1.3 * size  # (at 620,000 passages a copy or two is gigabytes)
    assert (
        index.search(
            np.frombuffer(db.execute("SELECT vec FROM dense WHERE chunk_id = 7").fetchone()[0], np.float32), 1
        )[0][0]
        == 7
    )


def test_a_file_moved_over_another_replaces_it(docs, db, index_pass):
    (docs / "draft.txt").write_text("The draft says the fence is cedar.\n")
    (docs / "final.txt").write_text("The final says the fence is pine.\n")
    index_pass()
    os.replace(docs / "draft.txt", docs / "final.txt")  # saved over: final.txt now holds the draft
    index_pass()
    index_pass()  # (and every pass after keeps working)
    assert found(db, "cedar") == ["final.txt"] and found(db, "pine") == []
    assert index_is_sound(db)
