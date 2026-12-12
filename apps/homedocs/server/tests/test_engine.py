# SPDX-License-Identifier: AGPL-3.0-or-later
"""The engine: a folder indexed and a question answered with quotes, through Python and through the one
route; keyword-only when no model is there; two questions at once."""

import threading

import pytest
from fakes import FakeEmbedder, FakeMarker, FakeReranker, FakeSparse
from fastapi.testclient import TestClient

from homedocs_server.api import create_app
from homedocs_server.engine import Engine

LEASE = "Apartment lease\n\nThe lease starts on June 1. Monthly rent is $1,850, due on the 1st. Pets need approval.\n"


@pytest.fixture
def folder(tmp_path):
    root = tmp_path / "docs"
    root.mkdir()
    (root / "lease.txt").write_text(LEASE)
    (root / "wifi.md").write_text("# Wifi\n\nThe router password is on the sticker.\n")
    return root


def fakes():
    return {"dense": FakeEmbedder(), "sparse": FakeSparse(), "rerank": FakeReranker(), "marker": FakeMarker()}


@pytest.fixture
def engine(tmp_path, folder):
    e = Engine(tmp_path / "data", [str(folder)], models=fakes())
    e.index()
    yield e
    e.close()


def test_a_question_is_answered_with_a_quote_from_the_file(engine, folder):
    a = engine.ask("How much is my monthly rent?")
    assert a.status in ("answered", "maybe")  # (the fake marker's sureness is the share of words it shares)
    p = a.pieces[0]
    text = (folder / "lease.txt").read_text()
    assert "$1,850" in text[p.phrase[0] : p.phrase[1]]
    assert {"keyword", "dense", "sparse", "rerank", "mark", "total"} <= set(a.timings)


def test_the_route_answers_the_same(engine, folder):
    client = TestClient(create_app(engine))
    body = client.post("/api/ask", json={"question": "How much is my monthly rent?"}).json()
    assert body["status"] in ("answered", "maybe")
    (piece, *_) = body["pieces"]
    text = (folder / "lease.txt").read_text()
    s, e = piece["phrase_at"]
    assert piece["phrase"] == text[s:e] and "$1,850" in piece["phrase"]
    s, e = piece["sentence_at"]
    assert piece["sentence"] == text[s:e] and piece["phrase"] in piece["sentence"]
    assert piece["file"] == "lease.txt" and piece["passage"] in text
    assert body["closest"] == [] and "total" in body["timings"]


def test_the_route_says_when_documents_dont_say(engine):
    client = TestClient(create_app(engine))
    body = client.post("/api/ask", json={"question": "zebra quantum?"}).json()
    assert body["status"] in {"not_found", "empty"} and body["pieces"] == []


def test_without_models_it_answers_from_keywords(tmp_path, folder, monkeypatch):
    monkeypatch.setenv("HOMEDOCS_MODELS", str(tmp_path / "no-models"))
    e = Engine(tmp_path / "data", [str(folder)])
    e.index()
    a = e.ask("router password")
    assert a.status == "answered" and a.pieces[0].result.name == "wifi.md"
    e.close()


def test_two_questions_at_once(engine):
    out = []
    threads = [
        threading.Thread(target=lambda q=q: out.append(engine.ask(q).status))
        for q in ["monthly rent?", "router password?"]
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert out == ["answered", "answered"]


def test_an_empty_question_is_refused(engine):
    client = TestClient(create_app(engine))
    assert client.post("/api/ask", json={"question": "  "}).status_code == 422


def test_the_api_gives_each_quotes_context_and_sureness(engine, folder):
    from fastapi.testclient import TestClient

    from homedocs_server.api import create_app

    body = TestClient(create_app(engine)).post("/api/ask", json={"question": "How much is the monthly rent?"}).json()
    p = body["pieces"][0]
    assert p["sentence"] in p["context"] and isinstance(p["sure"], bool) and len(p["context_at"]) == 2


def test_indexing_runs_one_at_a_time_and_leaves_vectors_to_whoever_holds_the_library(engine, monkeypatch):
    import threading

    from homedocs_server import indexer

    inside, most = [0], [0]
    real = indexer.index_pass

    def counting(*a, **k):
        inside[0] += 1
        most[0] = max(most[0], inside[0])
        try:
            return real(*a, **k)
        finally:
            inside[0] -= 1

    monkeypatch.setattr(indexer, "index_pass", counting)
    runs = [threading.Thread(target=engine.index) for _ in range(4)]
    for t in runs:
        t.start()
    for t in runs:
        t.join()
    assert most[0] == 1
    monkeypatch.setattr(indexer, "index_pass", lambda *a, **k: {"elsewhere": True})
    monkeypatch.setattr(indexer, "dense_pass", lambda *a, **k: pytest.fail("vectors made while another holds it"))
    assert engine.index() == {"elsewhere": True}


def test_first_run_downloads_the_chat_model(tmp_path, folder):
    from homedocs_server import config

    e = Engine(tmp_path / "data2", [str(folder)], models=fakes())
    try:
        assert config.CHOSEN["chat"] in {s.key for s in e.chosen_specs()}
        assert any(s.role == "chat" for s in e.chosen_specs())
    finally:
        e.close()
