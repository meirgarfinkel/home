# SPDX-License-Identifier: AGPL-3.0-or-later
"""The rest of an answer, after the quotes: each part quoted, "tell me about" listed, the written answer
streamed and checked, follow-ups, and a new question stopping it all."""

import json
import threading
import time

import pytest
from fakes import FakeChat, FakeEmbedder, FakeMarker, FakeReranker, FakeSparse

from homedocs_server import config
from homedocs_server.engine import Engine, Turn

CARD = (
    "Lee family emergency card\n\n"
    "Ann Lee was born in 1983. Sam Lee was born in 1981. Jo Lee was born in 2014.\n\n"
    "The Lee family doctor is Dr. Rivera at Elm Street Clinic.\n"
)
SCHOOL = "School enrollment form\n\nStudent: Jo Lee. Grade 6 at Maple School. Allergies: peanuts.\n"
LEASE = "Apartment lease\n\nMonthly rent is $1,850, due on the 1st. A late fee of $75 is charged after the 5th.\n"
WIFI = "Wifi notes\n\nThe router password is on the sticker under the router.\n"


def is_understand(system: str) -> bool:
    return "return JSON only" in system


def chat_replying(understood: dict | None = None, answer: str = "Rent is $1,850.", delay: float = 0.0):
    def reply(system, user):
        if is_understand(system):
            return json.dumps(understood or {"parts": [], "about": None})
        return answer

    return FakeChat(reply, delay)


@pytest.fixture
def folder(tmp_path):
    root = tmp_path / "docs"
    root.mkdir()
    (root / "lee-family-emergency-card.txt").write_text(CARD)
    (root / "school-form.txt").write_text(SCHOOL)
    (root / "lease.txt").write_text(LEASE)
    (root / "wifi.txt").write_text(WIFI)
    return root


def make(tmp_path, folder, chat=None):
    models = {"dense": FakeEmbedder(), "sparse": FakeSparse(), "rerank": FakeReranker(), "marker": FakeMarker()}
    if chat is not None:
        models["chat"] = chat
    e = Engine(tmp_path / "data", [str(folder)], models=models)
    e.index()
    return e


def events(engine, question, history=(), quoted=None):
    if quoted is None:
        quoted = engine.ask(question, list(history)).passage_ids
    return list(engine.more(question, list(history), quoted, lambda: False))


def kinds(evs):
    return [e["type"] for e in evs]


# --- tell me about ----------------------------------------------------------------------------------------


def test_ask_spots_tell_me_about_by_rule(tmp_path, folder):
    e = make(tmp_path, folder)
    a = e.ask("Tell me about the Lee family")
    assert a.status == "about"
    assert a.about.subject == "the Lee family"
    names = [f.result.name for f in a.about.files]
    assert names[0] == "lee-family-emergency-card.txt"
    assert "lease.txt" not in names and "wifi.txt" not in names
    assert all(f.lines for f in a.about.files)
    e.close()


def test_about_lists_each_file_once_with_its_lines(tmp_path, folder):
    e = make(tmp_path, folder)
    files = e.ask("Tell me about Jo Lee").about.files
    assert len({f.result.file_id for f in files}) == len(files)
    line = files[0].lines[0]
    assert "Jo Lee" in line.result.text[line.sentence[0] - line.result.start : line.sentence[1] - line.result.start]
    e.close()


def test_about_nothing_found(tmp_path, folder):
    chat = chat_replying({"parts": ["What do my documents say about the Marsh boat?"], "about": "the Marsh boat"})
    e = make(tmp_path, folder, chat)
    evs = events(e, "Anything on the Marsh boat, and so on?")
    assert kinds(evs) == ["nothing"] and evs[0]["subject"] == "the Marsh boat"
    assert len(chat.calls) == 1  # (only the understanding: no summary of nothing)
    e.close()


def test_the_model_spots_tell_me_about_and_lists_it(tmp_path, folder):
    chat = chat_replying({"parts": ["What about the Lees?"], "about": "the Lee family"}, "Three people: Ann, Sam, Jo.")
    e = make(tmp_path, folder, chat)
    evs = events(e, "Anything on the Lee family, and so on?")
    assert kinds(evs)[0] == "about" and kinds(evs)[-1] == "done"
    assert evs[0]["list"].files[0].result.name == "lee-family-emergency-card.txt"
    system, user = chat.calls[-1]
    assert "Summarise" in system and "Ann Lee was born in 1983" in user
    e.close()


def test_tell_me_about_by_rule_summarises_without_listing_again(tmp_path, folder):
    chat = chat_replying(answer="Three people: Ann, Sam, Jo.")
    e = make(tmp_path, folder, chat)
    evs = events(e, "Tell me about the Lee family")
    assert "about" not in kinds(evs) and kinds(evs)[-1] == "done"
    assert len(chat.calls) == 1 and "Summarise" in chat.calls[0][0]
    e.close()


# --- parts and the written answer -------------------------------------------------------------------------


def test_more_quotes_each_missing_part(tmp_path, folder):
    parts = ["How much is the rent?", "What is the late fee?", "Where is the router password?"]
    chat = chat_replying({"parts": parts, "about": None}, "Rent is $1,850 and the fee is $75.")
    e = make(tmp_path, folder, chat)
    q = "How much is the rent, the late fee, and where's the router password?"
    quoted = e.ask(q).passage_ids
    evs = events(e, q, quoted=quoted)
    got = [ev for ev in evs if ev["type"] == "part"]
    assert got and all(ev["pieces"] for ev in got)
    assert all(ev["pieces"][0].result.chunk_id not in quoted for ev in got)
    assert any("router" in ev["part"] for ev in got)
    assert "Parts:" in chat.calls[-1][1]
    e.close()


def test_more_streams_then_done(tmp_path, folder):
    e = make(tmp_path, folder, chat_replying(answer="Monthly rent is $1,850, due on the 1st."))
    evs = events(e, "How much is the monthly rent?")
    texts = [ev["text"] for ev in evs if ev["type"] == "text"]
    assert len(texts) > 1 and all(len(a) <= len(b) for a, b in zip(texts, texts[1:], strict=False))
    done = evs[-1]
    assert done["type"] == "done" and done["written"].text == "Monthly rent is $1,850, due on the 1st."
    assert done["written"].sentences[0].passage is not None
    e.close()


def test_more_without_quotes_writes_nothing(tmp_path, folder):
    chat = chat_replying()
    e = make(tmp_path, folder, chat)
    evs = list(e.more("What colour is the boat?", [], [], lambda: False))
    assert kinds(evs) == ["done"] and evs[0]["written"] is None
    assert chat.calls == []
    e.close()


def test_a_question_in_parts_reads_the_top_results_besides_the_quotes(tmp_path, folder):
    # (a question needing two files: the quote comes from one; the answer reads the best results too)
    parts = {"parts": ["When was Jo Lee born?", "What grade is Jo in?"], "about": None}
    e = make(tmp_path, folder, chat_replying(parts, answer="Jo Lee was born in 2014 and is in grade 6."))
    question = "When was Jo Lee born, and what grade is Jo in?"
    quoted = e.ask(question).passage_ids[:1]
    evs = list(e.more(question, [], quoted, lambda: False))
    read = {r.name for r in evs[-1]["written"].passages}
    assert {"lee-family-emergency-card.txt", "school-form.txt"} <= read
    assert evs[-1]["written"].passages[0].chunk_id == quoted[0]  # (the quotes first)
    e.close()


def test_a_gathering_question_reads_the_top_results_even_without_quotes(tmp_path, folder):
    e = make(tmp_path, folder, chat_replying(answer="There are three: Ann, Sam and Jo."))
    evs = list(e.more("How many people are in the Lee family?", [], [], lambda: False))
    assert evs[-1]["type"] == "done" and evs[-1]["written"] is not None
    assert "lee-family-emergency-card.txt" in {r.name for r in evs[-1]["written"].passages}
    e.close()


def test_a_gathering_question_is_written_with_the_counting_instructions(tmp_path, folder):
    from homedocs_server.written import GATHER_INSTRUCTIONS

    chat = chat_replying(answer="There are three: Ann, Sam and Jo.")
    e = make(tmp_path, folder, chat)
    list(e.more("How many people are in the Lee family?", [], [], lambda: False))
    assert any(GATHER_INSTRUCTIONS in system for system, *_ in chat.calls)
    e.close()


def test_a_plain_question_reads_the_quotes_only(tmp_path, folder):
    e = make(tmp_path, folder, chat_replying(answer="Monthly rent is $1,850."))
    question = "How much is the monthly rent?"
    quoted = e.ask(question).passage_ids
    evs = list(e.more(question, [], quoted, lambda: False))
    assert [r.chunk_id for r in evs[-1]["written"].passages] == quoted
    e.close()


def test_write_top_0_reads_the_quotes_only(tmp_path, folder, monkeypatch):
    monkeypatch.setattr(config, "WRITE_TOP", 0)
    e = make(tmp_path, folder, chat_replying(answer="Jo Lee was born in 2014."))
    question = "How many people are in the Lee family?"
    quoted = e.ask(question).passage_ids[:1]
    evs = list(e.more(question, [], quoted, lambda: False))
    assert [r.chunk_id for r in evs[-1]["written"].passages] == quoted
    e.close()


def test_more_says_off_without_a_chat_model(tmp_path, folder, monkeypatch):
    monkeypatch.setenv("HOMEDOCS_MODELS", str(tmp_path / "no-models"))
    e = make(tmp_path, folder)
    evs = events(e, "How much is the monthly rent?")
    assert evs == [{"type": "off", "why": "The written answer isn't set up yet."}]
    e.close()


def test_more_says_off_when_the_chat_fails(tmp_path, folder):
    from homedocs_server.chat import ChatOff

    class Broken(FakeChat):
        def stream(self, *a, **k):
            raise ChatOff("The written answer stopped. Ask again to try once more.")
            yield

    e = make(tmp_path, folder, Broken([""]))
    evs = events(e, "How much is the monthly rent?")
    assert evs[-1] == {"type": "off", "why": "The written answer stopped. Ask again to try once more."}
    e.close()


def test_more_stops_when_a_new_question_comes(tmp_path, folder):
    chat = chat_replying(answer=" ".join(["word"] * 200), delay=0.02)
    e = make(tmp_path, folder, chat)
    quoted = e.ask("How much is the monthly rent?").passage_ids
    got = []

    def run():
        got.extend(e.more("How much is the monthly rent?", [], quoted, lambda: False))

    t = threading.Thread(target=run)
    t.start()
    time.sleep(0.2)
    start = time.monotonic()
    e.ask("Where is the router password?")
    assert time.monotonic() - start < 2
    t.join(3)
    assert not t.is_alive()
    assert "done" not in kinds(got)
    e.close()


# --- follow-ups -------------------------------------------------------------------------------------------


def test_history_is_cut_to_three(tmp_path, folder):
    chat = chat_replying({"parts": ["What is the late fee?"], "about": None}, "The fee is $75.")
    e = make(tmp_path, folder, chat)
    history = [Turn(f"Question number {i}?", []) for i in range(5)]
    events(e, "and the fee?", history)
    sent = chat.calls[0][1]
    assert "Question number 4?" in sent and "Question number 2?" in sent and "Question number 1?" not in sent
    e.close()


def test_followup_join_searches_with_the_earlier_question(tmp_path, folder, monkeypatch):
    monkeypatch.setattr(config, "FOLLOWUP", "join")
    e = make(tmp_path, folder)
    a = e.ask("and when is it due?", [Turn("How much is the monthly rent?", [])])
    assert a.pieces and a.pieces[0].result.name == "lease.txt"
    e.close()


def test_followup_keep_adds_the_earlier_passages(tmp_path, folder, monkeypatch):
    monkeypatch.setattr(config, "FOLLOWUP", "keep")
    e = make(tmp_path, folder)
    first = e.ask("How much is the monthly rent?")
    a = e.ask("and the late fee?", [Turn("How much is the monthly rent?", first.passage_ids)])
    assert first.passage_ids[0] in [r.chunk_id for r in a.found.results]
    e.close()


def test_an_empty_history_is_an_ordinary_question(tmp_path, folder):
    e = make(tmp_path, folder)
    assert e.ask("How much is the monthly rent?", []).status == e.ask("How much is the monthly rent?").status
    e.close()


def test_the_models_tell_me_about_is_ignored_for_a_specific_question(tmp_path, folder):
    chat = chat_replying({"parts": ["How much is the late fee?"], "about": "the late fee"}, "The fee is $75.")
    e = make(tmp_path, folder, chat)
    quoted = e.ask("How much is the late fee?").passage_ids
    evs = events(e, "If I pay rent on the 9th, how much is the late fee?", quoted=quoted)
    assert "about" not in kinds(evs) and "nothing" not in kinds(evs)
    assert evs[-1]["type"] == "done" and evs[-1]["written"].text == "The fee is $75."
    e.close()


def test_an_empty_about_list_falls_back_to_the_quotes(tmp_path, folder):
    chat = chat_replying({"parts": ["x"], "about": "the boat"}, "Rent is $1,850.")
    e = make(tmp_path, folder, chat)
    quoted = e.ask("How much is the monthly rent?").passage_ids
    evs = list(e.more("Anything on the rent, the boat and so on?", [], quoted, lambda: False))
    assert "nothing" not in kinds(evs)
    assert evs[-1]["type"] == "done" and evs[-1]["written"].text == "Rent is $1,850."
    e.close()
