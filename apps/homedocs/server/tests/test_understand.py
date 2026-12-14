# SPDX-License-Identifier: AGPL-3.0-or-later
"""Understanding a question: its parts, and "tell me about" (by a rule at once, or by the model)."""

import json

from fakes import FakeChat

from homedocs_server.understand import Understood, about_by_rule, gathers, may_have_parts, understand

NEVER = lambda: False  # noqa: E731


def test_rule_finds_the_subject():
    assert about_by_rule("Tell me about the Lee family?") == "the Lee family"
    assert about_by_rule("what do my documents say about my car insurance") == "my car insurance"
    assert about_by_rule("Everything about the cabin.") == "the cabin"
    assert about_by_rule("What do I have on the furnace?") == "the furnace"
    assert about_by_rule("What do you know about Sam Lee") == "Sam Lee"
    assert about_by_rule("What's my rent?") is None
    assert about_by_rule("Tell me about") is None


def test_may_have_parts():
    assert may_have_parts("Their names and ages?")
    assert may_have_parts("How many people, and how old?")
    assert may_have_parts("Rent? Late fee?")
    assert not may_have_parts("What's my rent?")


def test_short_question_skips_the_model():
    chat = FakeChat(["{}"])
    assert understand(chat, "What's my rent?", [], NEVER) == Understood(["What's my rent?"], None)
    assert chat.calls == []


def test_tell_me_about_by_rule_skips_the_model():
    chat = FakeChat(["{}"])
    assert understand(chat, "Tell me about the cabin", [], NEVER) == Understood(
        ["Tell me about the cabin"], "the cabin"
    )
    assert chat.calls == []


def test_splits_with_the_model():
    parts = ["How many people are in the Lee family?", "What are their names?", "What are their ages?"]
    chat = FakeChat([json.dumps({"parts": parts, "about": None})])
    got = understand(chat, "How many people are in the Lee family, and their names and ages?", [], NEVER)
    assert got == Understood(parts, None)


def test_the_model_spots_tell_me_about():
    chat = FakeChat(['{"parts": ["What do my documents say about the Lees?"], "about": "the Lees"}'])
    assert understand(chat, "Anything on the Lees, and so on?", [], NEVER).about == "the Lees"


def test_followup_stands_alone():
    chat = FakeChat(['{"parts": ["What are the Lee family\'s ages?"], "about": null}'])
    got = understand(chat, "and their ages?", ["How many people are in the Lee family?"], NEVER)
    assert got.parts == ["What are the Lee family's ages?"]
    assert "How many people are in the Lee family?" in chat.calls[0][1]


def test_understand_survives_bad_json():
    chat = FakeChat(["Sure! parts: names, ages"])
    q = "Their names and ages?"
    assert understand(chat, q, [], NEVER) == Understood([q], None)


def test_understand_extracts_json_from_chatter():
    reply = 'Here you go:\n```json\n{"parts": ["Names?", "Ages?"], "about": null}\n```'
    assert understand(FakeChat([reply]), "Names and ages?", [], NEVER).parts == ["Names?", "Ages?"]


def test_more_than_four_parts_are_cut():
    reply = json.dumps({"parts": [f"Part {i}?" for i in range(7)], "about": None})
    assert len(understand(FakeChat([reply]), "a, b, c, d, e, f and g?", [], NEVER).parts) == 4


def test_empty_or_odd_parts_fall_back_to_the_question():
    for reply in ('{"parts": [], "about": null}', '{"parts": [3, null], "about": 7}', '["x"]'):
        got = understand(FakeChat([reply]), "Names and ages?", [], NEVER)
        assert got == Understood(["Names and ages?"], None)


def test_stopped_falls_back_to_the_question():
    got = understand(FakeChat(['{"parts": ["A?", "B?"], "about": null}']), "A and B?", [], lambda: True)
    assert got == Understood(["A and B?"], None)


def test_asks_for_a_fact():
    from homedocs_server.understand import asks_for_a_fact

    for q in ("If I pay rent on the 9th, how much is the late fee?", "Who holds the mortgage on the cabin?",
              "Is my jewelry covered, and for how much?", "Will my job pay for a desk and chair?",
              "What's the router password?", "What is the deductible?", "Can I keep my insurance?"):  # fmt: skip
        assert asks_for_a_fact(q), q
    for q in ("Anything on the Lees?", "The Lee family", "Info about the cabin, please", "What about Max?"):
        assert not asks_for_a_fact(q), q


def test_gathers_spots_questions_about_several_things():
    for q in (
        "What are the ages of everyone in the Porter family added up?",
        "How many children do the Porters have?",
        "What is the average age of the Porter children?",
        "How much do I pay a year in total for my car, renters and cabin insurance?",
        "What do I pay a month for rent, internet and pet rent together?",
        "Which costs more a year, my renters insurance or my cabin insurance?",
        "Which Porter child is the oldest?",
        "Which of the Porter kids have an allergy?",
        "What do all my insurance policies cost combined?",
    ):
        assert gathers(q), q
    for q in (
        "How much is my monthly rent?",
        "When is Medicare's open enrollment?",
        "What is the password for the main wifi network?",
        "Is there somewhere in the building where I can keep extra stuff?",
        "Tell me more about the lease",
    ):
        assert not gathers(q), q
