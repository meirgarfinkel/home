# SPDX-License-Identifier: AGPL-3.0-or-later
"""Splitting text into passages: about PASSAGE_WORDS words, cut between paragraphs or sentences, the end of
each starting the next, a heading starting a passage and never ending one, and each passage knowing its
page, headings and place in the text."""

import re

from homedocs_server.config import MIN_PASSAGE_WORDS, MIN_SECTION_WORDS, OVERLAP_WORDS, PASSAGE_WORDS
from homedocs_server.parsers import Doc
from homedocs_server.passages import split


def words(text):
    return len(text.split())


def sentences(n, word="word"):
    return " ".join(f"Sentence {i} has a few more {word}s in it." for i in range(n))  # 8 words each


def check_positions(doc, parts):
    for p in parts:
        assert doc.text[p.start : p.end] == p.text


def test_short_text_is_one_passage():
    doc = Doc("Just a line.\n\nAnd another.")
    (p,) = split(doc)
    assert p.text == doc.text and p.page is p.page_end is None and p.heading is None


def test_long_text_is_cut_between_sentences_with_overlap():
    doc = Doc(sentences(200))
    parts = split(doc)
    check_positions(doc, parts)
    assert len(parts) > 4
    for p in parts:
        assert words(p.text) <= PASSAGE_WORDS
        assert re.match(r"Sentence \d+ ", p.text) and p.text.endswith("in it.")  # whole sentences
    for a, b in zip(parts, parts[1:], strict=False):
        shared = a.end - b.start
        assert shared > 0 and words(doc.text[b.start : a.end]) <= OVERLAP_WORDS


def test_a_sentence_longer_than_a_passage_is_cut_between_words():
    doc = Doc(" ".join(f"w{i}" for i in range(1000)))  # no sentence ends at all
    parts = split(doc)
    check_positions(doc, parts)
    assert all(words(p.text) <= PASSAGE_WORDS for p in parts)
    assert parts[0].text.startswith("w0 ") and parts[-1].text.endswith("w999")


def test_text_without_spaces_is_cut_too():
    doc = Doc("x" * 10000)
    parts = split(doc)
    check_positions(doc, parts)
    assert len(parts) == 4 and all(len(p.text) <= 3000 for p in parts)
    assert parts[-1].end == 10000


def test_a_heading_starts_a_passage_and_never_ends_one():
    body = sentences(MIN_SECTION_WORDS // 8 + 2)
    text = f"Coverage\n\n{body}\n\nClaims\n\n{body}\n\nDeductible\n\n{sentences(40)}"
    doc = Doc(
        text,
        headings=[(0, 1, "Coverage"), (text.index("Claims"), 1, "Claims"), (text.index("Deductible"), 2, "Deductible")],
    )
    parts = split(doc)
    check_positions(doc, parts)
    assert parts[0].text.startswith("Coverage") and parts[0].heading == "Coverage"
    assert parts[1].text.startswith("Claims") and parts[1].heading == "Claims"
    assert not any(p.text.endswith(("Claims", "Deductible")) for p in parts)
    assert parts[-1].heading == "Claims > Deductible"


def test_each_passage_knows_its_page():
    page1, page2 = sentences(PASSAGE_WORDS // 10), sentences(PASSAGE_WORDS // 10, "thing")  # (each fits one passage)
    text = page1 + "\n\n" + page2
    doc = Doc(text, pages=[0, len(page1) + 2])
    parts = split(doc)
    second = len(page1) + 2
    for p in parts:
        assert (p.page, p.page_end) == (1 if p.start < second else 2, 1 if p.end <= second else 2)
    assert (parts[0].page, parts[0].page_end) == (1, 1)  # it ends where page 1 does (a paragraph's end)
    assert any(p.page == 1 and p.page_end == 2 for p in parts)  # (one starts with page 1's end: the overlap)
    (one,) = split(Doc(page1, pages=[0]))
    assert (one.page, one.page_end) == (1, 1)


def test_markdown_headings_inside_a_paragraph_are_their_own_line():
    text = "# Title\nIntro line.\n## Part\nBody."
    doc = Doc(text, headings=[(0, 1, "Title"), (text.index("## Part"), 2, "Part")])
    (p,) = split(doc)  # all short: one passage, the heading trail at its start
    assert p.heading == "Title" and p.text == text


def paragraph(i, n_sentences):
    return " ".join(f"Paragraph {i} sentence {j} says a little more." for j in range(n_sentences))  # 8 words


def ends_a_paragraph(doc, p):
    return p.end == len(doc.text) or doc.text[p.end : p.end + 2] == "\n\n"


def test_a_full_passage_ends_where_a_paragraph_ends():
    doc = Doc("\n\n".join(paragraph(i, PASSAGE_WORDS // 25) for i in range(10)))  # a third of a passage each
    parts = split(doc)
    check_positions(doc, parts)
    assert len(parts) > 3
    for p in parts:
        assert ends_a_paragraph(doc, p), p.text[-60:]
        assert words(p.text) <= PASSAGE_WORDS
    for a, b in zip(parts, parts[1:], strict=False):  # still overlapping: the end of one paragraph leads in
        assert 0 < words(doc.text[b.start : a.end]) <= OVERLAP_WORDS


def test_a_paragraph_end_too_early_isnt_used():
    short = paragraph(0, 3)  # 24 words: far too little to end a passage on
    doc = Doc(short + "\n\n" + paragraph(1, 60))
    first = split(doc)[0]
    assert first.end > len(short) + 2 and words(first.text) > MIN_PASSAGE_WORDS  # cut inside the long one
    assert first.text.endswith("a little more.")  # (between sentences)


def test_no_passage_is_left_too_long_after_a_paragraph_cut():
    paras = [paragraph(0, 20), paragraph(1, 5), paragraph(2, 30), paragraph(3, 2), paragraph(4, 40)]
    doc = Doc("\n\n".join(paras))
    parts = split(doc)
    check_positions(doc, parts)
    assert all(words(p.text) <= PASSAGE_WORDS for p in parts)
    assert parts[-1].end == len(doc.text)


def test_a_short_line_standing_alone_after_a_sentence_is_taken_for_a_heading():
    body = sentences(MIN_SECTION_WORDS // 8 + 2)
    notice = "Please give at least two weeks' notice before you go."
    text = f"{body}\nPerils insured against\nWe cover fire and theft. {body}\n12. Leaving the company\n{notice}"
    doc = Doc(text)
    parts = split(doc)
    check_positions(doc, parts)
    assert not any(p.text.endswith(("Perils insured against", "Leaving the company")) for p in parts)
    assert any(p.text.startswith("Perils insured against\nWe cover") for p in parts)
    assert any(p.text.startswith("12. Leaving the company") for p in parts)


def test_table_rows_and_wrapped_lines_arent_taken_for_headings():
    from homedocs_server.passages import _looks_like_heading

    def first_line_of_second(text):
        s = text.index("\n") + 1
        e = text.find("\n", s)
        return _looks_like_heading(text, s, e if e != -1 else len(text))

    assert first_line_of_second(
        "We cover these.\nPerils insured against\nFire, theft, vandalism and falling objects are covered."
    )
    assert first_line_of_second(
        "Give notice.\n12. Leaving the company\nPlease give at least two weeks' notice before you leave."
    )
    assert not first_line_of_second("Schedule A\nLost apartment key $25\nLost locker key $25")  # (no sentence before)
    assert not first_line_of_second("Charges below.\nLost apartment key $25\nLost locker key $25")  # (an amount)
    assert not first_line_of_second("The deposit is.\nreturned within days\nAnd so on.")  # (lowercase)
    assert not first_line_of_second("It is due.\nThe deposit is returned within\nthirty days.")  # (next goes on)
    assert not first_line_of_second(
        "It is due.\nThis line is a very long one with far too many words for a heading\nNext."
    )
    assert not first_line_of_second("See the index.\nMedical identity theft 109\nMedical nutrition 41, 48")


def test_a_numbered_line_isnt_cut_after_its_number():
    from homedocs_server.passages import _pieces

    text = (
        "The lease starts in August.\n12. Leaving the company\nPlease give at least two weeks' notice. Version 2. More."
    )
    got = [text[p.start : p.end] for p in _pieces(Doc(text))]
    assert "12. Leaving the company" in got and "12." not in got
    assert "Version 2." in got  # (a sentence ending in a number still ends there)


def test_a_line_that_wraps_onto_a_capital_goes_on_with_its_sentence():
    from homedocs_server.passages import _pieces

    text = ("You own shares of stock in a corporation that owns the\nCooperative building. Fill in\nForm 1098 by May.\n"
            "• Go to the website,\n• Call the office.\nRent $1,850\nDeposit $1,850")  # fmt: skip
    got = [text[p.start : p.end] for p in _pieces(Doc(text))]
    assert "You own shares of stock in a corporation that owns the\nCooperative building." in got
    assert "Fill in\nForm 1098 by May." in got
    assert "• Go to the website," in got and "• Call the office." in got  # (a list item starts its own)
    assert "Rent $1,850" in got  # (a line ending in a number ends there)


def test_table_rows_ending_in_a_word_stay_rows():
    from homedocs_server.passages import _pieces

    rows = [
        "Cycle Use for Time Water",
        "Normal Everyday loads 2 hr 10 min 3.5 gallons",
        "Eco Uses the least water 3 hr 2.4 gallons",
    ]
    text = "\n".join(rows)
    got = [text[p.start : p.end] for p in _pieces(Doc(text))]
    assert got == rows
