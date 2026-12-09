# SPDX-License-Identifier: AGPL-3.0-or-later
"""The search model: downloaded once with its checksums checked, then offline."""

import hashlib
import io
from pathlib import Path

import numpy as np
import platformdirs
import pytest
from PIL import Image

from homepix_server.search import model
from homepix_server.search.model import ModelMissing, ensure_models

REAL_MODELS = Path(platformdirs.user_data_dir("homepix")) / "models"
real = pytest.mark.skipif(not (REAL_MODELS / "clip_text.onnx").exists(), reason="the model files aren't here")


def fake_files(monkeypatch, content: bytes, sha: str | None = None):
    monkeypatch.setitem(model.MODELS, "x.bin", ("https://example.invalid/x", len(content),
                        sha or hashlib.sha256(content).hexdigest()))  # fmt: skip
    calls = []

    def urlopen(req, timeout, context):
        calls.append(req.full_url)
        return io.BytesIO(content)

    monkeypatch.setattr(model.urllib.request, "urlopen", urlopen)
    return calls


def test_a_file_is_downloaded_once_and_checked(tmp_path, monkeypatch):
    calls = fake_files(monkeypatch, b"abc")
    ensure_models(tmp_path, ["x.bin"])
    ensure_models(tmp_path, ["x.bin"])
    assert (tmp_path / "x.bin").read_bytes() == b"abc" and len(calls) == 1


def test_a_file_with_the_wrong_checksum_is_refused(tmp_path, monkeypatch):
    fake_files(monkeypatch, b"abc", sha="0" * 64)
    with pytest.raises(ModelMissing):
        ensure_models(tmp_path, ["x.bin"])
    assert list(tmp_path.iterdir()) == []


def test_no_network_is_model_missing(tmp_path, monkeypatch):
    fake_files(monkeypatch, b"abc")

    def offline(*a, **k):
        raise OSError("no network")

    monkeypatch.setattr(model.urllib.request, "urlopen", offline)
    with pytest.raises(ModelMissing, match="no network"):
        ensure_models(tmp_path, ["x.bin"])


@real
def test_the_tokenizer_reads_a_phrase_as_clip_does():
    from homepix_server.search.tokens import ClipTokenizer

    ids = ClipTokenizer(REAL_MODELS / "clip_tokenizer.json").encode("a photo of a boat")
    assert ids[0] == 49406 and ids[-1] == 49407 and len(ids) == 7


@real
def test_a_red_square_is_closer_to_red_than_to_a_dog():
    img = Image.new("RGB", (256, 256), (220, 20, 20))
    v = model.ImageModel(REAL_MODELS).embed(img)
    text = model.TextModel(REAL_MODELS)
    assert v.shape == (512,) and abs(float(np.linalg.norm(v)) - 1) < 1e-3
    assert float(text.phrase("red") @ v) > float(text.phrase("a dog") @ v)


def test_onnx_runtime_telemetry_is_off():
    """ONNX Runtime (1.32) reports usage to Microsoft on a timer, and disable_telemetry_events() doesn't stop
    it; ORT_DISABLE_TELEMETRY, set before it loads, does. (A fresh process: another package's tests may have set
    it in this one.)"""
    import subprocess
    import sys

    code = "import os, homepix_server; print(os.environ.get('ORT_DISABLE_TELEMETRY'))"
    env = {k: v for k, v in __import__("os").environ.items() if k != "ORT_DISABLE_TELEMETRY"}
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env, check=True)
    assert out.stdout.strip() == "1"
