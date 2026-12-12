# SPDX-License-Identifier: AGPL-3.0-or-later
"""The answer's API: /api/ask with a conversation and a "tell me about" list; /api/more streaming the rest."""

import json

import pytest
from fastapi.testclient import TestClient
from test_more import chat_replying, make

from homedocs_server.api import create_app

folder = pytest.fixture(__import__("test_more").folder.__wrapped__)


def client(tmp_path, folder, chat=None):
    engine = make(tmp_path, folder, chat)
    return engine, TestClient(create_app(engine))


def read_events(resp) -> list[dict]:
    out = []
    for block in resp.text.split("\n\n"):
        if block.startswith("data: "):
            out.append(json.loads(block[len("data: ") :]))
    return out


def test_ask_returns_about_and_passage_ids(tmp_path, folder):
    engine, c = client(tmp_path, folder)
    got = c.post("/api/ask", json={"question": "Tell me about the Lee family"}).json()
    assert got["status"] == "about"
    assert got["about"]["subject"] == "the Lee family"
    first = got["about"]["files"][0]
    assert first["file"] == "lee-family-emergency-card.txt" and first["file_id"]
    assert first["lines"][0]["sentence"] and first["lines"][0]["passage_id"]
    assert got["passage_ids"]
    plain = c.post("/api/ask", json={"question": "How much is the monthly rent?"}).json()
    assert plain["about"] is None and plain["pieces"][0]["passage_id"] in plain["passage_ids"]
    engine.close()


def test_ask_takes_the_conversation(tmp_path, folder):
    engine, c = client(tmp_path, folder)
    body = {"question": "and when is it due?", "history": [{"question": "How much is the monthly rent?"}]}
    got = c.post("/api/ask", json=body).json()
    assert got["pieces"][0]["file"] == "lease.txt"
    engine.close()


def test_more_streams_events(tmp_path, folder):
    parts = ["How much is the rent?", "Where is the router password?"]
    engine, c = client(tmp_path, folder, chat_replying({"parts": parts, "about": None}, "Rent is $1,850."))
    q = "How much is the rent, and where's the router password?"
    quoted = c.post("/api/ask", json={"question": q}).json()["passage_ids"]
    with c.stream("POST", "/api/more", json={"question": q, "quoted": quoted}) as resp:
        assert resp.headers["content-type"].startswith("text/event-stream")
        resp.read()
        evs = read_events(resp)
    kinds = [e["type"] for e in evs]
    assert "part" in kinds and kinds.index("part") < kinds.index("text") and kinds[-1] == "done"
    part = next(e for e in evs if e["type"] == "part")
    assert part["part"] and part["pieces"][0]["sentence"] and part["pieces"][0]["passage_id"]
    done = evs[-1]
    assert done["text"] == "Rent is $1,850."
    s = done["sentences"][0]
    assert s["start"] == 0 and s["end"] == len(done["text"]) and s["checked"] and s["backed"] and s["passage_id"]
    assert done["seconds"] >= 0 and done["first_word"] is not None
    engine.close()


def test_more_sends_the_about_list_and_nothing(tmp_path, folder):
    chat = chat_replying({"parts": ["x"], "about": "the Lee family"}, "Ann, Sam and Jo.")
    engine, c = client(tmp_path, folder, chat)
    evs = read_events(c.post("/api/more", json={"question": "Anything on the Lees, and so on?", "quoted": []}))
    assert evs[0]["type"] == "about" and evs[0]["list"]["files"][0]["lines"]
    engine.close()
    chat = chat_replying({"parts": ["x"], "about": "the Marsh boat"})
    engine, c = client(tmp_path / "2", folder, chat)
    evs = read_events(c.post("/api/more", json={"question": "Anything on the Marsh boat, and so on?", "quoted": []}))
    assert evs == [{"type": "nothing", "subject": "the Marsh boat"}]
    engine.close()


def test_more_off_without_chat(tmp_path, folder, monkeypatch):
    monkeypatch.setenv("HOMEDOCS_MODELS", str(tmp_path / "none"))
    engine, c = client(tmp_path, folder)
    evs = read_events(c.post("/api/more", json={"question": "How much is the monthly rent?", "quoted": [1]}))
    assert evs == [{"type": "off", "why": "The written answer isn't set up yet."}]
    engine.close()


def test_history_too_long_is_refused(tmp_path, folder):
    engine, c = client(tmp_path, folder)
    turns = [{"question": "q?"}] * 21
    assert c.post("/api/ask", json={"question": "q?", "history": turns}).status_code == 422
    assert c.post("/api/more", json={"question": "q" * 2001, "quoted": []}).status_code == 422
    assert c.post("/api/more", json={"question": "q?", "quoted": list(range(201))}).status_code == 422
    engine.close()
