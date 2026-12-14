# SPDX-License-Identifier: AGPL-3.0-or-later
"""The written answer: what the model is given, the answer streaming in, the app's arithmetic, and what backs
each sentence (0.13's tests, ported, and the new prompt's parts, history and summaries)."""

import threading

import numpy as np
from fakes import FakeChat, FakeEmbedder

from homedocs_server import config, written
from homedocs_server.search import Result
from homedocs_server.written import (
    GATHER_INSTRUCTIONS,
    NOT_FOUND,
    find_sources,
    fix_sums,
    pick,
    prompt,
    sentences,
    tidy,
    words,
    write,
)

LATE = "Rent paid after the 5th is late, and a late fee of $75 is charged. Rent is $1,850."
LEASE = (
    "Monthly rent is $1,850, due on the first day of each month. Rent paid after the 5th is late, and a late "
    "fee of $75 is charged, plus $10 for each additional day."
)
DISHWASHER = "- **Normal**: everyday loads, about 2 hours 10 minutes.\n- **Quick**: lightly soiled dishes, 45 minutes."
CAR = "The collision deductible is $500 per claim. The comprehensive deductible is $250 per claim."


def passage(text, name="file.md", cid=1, heading="Rent > Late fees"):
    return Result(cid, cid, f"/docs/{name}", name, text, 0, len(text), None, None, heading, False, 0.0, 1.0)


# --- the prompt -------------------------------------------------------------------------------------------


def test_the_prompt_numbers_the_passages_and_keeps_the_instructions_apart():
    rs = [passage(f"Passage number {i}.", f"file{i}.md", i) for i in range(1, 4)]
    system, user = prompt("How late is late?", rs)
    assert NOT_FOUND in system and "Passage number" not in system and "How late" not in system
    assert "[1] file1.md — Rent > Late fees\nPassage number 1." in user and "[3] file3.md" in user
    assert user.rstrip().endswith("Question: How late is late?")


def test_prompt_lists_the_parts():
    _, user = prompt("How many and how old?", [passage(LATE)], parts=["How many people?", "How old are they?"])
    assert "1. How many people?\n2. How old are they?" in user


def test_a_question_about_several_things_gets_the_counting_instructions():
    system, _ = prompt("How many children do the Porters have?", [passage(LATE)], gather=True)
    assert GATHER_INSTRUCTIONS in system
    plain, _ = prompt("How much is the rent?", [passage(LATE)])
    assert GATHER_INSTRUCTIONS not in plain


def test_one_part_is_just_the_question():
    _, user = prompt("Rent?", [passage(LATE)], parts=["Rent?"])
    assert "1. Rent?" not in user


def test_prompt_gives_the_earlier_questions():
    _, user = prompt("And their ages?", [passage(LATE)], history=["Who lives at 12 Elm St?"])
    assert "Earlier questions in this conversation:\n- Who lives at 12 Elm St?" in user


def test_prompt_summary_names_the_subject():
    system, user = prompt("Tell me about the Lee family", [passage(LATE)], summary=True)
    assert "Summarise" in system
    assert "Tell me about the Lee family" in user


def test_the_model_reads_the_best_passages_that_fit_in_its_budget():
    budget = config.ANSWER_CHARS
    big, mid, small = "x" * (budget - 100), "y" * 300, "z" * 50
    rs = [passage(big, cid=1), passage(mid, cid=2), passage(small, cid=3), passage(small, cid=4)]
    assert [r.chunk_id for r in pick(rs, budget)] == [1, 3, 4]  # (2 doesn't fit after 1; the short ones do)
    assert pick([], budget) == []


def test_a_very_long_passage_is_still_read_but_cut():
    rs = [passage("word " * 2000, cid=1), passage("short", cid=2)]
    assert [r.chunk_id for r in pick(rs, config.ANSWER_CHARS)] == [1]
    _, user = prompt("q", rs)
    assert len(user) < config.ANSWER_CHARS + 300


# --- tidying and sums -------------------------------------------------------------------------------------


def test_tidy():
    assert tidy("  The fee is $75.  ") == "The fee is $75."
    assert tidy("<think>hmm</think>The fee is **$75**.") == "The fee is $75."
    assert tidy("Not in your files.") == tidy("**Not in your files.**") == NOT_FOUND
    rent = "Not in your files. The passages talk about rent."
    assert tidy(rent) == rent
    assert tidy("Not in your files: the passages cover rent.") == "Not in your files. The passages cover rent."
    assert tidy("Guests may stay 14 nights. Not in your files.") == "Guests may stay 14 nights."
    doubted = "Your space is 14.\n\nNot in your files. The passages don't give the space's number."
    assert tidy(doubted) == "Your space is 14."
    for own in (
        "The car's license plate number is not provided in the passages.",
        "The passages don't mention a license plate.",
        "The provided passages do not state how much you paid for it.",
        "Open enrollment is not mentioned in the provided files.",
        "The documents don't contain your AGI.",
    ):
        assert tidy(own) == f"{NOT_FOUND} {own}"
    partial = "Rent is $1,850. The due date is not mentioned in the passages."
    assert tidy(partial) == partial
    for answer in (
        "Homeowners' association fees are not deductible: they are imposed by the association, not a state.",
        "No, the policy does not cover vehicles used for food delivery; that endorsement is not included.",
        "The plan does not cover hearing aids.",
    ):
        assert tidy(answer) == answer


def test_the_app_does_the_arithmetic_the_model_writes_out():
    assert fix_sums("The total is $300 + ($35 × 12) = $460.") == "The total is $300 + ($35 × 12) = $720."
    assert fix_sums("Two months is 2 × $1,850 = $3,600.") == "Two months is 2 × $1,850 = $3,700."
    assert fix_sums("That's $45 + $40 = $90 in all") == "That's $45 + $40 = $85 in all"
    assert fix_sums("12 x 2.5 = 31") == "12 x 2.5 = 30"
    assert fix_sums("$100 / 3 = $33") == "$100 / 3 = $33.33"
    assert fix_sums("$1,850 × 10% = $18,500") == "$1,850 × 10% = $185"
    assert fix_sums("2 × 10% = 25%") == "2 × 10% = 20%"
    assert fix_sums("So 300 + 420 = $700. You pay $700 in all.") == "So 300 + 420 = $720. You pay $720 in all."
    assert fix_sums("35 × 12 = 410, and 300 + 410 = 710.") == "35 × 12 = 420, and 300 + 420 = 720."
    for same in (
        "2 × $1,850 = $3,700.",
        "Call 555-0175 = the office.",
        "Filter 16x25x1.",
        "Rent is $1,850.",
        "It costs $300 + ($35 × 12) =",
        "(1 + 2 = 3",
        "pages 3-5",
    ):
        assert fix_sums(same) == same


# --- what backs each sentence -----------------------------------------------------------------------------


def test_sentences_are_found_with_their_places():
    text = "Rent is $1,850. It's due on the 1st!\nPay online."
    assert [text[s:e] for s, e in sentences(text)] == ["Rent is $1,850.", "It's due on the 1st!", "Pay online."]


def test_words_keep_amounts_whole_and_drop_common_words():
    assert words("The fee is $1,850 for 16x25x1 filters") == {"fee", "$1850", "16x25x1", "filter"}
    assert words("the dishwasher's cycle") == {"dishwasher", "cycle"}


def test_a_sentence_with_the_passage_words_is_backed_by_that_sentence():
    got = find_sources("A late fee of $75 is charged, plus $10 for each additional day.", [passage(LEASE)])
    assert len(got) == 1 and got[0].passage == 0
    s, e = got[0].span
    assert LEASE[s:e].startswith("Rent paid after the 5th")


def test_the_right_passage_backs_it_when_there_are_several():
    got = find_sources("The collision deductible is $500 per claim.", [passage(LEASE, cid=1), passage(CAR, cid=2)])
    assert got[0].passage == 1


def test_a_made_up_sentence_is_not_backed():
    got = find_sources("The landlord repaints the apartment every two years.", [passage(LEASE)], FakeEmbedder())
    assert got[0].checked and got[0].passage is None


def test_a_wrong_amount_is_not_backed():
    got = find_sources("The late fee is $95.", [passage(LEASE)], question="How much is the late fee?")
    assert got[0].passage is None


def test_words_repeated_from_the_question_need_no_source():
    got = find_sources(
        "The dishwasher's quick cycle takes 45 minutes.",
        [passage(DISHWASHER)],
        question="How long does the dishwasher's quick cycle take?",
    )
    assert got[0].passage == 0


def test_meaning_alone_can_back_a_reworded_sentence():
    class Same(FakeEmbedder):
        def embed(self, texts, batch=8):
            return np.ones((len(texts), 4), np.float32) / 2

    reworded = "Payment for housing must reach the owner at the start of every month."
    assert find_sources(reworded, [passage(LEASE)])[0].passage is None
    assert find_sources(reworded, [passage(LEASE)], Same())[0].passage == 0


def test_a_sentence_with_nothing_to_check_is_left_alone():
    got = find_sources("Yes. The late fee is $75.", [passage(LEASE)])
    assert not got[0].checked and got[0].passage is None
    assert got[1].passage == 0


# --- writing ----------------------------------------------------------------------------------------------


def test_write_streams_and_backs_its_sentence():
    chat = FakeChat(["Rent paid after the 5th is late, and a late fee of $75 is charged."])
    seen = []
    got = write(chat, "How much is the late fee?", [passage(LATE), passage("Other.", cid=2)], on_text=seen.append)
    assert got.text == "Rent paid after the 5th is late, and a late fee of $75 is charged."
    assert seen[0] == "Rent" and seen[-1] == got.text
    assert got.sentences[0].passage == 0
    assert "[2] file.md" in chat.calls[0][1]
    assert got.first_word is not None and got.seconds >= got.first_word


def test_write_fixes_the_sums_as_it_streams():
    seen = []
    got = write(FakeChat(["You pay $300 + $420 = $460 in all."]), "Cost?", [passage(LATE)], on_text=seen.append)
    assert got.text == "You pay $300 + $420 = $720 in all."
    assert seen[-1] == got.text and "$460" not in " ".join(seen[-1:])


def test_write_stops_once_it_starts_doubting_its_answer():
    got = write(FakeChat(["The late fee is $75. Not in your files. The passages don't say."]), "Fee?", [passage(LATE)])
    assert got.text == "The late fee is $75."


def test_write_marks_an_unbacked_sentence(monkeypatch):
    monkeypatch.setattr(config, "UNSUPPORTED", "mark")
    got = write(FakeChat(["The late fee is $75. The landlord repaints every two years."]), "Fee?", [passage(LATE)])
    assert got.sentences[0].passage == 0
    assert got.sentences[1].passage is None and got.sentences[1].checked


def test_write_drops_when_set(monkeypatch):
    monkeypatch.setattr(config, "UNSUPPORTED", "drop")
    got = write(FakeChat(["The late fee is $75. The landlord repaints every two years."]), "Fee?", [passage(LATE)])
    assert got.text == "The late fee is $75."
    assert len(got.sentences) == 1


def test_write_stopped_returns_none():
    stop = threading.Event()
    threading.Timer(0.1, stop.set).start()
    chat = FakeChat([" ".join(["word"] * 50)], delay=0.02)
    assert write(chat, "Fee?", [passage(LATE)], should_stop=stop.is_set) is None


def test_write_a_summary_reads_more(monkeypatch):
    chat = FakeChat(["Rent is $1,850."])
    many = [passage("z" * 900, cid=i) for i in range(10)]
    write(chat, "Tell me about rent", many, summary=True)
    assert chat.calls[0][1].count("\n[") >= config.SUMMARY_CHARS // 1000
    assert written.pick(many, config.ANSWER_CHARS) != written.pick(many, config.SUMMARY_CHARS)
