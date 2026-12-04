# SPDX-License-Identifier: AGPL-3.0-or-later
"""The search API: groups in the timeline's shape, for every visitor on the tailnet."""

import zlib

import numpy as np
import pytest
from starlette.testclient import TestClient
from synthetic import make_library
from test_api_timeline import OWNER, PORT, TAILNET, VISITOR, StubHelper

from home_core.helper import HelperStatus
from home_core.launch import LaunchContext
from home_core.places import Places
from homepix_server.app import create_app
from homepix_server.db import FaceRow, Index
from homepix_server.indexer import Indexer
from homepix_server.search.engine import Search


class FakeText:
    def phrase(self, text):
        v = np.zeros(512, np.float32)
        v[zlib.crc32(text.encode()) % 512] = 1
        return v


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("search-api")
    make_library(tmp / "Pictures", 30, seed=8)
    index = Index(tmp / "data" / "index.db")
    indexer = Indexer(index, tmp / "data" / "thumbs")
    indexer.add_folder(tmp / "Pictures")
    indexer.run_pass()
    cands = index.search_candidates([], "1", [])
    ann = index.person_id("Ann Lee")
    index.add_faces([FaceRow(c.fingerprint, 0, 0, 1, 1, 1, None, ann, 0, 0, None) for c in cands[:2]])
    rng = np.random.default_rng(0)
    slot = zlib.crc32(b"boat") % 512
    pairs = []
    for i, c in enumerate(cands):
        v = rng.standard_normal(512).astype(np.float32) * 0.03
        v[slot] = 0.5 if i == 0 else rng.uniform(-0.01, 0.01)
        pairs.append((c.fingerprint, v.astype(np.float16).tobytes()))
    index.put_vectors(pairs)
    return index, indexer, cands


def client(built):
    index, indexer, _ = built
    ctx = LaunchContext(
        places=Places("homepix"), helper=StubHelper(HelperStatus("ready", url=f"https://{TAILNET}")),
        secret="s", port=PORT, tailnet_host=lambda: TAILNET,
    )  # fmt: skip
    app = create_app(
        ctx, None, index=index, indexer=indexer, thumbs_dir=indexer.thumbs_dir, search=Search(index, FakeText)
    )
    return TestClient(app, client=("127.0.0.1", 50000))


@pytest.fixture(autouse=True)
def data_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME_DATA_DIR", str(tmp_path))


def test_search_returns_groups_in_the_timelines_shape(built):
    _, _, cands = built
    body = client(built).get("/api/search", params={"q": "ann lee boat"}, headers=OWNER).json()
    assert body["parts"] == ["Ann Lee", '"boat"']
    assert body["total"] == 1 and body["problem"] is None and body["nothing"] is None
    (group,) = body["groups"]
    assert group["key"] == "matches" and group["title"] is None
    assert group["ids"] == [cands[0].id] and group["fingerprints"] == [cands[0].fingerprint]
    assert len(group["kinds"]) == 1 and len(group["shapes"]) == 2
    assert body["reading"] == {"done": len(cands), "total": len(cands)}


def test_nothing_found_and_which_are_given(built):
    c = client(built)
    assert c.get("/api/search", params={"q": "ann lee 1990"}, headers=OWNER).json()["nothing"] == (
        "No photos of Ann Lee in 1990."
    )
    assert c.get("/api/search", params={"q": "ann lee"}, headers=OWNER).json()["which"] == []


def test_an_empty_search_is_refused(built):
    r = client(built).get("/api/search", params={"q": "  "}, headers=OWNER)
    assert r.status_code == 400 and r.json()["detail"] == "Type something to search for."


def test_a_phone_visitor_can_search(built):
    r = client(built).get("/api/search", params={"q": "ann lee"}, headers=VISITOR)
    assert r.status_code == 200 and r.json()["total"] == 2
