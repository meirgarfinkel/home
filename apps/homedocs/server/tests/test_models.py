# SPDX-License-Identifier: AGPL-3.0-or-later
"""The models: every candidate described and licensed for redistribution, the fakes keeping the real ones'
interfaces, a missing model said plainly, and (once downloaded) each real one doing its job."""

import numpy as np
import pytest
from fakes import FakeEmbedder, FakeMarker, FakeReranker, FakeSparse

from homedocs_server import models
from homedocs_server.models import CANDIDATES, ModelMissing, load


def ready(key):
    spec = CANDIDATES.get(key)
    return spec is not None and spec.ready()


def test_every_candidate_is_permissively_licensed_and_pinned():
    assert {s.role for s in CANDIDATES.values()} == {"dense", "sparse", "rerank", "marker"}
    for spec in CANDIDATES.values():
        assert spec.licence in {"apache-2.0", "mit"}, spec.key
        assert spec.revision and spec.files, spec.key
        assert all(len(sha) == 64 for sha in spec.files.values()), spec.key


def test_a_model_not_downloaded_says_so(tmp_path, monkeypatch):
    monkeypatch.setenv("HOMEDOCS_MODELS", str(tmp_path))
    spec = next(iter(CANDIDATES.values()))
    assert not spec.ready()
    with pytest.raises(ModelMissing):
        load(spec)


def test_the_fakes_keep_the_interfaces():
    texts = ["Monthly rent is $1,850, due on the 1st.", "The dishwasher's filter twists out."]
    e = FakeEmbedder()
    vecs = e.embed(texts)
    assert vecs.shape == (2, e.dim) and vecs.dtype == np.float32
    assert np.allclose(np.linalg.norm(vecs, axis=1), 1)
    assert e.embed_question("rent").shape == (e.dim,)

    s = FakeSparse()
    (doc,) = s.encode(["Wages, tips, other compensation"])
    assert set(s.query("income")) & set(doc)  # the fake's synonym: income -> wages

    assert len(FakeReranker().score("rent", texts)) == 2

    spans = FakeMarker().mark("How much is the monthly rent?", texts)
    assert len(spans) == 2
    (start, end, score), *_ = spans[0]
    assert 0 <= start < end <= len(texts[0]) and score > 0


@pytest.mark.skipif(not ready("arctic-xs-int8"), reason="arctic-xs not downloaded (tools/fetch_models.py)")
def test_the_embedder_puts_like_with_like():
    e = load(CANDIDATES["arctic-xs-int8"])
    q = e.embed_question("monthly rent")
    a, b = e.embed(["Rent is due each month.", "The dishwasher's filter twists out."])
    assert float(q @ a) > float(q @ b) + 0.1


@pytest.mark.skipif(not ready("os-doc-v3-distill"), reason="the sparse model not exported (tools/export_onnx.py)")
def test_the_word_expander_links_income_and_wages():
    s = load(CANDIDATES["os-doc-v3-distill"])
    (doc,) = s.encode(["Wages, tips, other compensation"])
    assert doc and max(doc.values()) > 0
    q = s.query("What was my income?")
    assert sum(w * doc.get(t, 0.0) for t, w in q.items()) > 0


@pytest.mark.skipif(not ready("minilm-l6-int8"), reason="the re-ranker not downloaded")
def test_the_reranker_prefers_the_answer():
    r = load(CANDIDATES["minilm-l6-int8"])
    good, bad = r.score("How much is my monthly rent?", ["Monthly rent is $1,850.", "The filter twists out."])
    assert good > bad


@pytest.mark.skipif(not ready("verbatim-v2"), reason="the marker not exported")
def test_the_marker_marks_the_rent():
    m = load(CANDIDATES["verbatim-v2"])
    text = "The lease starts on June 1. Monthly rent is $1,850, due on the 1st. Pets need approval."
    (spans,) = m.mark("How much is my monthly rent?", [text])
    assert any("$1,850" in text[s:e] for s, e, _ in spans)


def test_threads_is_at_least_one():
    assert models.threads(0.01) >= 1


@pytest.mark.skipif(not ready("minilm-l6-int8"), reason="the re-ranker not downloaded")
def test_onnx_runtime_telemetry_is_off(monkeypatch):
    """ONNX Runtime reports usage to Microsoft unless told not to; homedocs never sends anything."""
    import onnxruntime as ort

    calls = []
    monkeypatch.setattr(ort, "disable_telemetry_events", lambda: calls.append(1))
    load(CANDIDATES["minilm-l6-int8"])
    assert calls
