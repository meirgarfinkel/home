# SPDX-License-Identifier: AGPL-3.0-or-later
"""The quoted answer: the marked words and the sentences around them, every one a slice of the file's own
text; "your documents don't say" with the closest passages when nothing answers; nothing for nothing."""

import pytest
from fakes import FakeMarker

from homedocs_server import config, quote
from homedocs_server.search import Found, Result

LEASE = "Apartment lease\n\nThe lease starts on June 1. Monthly rent is $1,850, due on the 1st. Pets need approval."
POLICY = "Car policy\n\nThe deductible is $500 per claim. Glass repairs have no deductible."


def result(file_text: str, passage: str, cid: int, name: str, rerank: float = 1.0) -> Result:
    start = file_text.index(passage)
    file_id = sorted(FILES).index(name) if name in FILES else cid
    return Result(cid, file_id, f"/docs/{name}", name, passage, start, start + len(passage), None, None, None, False,
                  0.0, rerank)  # fmt: skip


def found(*results: Result) -> Found:
    return Found("q", list(results), {"keyword": 0.0}, [r.chunk_id for r in results])


FILES = {"lease.txt": LEASE, "policy.txt": POLICY}


def file_slice(piece, which):
    s, e = getattr(piece, which)
    return FILES[piece.result.name][s:e]


def lease_result():
    return result(LEASE, LEASE.split("\n\n")[1], 1, "lease.txt")


def policy_result(rerank=0.5):
    return result(POLICY, POLICY.split("\n\n")[1], 2, "policy.txt", rerank)


class Marks:
    """A marker that marks given strings in given passages (by text), scored 0.9."""

    def __init__(self, marks: dict[str, list[str]], score: float = 0.9):
        self.marks, self.score = marks, score

    def mark(self, question, passages):
        return [[(p.index(m), p.index(m) + len(m), self.score) for m in self.marks.get(p, [])] for p in passages]


def test_the_marked_words_and_their_sentence_are_quoted_from_the_file():
    r = lease_result()
    a = quote.answer(found(r), Marks({r.text: ["$1,850"]}), "How much is my monthly rent?")
    assert a.status == "answered"
    (p,) = a.pieces
    assert file_slice(p, "phrase") == "$1,850"
    assert file_slice(p, "sentence") == "Monthly rent is $1,850, due on the 1st."
    assert a.found.results == [r]


def test_every_phrase_lies_inside_its_sentence():
    r, q = lease_result(), policy_result()
    a = quote.answer(found(r, q), FakeMarker(), "What is the deductible per claim?")
    assert a.pieces
    for p in a.pieces:
        assert p.sentence[0] <= p.phrase[0] < p.phrase[1] <= p.sentence[1]
        assert file_slice(p, "phrase") in file_slice(p, "sentence")


def test_a_span_past_the_passage_end_is_clipped_to_it():
    r = lease_result()

    class Overreaching:
        def mark(self, question, passages):
            return [[(passages[0].index("Pets"), len(passages[0]) + 40, 0.9)]]

    (p,) = quote.answer(found(r), Overreaching(), "pets?").pieces
    assert file_slice(p, "phrase") == "Pets need approval."


def test_text_beyond_ascii_slices_whole():
    text = "Menu\n\nThe café charges $5 — cash only — for a refill."
    r = result(text, text.split("\n\n")[1], 3, "cafe.txt")
    FILES["cafe.txt"] = text
    (p,) = quote.answer(found(r), Marks({r.text: ["$5 — cash only"]}), "refill?").pieces
    assert file_slice(p, "phrase") == "$5 — cash only"


def test_nothing_marked_means_your_documents_dont_say_with_the_closest(monkeypatch):
    monkeypatch.setattr(config, "SHOW_CLOSEST", 3)
    rs = [lease_result(), policy_result()]
    a = quote.answer(found(*rs), Marks({}), "What is my fridge's warranty?")
    assert a.status == "not_found" and a.pieces == [] and a.closest == rs


def test_a_weak_best_match_means_your_documents_dont_say(monkeypatch):
    monkeypatch.setattr(config, "NOT_FOUND_RERANK", 2.0)  # the best re-rank score is 1.0
    r = lease_result()
    a = quote.answer(found(r), Marks({r.text: ["$1,850"]}), "rent?")
    assert a.status == "not_found" and a.closest == [r]


def test_a_mark_too_unsure_doesnt_count(monkeypatch):
    monkeypatch.setattr(config, "MARK_MIN", 0.5)
    r = lease_result()
    assert quote.answer(found(r), Marks({r.text: ["$1,850"]}, score=0.3), "rent?").status == "not_found"


def test_nothing_found_is_empty():
    a = quote.answer(found(), FakeMarker(), "anything?", has_passages=False)
    assert a.status == "empty" and a.pieces == [] and a.closest == []


def test_nothing_found_in_a_library_with_passages_is_dont_say():
    a = quote.answer(found(), FakeMarker(), "anything?", has_passages=True)
    assert a.status == "not_found" and a.closest == []


def test_two_files_give_two_pieces_best_first():
    r, q = lease_result(), policy_result()
    marks = Marks({r.text: ["$1,850"], q.text: ["$500 per claim"]})
    a = quote.answer(found(r, q), marks, "rent and deductible?")
    assert [file_slice(p, "phrase") for p in a.pieces] == ["$1,850", "$500 per claim"]


def test_at_most_max_pieces_and_one_per_passage(monkeypatch):
    monkeypatch.setattr(config, "MAX_PIECES", 1)
    r, q = lease_result(), policy_result()
    marks = Marks({r.text: ["$1,850", "Pets need approval"], q.text: ["$500 per claim"]})
    assert len(quote.answer(found(r, q), marks, "?").pieces) == 1
    monkeypatch.setattr(config, "MAX_PIECES", 3)
    assert len(quote.answer(found(r, q), marks, "?").pieces) == 2


def test_only_the_top_k_passages_are_marked(monkeypatch):
    monkeypatch.setattr(config, "MARK_PASSAGES", 1)
    r, q = lease_result(), policy_result()
    seen = []

    class Counting(Marks):
        def mark(self, question, passages):
            seen.extend(passages)
            return super().mark(question, passages)

    quote.answer(found(r, q), Counting({}), "?")
    assert seen == [r.text]


def test_without_a_marker_the_best_sentence_is_quoted():
    r = lease_result()
    (p,) = quote.answer(found(r), None, "How much is the monthly rent?").pieces
    assert file_slice(p, "phrase") == file_slice(p, "sentence") == "Monthly rent is $1,850, due on the 1st."


@pytest.mark.parametrize("text", ["", "   "])
def test_an_empty_passage_is_passed_over(text):
    r = Result(9, 9, "/x", "x.txt", text, 0, len(text), None, None, None, False, 0.0, 1.0)
    assert quote.answer(found(r), None, "rent?").status == "not_found"


def test_the_same_sentence_from_two_overlapping_passages_is_quoted_once():
    body = LEASE.split("\n\n")[1]
    first = result(LEASE, body[: body.index(" Pets")], 1, "lease.txt")
    second = result(LEASE, body[body.index("Monthly") :], 2, "lease.txt", 0.9)  # (they overlap on the rent)
    a = quote.answer(found(first, second), Marks({first.text: ["$1,850"], second.text: ["$1,850"]}), "rent?")
    assert [file_slice(p, "phrase") for p in a.pieces] == ["$1,850"]


# --- how sure: the answer, "this may answer it", "your documents don't say" ----------------------------------


def test_a_sure_mark_is_the_answer_and_a_less_sure_one_may_answer_it(monkeypatch):
    monkeypatch.setattr(config, "MARK_MIN", 0.35)
    monkeypatch.setattr(config, "SURE_MIN", 0.8)
    r = lease_result()
    sure = quote.answer(found(r), Marks({r.text: ["$1,850"]}, score=0.9), "rent?")
    assert sure.status == "answered" and sure.pieces[0].sure
    maybe = quote.answer(found(r), Marks({r.text: ["$1,850"]}, score=0.6), "rent?")
    assert maybe.status == "maybe" and not maybe.pieces[0].sure and maybe.closest == []
    under = quote.answer(found(r), Marks({r.text: ["$1,850"]}, score=0.2), "rent?")
    assert under.status == "not_found"


def test_each_quote_comes_with_the_sentences_around_it():
    r = lease_result()
    (p,) = quote.answer(found(r), Marks({r.text: ["$1,850"]}), "rent?").pieces
    assert (
        file_slice(p, "context")
        == "The lease starts on June 1. Monthly rent is $1,850, due on the 1st. Pets need approval."
    )


def test_dont_say_shows_five_closest_by_default():
    assert config.SHOW_CLOSEST == 5
