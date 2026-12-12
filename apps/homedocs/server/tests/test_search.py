# SPDX-License-Identifier: AGPL-3.0-or-later
"""Search: keyword, meaning and expanded words fused, re-ranked, copies shown once, the question's words
highlighted; keyword-only without the models; nothing at all in an empty library."""

import shutil

import pytest
from fakes import FakeEmbedder, FakeReranker, FakeSparse

from homedocs_server import config, indexer, search
from homedocs_server.db import Library
from homedocs_server.search import Result, Searcher, fuse


@pytest.fixture
def lib(tmp_path):
    lib = Library(tmp_path / "data")
    yield lib
    lib.close()


@pytest.fixture
def docs(tmp_path, lib):
    root = tmp_path / "docs"
    root.mkdir()
    (root / "car.md").write_text("# Car insurance\n\nThe deductible is five hundred dollars per claim.\n")
    (root / "lease.txt").write_text("Rent is due on the first of the month. Renewing the lease needs notice.\n")
    (root / "wifi.md").write_text("# Wifi\n\nThe router password is on the sticker.\n")
    (root / "w2.txt").write_text("Box 1. Wages, tips, other compensation: 41,250.\n")
    return root


def ready(lib, docs, embedder=None, sparse=None, reranker=None):
    indexer.index_pass(lib, [str(docs)], [])
    if embedder:
        indexer.dense_pass(lib, embedder)
    if sparse:
        indexer.sparse_pass(lib, sparse)
    s = Searcher(lib, embedder, sparse, reranker)
    s.refresh()
    return s


def all_models(lib, docs):
    return ready(lib, docs, FakeEmbedder(), FakeSparse(), FakeReranker())


def test_fusion_favours_what_lists_rank_well_and_weights_count():
    assert fuse([[1, 2, 3], [3, 4, 1]])[:2] == [1, 3]
    assert fuse([[5], []]) == [5]
    assert fuse([[], []]) == []
    assert fuse([[1, 2], [2, 1]], weights=[1.0, 3.0])[0] == 2


def test_a_question_finds_the_passage_that_answers_it(lib, docs):
    found = all_models(lib, docs).search("what is the deductible for my car?")
    best = found.results[0]
    assert best.name == "car.md" and best.heading == "Car insurance" and best.where() == "Car insurance"
    assert [best.text[s:e] for s, e in best.spans] == ["Car", "deductible"]  # (not "is", "the"...)
    assert set(found.timings) >= {"keyword", "dense", "sparse", "rerank"}


def test_words_are_highlighted_in_their_other_forms(lib, docs):
    r = next(r for r in all_models(lib, docs).search("renew my lease").results if r.name == "lease.txt")
    assert {r.text[s:e] for s, e in r.spans} == {"Renewing", "lease"}


def test_a_result_knows_where_it_is_in_its_file(lib, docs):
    r = all_models(lib, docs).search("router password").results[0]
    text = (docs / "wifi.md").read_text()
    assert r.name == "wifi.md" and r.text in text and text.index(r.text) == r.start and r.end == r.start + len(r.text)


def test_everyday_words_find_the_w2_through_expanded_words(lib, docs):
    assert ready(lib, docs).search("What did I make last year?").results == []  # no shared words
    found = ready(lib, docs, sparse=FakeSparse()).search("What did I make last year?")
    assert found.results[0].name == "w2.txt"  # "Wages" expanded to "make"
    assert all_models(lib, docs).search("What did I make last year?").results[0].name == "w2.txt"


def test_without_the_models_it_searches_by_keyword(lib, docs):
    found = ready(lib, docs).search("router password")
    assert [r.name for r in found.results] == ["wifi.md"]


def test_an_empty_library_finds_nothing(lib, tmp_path):
    empty = tmp_path / "empty"
    empty.mkdir()
    assert ready(lib, empty, FakeEmbedder(), FakeSparse(), FakeReranker()).search("anything at all?").results == []


def test_identical_files_are_shown_once(lib, docs):
    shutil.copy(docs / "wifi.md", docs / "wifi copy.md")
    names = [r.name for r in all_models(lib, docs).search("router password").results]
    assert len([n for n in names if n.startswith("wifi")]) == 1


def test_the_candidates_are_kept_for_the_eval(lib, docs, monkeypatch):
    monkeypatch.setattr(config, "RERANK_CANDIDATES", 2)
    found = all_models(lib, docs).search("the rent and the router")
    assert len(found.candidates) >= len(found.results) and len(found.results) <= 2


def test_pages_are_said_in_words():
    r = Result(1, 1, "/a.pdf", "a.pdf", "text", 0, 4, 4, 4, "Intro", False, 0.0)
    assert r.where() == "Page 4"
    r.page_end = 5
    assert r.where() == "Pages 4-5"


def test_search_reads_config_at_call_time(lib, docs, monkeypatch):
    """The eval's --set changes config; search must use the new value, not one copied at import."""
    monkeypatch.setattr(config, "RERANK_CANDIDATES", 1)
    assert len(all_models(lib, docs).search("the rent and the router").results) == 1
    assert search.config is config


def test_each_searchs_own_list_is_kept_with_its_scores(lib, docs):
    found = all_models(lib, docs).search("what is the deductible for my car?")
    assert set(found.lists) == {"keyword", "dense", "sparse"}
    for name, ranked in found.lists.items():
        assert ranked, name
        scores = [s for _, s in ranked]
        assert scores == sorted(scores, reverse=True), name  # (best first, higher is better)
    car = next(r.chunk_id for r in found.results if r.name == "car.md")
    assert found.lists["keyword"][0][0] == car


def test_score_fusion_blends_each_searchs_scores_scaled_to_0_1():
    from homedocs_server.search import fuse_scores

    # a: best in the first list by far, last in the second by a little; b: the reverse
    lists = [[(1, 10.0), (2, 1.0)], [(2, 0.9), (1, 0.89), (3, 0.1)]]
    assert fuse_scores(lists)[0] == 1  # (rank fusion would tie them)
    assert fuse_scores(lists, weights=[0.0, 1.0])[0] == 2
    assert fuse_scores([[(7, 3.0)], []]) == [7] and fuse_scores([[], []]) == []


def test_fusion_follows_the_setting(lib, docs, monkeypatch):
    s = all_models(lib, docs)
    seen = []
    monkeypatch.setattr(search, "fuse_scores", lambda lists, weights=None: seen.append("score") or [])
    monkeypatch.setattr(config, "FUSION", "score")
    assert s.search("deductible").results == [] and seen == ["score"]


def test_keyword_weights_for_name_heading_and_text(lib, tmp_path, monkeypatch):
    root = tmp_path / "w"
    root.mkdir()
    (root / "deductible.txt").write_text("Notes about the house and the garden and the deductible.\n")
    (root / "other.txt").write_text("The deductible is $500. The deductible applies per claim.\n")
    indexer.index_pass(lib, [str(root)], [])
    from homedocs_server import store

    def top():
        return store.keyword_search(lib.db, "deductible", 5, every=False)[0]["text"]

    monkeypatch.setattr(config, "KEYWORD_WEIGHTS", (0.0, 0.0, 1.0))
    assert top().startswith("The deductible is")
    monkeypatch.setattr(config, "KEYWORD_WEIGHTS", (20.0, 1.0, 1.0))
    assert top().startswith("Notes about")


def test_a_second_reranker_reorders_only_the_firsts_top(lib, docs, monkeypatch):
    class Reverse:
        """Prefers what the first re-ranker liked least."""

        key = "reverse"

        def __init__(self):
            self.seen = []

        def score(self, question, passages):
            self.seen.append(len(passages))
            return [-float(i) for i in range(len(passages))][::-1]

    monkeypatch.setattr(config, "RERANK2_TOP", 2)
    plain = ready(lib, docs, FakeEmbedder(), None, FakeReranker()).search("deductible car claim router wifi")
    second = Reverse()
    s = Searcher(lib, FakeEmbedder(), None, FakeReranker(), second)
    s.refresh()
    found = s.search("deductible car claim router wifi")
    a, b = plain.results[0].chunk_id, plain.results[1].chunk_id
    assert [r.chunk_id for r in found.results[:2]] == [b, a]  # (its top 2, the other way round)
    assert [r.chunk_id for r in found.results[2:]] == [r.chunk_id for r in plain.results[2:]]
    assert second.seen == [2] and "rerank2" in found.timings


def test_the_engine_takes_a_second_reranker(tmp_path, docs):
    from homedocs_server.engine import ROLES, Engine

    assert "rerank2" in ROLES
    e = Engine(tmp_path / "d2", [str(docs)], models={"dense": None, "sparse": None, "rerank": FakeReranker(),
                                                     "rerank2": FakeReranker(), "marker": None})  # fmt: skip
    assert e.searcher.reranker2 is e.models["rerank2"]
    e.close()


def test_search_keep_reranks_more(tmp_path):
    from fakes import FakeReranker

    from homedocs_server import config
    from homedocs_server.db import Library
    from homedocs_server.indexer import index_pass
    from homedocs_server.search import Searcher

    root = tmp_path / "docs"
    root.mkdir()
    for i in range(30):
        (root / f"note{i}.txt").write_text(f"Note {i}\n\nThe boiler note number {i} says check the boiler.\n")
    lib = Library(tmp_path / "data")
    index_pass(lib, [str(root)], [], lambda: False, lambda **k: None)
    s = Searcher(lib, reranker=FakeReranker())
    s.refresh()
    assert len(s.search("boiler").results) <= config.RERANK_CANDIDATES
    assert len(s.search("boiler", keep=28).results) == 28
    lib.close()
