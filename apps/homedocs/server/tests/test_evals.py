# SPDX-License-Identifier: AGPL-3.0-or-later
"""The eval's plumbing, with fake models on a few household questions: every report line, quotes checked
before anything runs, a question blamed on the step that lost it, and "your documents don't say" scored."""

import pytest
from fakes import FakeEmbedder, FakeMarker, FakeReranker, FakeSparse

from homedocs_server.evals import report, run
from homedocs_server.evals.run import Question


def fakes():
    return {"dense": FakeEmbedder(), "sparse": FakeSparse(), "rerank": FakeReranker(), "marker": FakeMarker()}


@pytest.fixture(scope="module")
def household(tmp_path_factory):
    return run.make_documents(tmp_path_factory.mktemp("evals") / "docs", government=False)


def test_a_run_reports_every_line(household, tmp_path):
    questions = [q for q in run.load_questions() if q.needs and q.needs[0]["file"] == "apartment-lease.pdf"][:4]
    nf = Question(9001, "What is my fridge's warranty?", "not-found", [], [], False)
    outcomes, stats = run.run([*questions, nf], household, tmp_path / "index", models=fakes())
    text = report.report(outcomes, stats)
    for line in ("Quoted right:", "Wrong, given as answers:", "Lost at:", "'Your documents don't say' when it should:",
                 "Time to the quote:", "Search:", "Re-rank:", "Mark:", "Indexing:", "Memory:"):  # fmt: skip
        assert line in text, line
    assert {o.q.id for o in outcomes} == {q.id for q in [*questions, nf]}


def test_a_quote_missing_from_its_document_is_caught_first(household):
    bad = Question(9002, "?", "fact", [{"file": "apartment-lease.pdf", "quote": "Rent is free forever"}], ["0"], False)
    assert run.check_quotes([bad], household) == ["[9002] apartment-lease.pdf doesn't say: Rent is free forever"]


class Holding:
    """Passages: the needed quote is in passage 7."""

    def holding(self, need):
        return {7}


def outcome_for(q, status, result_ids, piece_texts):
    from types import SimpleNamespace

    results = [SimpleNamespace(chunk_id=i) for i in result_ids]
    pieces = [SimpleNamespace(text=t) for t in piece_texts]
    return run.score(q, status, results, pieces, Holding())


def test_a_question_whose_passage_isnt_found_is_lost_at_found():
    q = Question(1, "rent?", "fact", [{"file": "a.pdf", "quote": "x"}], ["1850"], False)
    assert outcome_for(q, "answered", [3, 4], ["Rent is $900."]).lost_at == "found"


def test_a_passage_found_but_not_marked_is_lost_at_marked(monkeypatch):
    monkeypatch.setattr(run.config, "MARK_PASSAGES", 1)
    q = Question(1, "rent?", "fact", [{"file": "a.pdf", "quote": "x"}], ["1850"], False)
    assert outcome_for(q, "answered", [3, 7], ["Rent is $900."]).lost_at == "marked"


def test_a_right_quote_is_right_and_a_wrong_one_is_a_wrong_answer():
    q = Question(1, "rent?", "fact", [{"file": "a.pdf", "quote": "x"}], ["1850"], False)
    right = outcome_for(q, "answered", [7], ["Monthly rent is $1,850."])
    assert right.right and not right.wrong_answer
    wrong = outcome_for(q, "answered", [7], ["Rent is $900."])
    assert wrong.lost_at == "quoted" and wrong.wrong_answer


def test_your_documents_dont_say_is_right_only_when_they_dont():
    nf = Question(2, "fridge?", "not-found", [], [], False)
    assert outcome_for(nf, "not_found", [7], []).right
    assert outcome_for(nf, "empty", [], []).right
    said = outcome_for(nf, "answered", [7], ["The washer's warranty is one year."])
    assert not said.right and said.wrong_answer
    q = Question(1, "rent?", "fact", [{"file": "a.pdf", "quote": "x"}], ["1850"], False)
    missed = outcome_for(q, "not_found", [7], [])
    assert missed.lost_at == "quoted" and not missed.wrong_answer and missed.said_not_found


def test_a_sum_is_right_when_its_parts_are_quoted():
    q = Question(3, "late fee on the 9th?", "calc",
                 [{"file": "a.pdf", "quote": "A late fee of $75 is charged on the 6th"}], ["105"], False)  # fmt: skip
    assert outcome_for(q, "answered", [7], ["A late fee of $75 is charged on the 6th, plus $10 a day."]).right
    assert not outcome_for(q, "answered", [7], ["Rent is due on the 1st."]).right


def test_set_changes_a_setting_everywhere():
    from homedocs_server import config, passages

    old = config.PASSAGE_WORDS
    try:
        run.set_setting("PASSAGE_WORDS", "100")
        assert config.PASSAGE_WORDS == 100 and passages.PASSAGE_WORDS == 100
    finally:
        run.set_setting("PASSAGE_WORDS", old)
    with pytest.raises(SystemExit):
        run.set_setting("NO_SUCH_SETTING", "1")


# --- FinanceBench and the scale fixture ----------------------------------------------------------------


def test_financebench_questions_are_read_with_their_pages(tmp_path):
    import json

    from homedocs_server.evals import financebench

    rows = [
        {"financebench_id": "fb_1", "question": "What was capex?", "doc_name": "ACME_2018_10K", "answer": "$1",
         "evidence": [{"doc_name": "ACME_2018_10K", "evidence_page_num": 59}, {"doc_name": "ACME_2018_10K",
                                                                               "evidence_page_num": 60}]},
        {"financebench_id": "fb_2", "question": "Revenue?", "doc_name": "BETA_2022_10K", "answer": "$2",
         "evidence": [{"doc_name": "BETA_2022_10K", "evidence_page_num": 0}]},
    ]  # fmt: skip
    path = tmp_path / "q.jsonl"
    path.write_text("\n".join(json.dumps(r) for r in rows))
    a, b = financebench.load(path)
    assert (a.id, a.file, a.pages) == ("fb_1", "ACME_2018_10K.pdf", {60, 61})  # (its pages count from 0)
    assert b.pages == {1}


def test_financebench_found_means_on_an_evidence_page():
    from types import SimpleNamespace

    from homedocs_server.evals import financebench

    q = financebench.FBQuestion("fb_1", "?", "ACME_2018_10K.pdf", {60}, "$1")
    on = SimpleNamespace(name="ACME_2018_10K.pdf", page=59, page_end=60)
    off = SimpleNamespace(name="ACME_2018_10K.pdf", page=10, page_end=11)
    other = SimpleNamespace(name="BETA_2022_10K.pdf", page=60, page_end=60)
    assert financebench.on_evidence(q, on) and not financebench.on_evidence(q, off)
    assert not financebench.on_evidence(q, other)


def test_the_scale_fixture_answers_quickly(tmp_path):
    import time

    from homedocs_server.engine import Engine
    from homedocs_server.evals import scale

    models = fakes()
    scale.build(tmp_path / "data", 2000, models)
    e = Engine(tmp_path / "data", [], models=models)
    assert e.lib.db.execute("SELECT COUNT(*) FROM chunks").fetchone()[0] == 2000
    assert len(e.searcher.dense_index) == 2000 and len(e.searcher.sparse_index) == 2000
    start = time.perf_counter()
    e.ask("How much is the deductible on the car policy?")
    assert time.perf_counter() - start < 1.0
    e.close()


# --- each part on its own ------------------------------------------------------------------------------


def test_each_search_is_scored_on_its_own_list():
    from types import SimpleNamespace

    q = Question(1, "rent?", "fact", [{"file": "a.pdf", "quote": "x"}], ["1850"], False)
    lists = {"keyword": [(3, 9.0), (7, 8.0)], "dense": [(5, 0.9)], "sparse": []}
    o = run.score(q, "searched", [SimpleNamespace(chunk_id=7)], [], Holding(), lists)
    assert o.alone == {"keyword": 2, "dense": None, "sparse": None}  # (its place in that list, 1 = first)


def test_search_only_doesnt_count_dont_say_questions_as_lost():
    nf = Question(2, "fridge?", "not-found", [], [], False)
    assert outcome_for(nf, "searched", [7], []).lost_at is None


def test_the_reranker_and_marker_are_scored_on_fixed_inputs(household, tmp_path):
    questions = [q for q in run.load_questions() if q.needs and q.needs[0]["file"] == "apartment-lease.pdf"][:3]
    nf = Question(9001, "What is my fridge's warranty?", "not-found", [], [], False)
    models = fakes()
    seen = []
    score = models["rerank"].score
    models["rerank"].score = lambda question, texts: seen.append(len(texts)) or score(question, texts)
    parts = run.parts([*questions, nf], household, tmp_path / "index", models=models)
    assert seen and all(n == run.FIXED_CANDIDATES for n in seen)  # the right passage and the same look-alikes
    assert parts["answerable"] == 3 and parts["not_found"] == 1
    assert 0 <= parts["rerank_first"] <= parts["rerank_marked"] <= 3
    assert 0 <= parts["marker_right"] <= 3 and 0 <= parts["marker_false"] <= 1
    text = report.parts_report(parts)
    for line in ("Re-ranker, fixed candidates:", "Marker, given the right passage:", "Marker, given look-alikes:"):
        assert line in text


def test_exact_string_questions_are_the_ones_naming_a_number_or_code():
    def q(text):
        return Question(1, text, "fact", [], [], False)

    assert q("What does error code E7 mean on the dishwasher?").exact
    assert q("How much did I put into my 401(k) last year?").exact
    assert q("What happens if I pay rent on the 9th?").exact
    assert q("What's my policy PA-4471-0938's deductible?").exact
    assert not q("How much money did I earn last year?").exact
    assert not q("I want to go back to school. Will work help pay for it?").exact


def test_the_report_splits_each_search_by_exact_string_questions():
    def o(text, keyword, dense):
        q = Question(1, text, "fact", [{"file": "a.pdf", "quote": "x"}], ["x"], False)
        out = run.Outcome(q, "searched", steps={"split": True, "found": True, "marked": True})
        out.alone = {"keyword": keyword, "dense": dense}
        return out

    outcomes = [o("What does code E7 mean?", 1, None), o("What did I earn?", None, 3)]
    stats = {"models": {}, "speeds": {}, "memory_mb": 1, "passages": 1, "search_only": True}
    text = report.report(outcomes, stats)
    assert "Keyword alone: 1/2 in its top 20" in text and "exact-string 1/1, others 0/1" in text
    assert "Meaning alone: 1/2 in its top 20" in text and "exact-string 0/1, others 1/1" in text


def test_financebench_scores_each_search_by_evidence_page():
    from types import SimpleNamespace

    from homedocs_server.evals import financebench

    q = financebench.FBQuestion("fb_1", "?", "ACME_2018_10K.pdf", {60}, "$1")
    where = {1: SimpleNamespace(name="ACME_2018_10K.pdf", page=10, page_end=10),
             2: SimpleNamespace(name="ACME_2018_10K.pdf", page=60, page_end=60)}  # fmt: skip
    assert financebench.place(q, [(1, 0.9), (2, 0.8)], where) == 2
    assert financebench.place(q, [(1, 0.9)], where) is None


def test_each_quotes_sureness_is_kept():
    from types import SimpleNamespace

    q = Question(1, "rent?", "fact", [{"file": "a.pdf", "quote": "x"}], ["1850"], False)
    pieces = [SimpleNamespace(text="Monthly rent is $1,850.", score=0.83), SimpleNamespace(text="Pets.", score=0.41)]
    o = run.score(q, "answered", [SimpleNamespace(chunk_id=7)], pieces, Holding())
    assert o.sureness == [0.83, 0.41] and o.right
    assert o.piece_right == [True, False]  # (each quote on its own: does it hold the answer?)
    nf = Question(2, "fridge?", "not-found", [], [], False)
    assert run.score(nf, "answered", [], pieces, Holding()).piece_right == [False, False]


def test_this_may_answer_it_counts_as_quoted_and_is_reported_apart():
    q = Question(1, "rent?", "fact", [{"file": "a.pdf", "quote": "x"}], ["1850"], False)
    maybe_right = outcome_for(q, "maybe", [7], ["Monthly rent is $1,850."])
    assert maybe_right.right
    maybe_wrong = outcome_for(q, "maybe", [7], ["Rent is $900."])
    assert maybe_wrong.wrong_answer and maybe_wrong.lost_at == "quoted"
    sure_right = outcome_for(q, "answered", [7], ["Monthly rent is $1,850."])
    stats = {"models": {}, "speeds": {}, "memory_mb": 1, "passages": 1}
    text = report.report([maybe_right, maybe_wrong, sure_right], stats)
    assert "As the answer: right 1, wrong 0; as 'this may answer it': right 1, wrong 1" in text


def test_financebench_reindexes_when_the_splitting_changes():
    from homedocs_server.evals import financebench

    before = financebench.index_dir(False)
    old = run.config.PASSAGE_WORDS
    try:
        run.set_setting("PASSAGE_WORDS", str(old + 40))
        assert financebench.index_dir(False) != before  # (its filings never change; how they're split does)
    finally:
        run.set_setting("PASSAGE_WORDS", old)
    assert financebench.index_dir(False) == before


def test_the_new_questions_quote_their_documents(household):
    every = run.load_questions() + run.load_questions(held_back=True)
    new = [q for q in every if q.type in ("parts", "about", "followup")]
    assert len(new) >= 30
    assert run.check_quotes(new, household) == []
    ids = {q.id for q in every}
    assert all(q.after in ids for q in new if q.type == "followup")


def test_the_multi_doc_questions_quote_their_documents(household):
    every = run.load_questions() + run.load_questions(held_back=True)
    multi = [q for q in every if q.type == "multi-doc"]
    assert len(multi) >= 8
    assert all(len({n["file"] for n in q.needs}) >= 2 for q in multi)
    assert run.check_quotes(multi, household) == []


def test_the_blind_questions_are_held_back_and_quote_their_documents(household):
    blind = [q for q in run.load_questions(held_back=True) if q.type == "blind"]
    assert len(blind) >= 12
    assert not [q for q in run.load_questions() if q.type == "blind"]
    assert run.check_quotes(blind, household) == []


def test_written_plumbing_with_fakes(household, tmp_path):
    from fakes import FakeChat

    def reply(system, user):
        if "return JSON only" in system:
            return '{"parts": ["How much is the rent?", "How much was the deposit?"], "about": null}'
        return "Monthly rent is $1,850. A security deposit of $1,850 was paid."

    every = {q.id: q for q in run.load_questions()}
    picked = [
        next(q for q in every.values() if q.type == t) for t in ("parts", "about", "followup", "fact", "multi-doc")
    ]
    models = {**fakes(), "chat": FakeChat(reply)}
    outcomes, stats = run.run(picked, household, tmp_path / "index", models=models, written=True)
    for o in outcomes:
        assert o.written is not None, o.q.id
        assert 0.0 <= o.backed_share <= 1.0
        assert o.first_word is not None or o.q.type == "multi-doc"  # (the fakes may quote nothing for it)
    about = next(o for o in outcomes if o.q.type == "about")
    assert about.about_recall is not None
    parts = next(o for o in outcomes if o.q.type == "parts")
    assert parts.parts_quoted is not None
    multi = next(o for o in outcomes if o.q.type == "multi-doc")
    assert multi.read_covered is not None and 0.0 <= multi.read_covered <= 1.0
    fact = next(o for o in outcomes if o.q.type == "fact")
    assert fact.read_covered is None  # (its needs are in one file)
    text = report.report(outcomes, stats)
    for line in ("Written answer", "right:", "wrong, given as answers:", "sentences with a source:",
                 "first word:", "Tell me about", "Parts quoted:", "Across files:"):  # fmt: skip
        assert line in text, line


def test_every_nth_keeps_each_type():
    qs = run.load_questions()
    sample = run.every_nth(qs, 3)
    assert len(sample) < len(qs) / 2
    assert {q.type for q in sample} == {q.type for q in qs}
    assert run.every_nth(qs, 1) == qs


def test_chat_memory_reads_the_peak(tmp_path):
    status = tmp_path / "status"
    status.write_text("Name:\tllama-server\nVmHWM:\t 1843200 kB\nVmRSS:\t  900000 kB\n")
    assert run.peak_mb(status) == 1800
    assert run.peak_mb(tmp_path / "missing") is None


def test_set_setting_reads_on_and_off():
    from homedocs_server import config

    old = config.DENSE_INT8
    try:
        assert run.set_setting("DENSE_INT8", "False") is False and config.DENSE_INT8 is False
        assert run.set_setting("DENSE_INT8", "true") is True
    finally:
        run.set_setting("DENSE_INT8", old)
