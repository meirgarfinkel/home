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
