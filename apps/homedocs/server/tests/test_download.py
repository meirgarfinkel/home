# SPDX-License-Identifier: AGPL-3.0-or-later
"""The model download: whole files checked by sha256, resumed from a part file, progress and errors reported."""

import hashlib
import io
import time
import urllib.request

import pytest

from homedocs_server import download, models


def spec_in(tmp_path, data: bytes):
    digest = hashlib.sha256(data).hexdigest()
    return models.ModelSpec(
        key="test-model", role="dense", repo="Ann/Lee", revision="r1", files={"m.bin": digest},
        onnx="m.bin", licence="mit",
    ), digest  # fmt: skip


def test_fetch_checks_the_sha256_and_reports_bytes(tmp_path, monkeypatch):
    data = b"x" * 5000
    spec, digest = spec_in(tmp_path, data)
    monkeypatch.setattr(models, "models_dir", lambda: tmp_path)
    fake_hub(monkeypatch, data)
    seen = []
    path = download.fetch(spec, "m.bin", digest, len(data), seen.append)
    assert path.read_bytes() == data and sum(seen) == len(data)


def test_a_bad_checksum_is_deleted_and_says_so(tmp_path, monkeypatch):
    data = b"x" * 10
    spec, _ = spec_in(tmp_path, data)
    monkeypatch.setattr(models, "models_dir", lambda: tmp_path)
    fake_hub(monkeypatch, data)
    with pytest.raises(download.DownloadError, match="sha256"):
        download.fetch(spec, "m.bin", "0" * 64, len(data))
    assert not (spec.folder / "m.bin.part").exists()


def test_downloader_finishes_and_calls_back(tmp_path, monkeypatch):
    data = b"hello model"
    spec, digest = spec_in(tmp_path, data)
    monkeypatch.setattr(models, "models_dir", lambda: tmp_path)
    monkeypatch.setattr(download, "hub_files", lambda s: {"m.bin": (len(data), digest)})
    fake_hub(monkeypatch, data)
    called = []
    d = download.Downloader([spec], on_done=lambda: called.append(True))
    assert d.start() is True
    for _ in range(200):
        if d.status()["state"] != "downloading":
            break
        time.sleep(0.01)
    assert d.status()["state"] == "done" and called == [True]


def fake_hub(monkeypatch, data: bytes) -> None:
    """urlopen gives the bytes whole, as a server that sends the whole file (status 200)."""

    class Reply(io.BytesIO):
        status = 200

    monkeypatch.setattr(urllib.request, "urlopen", lambda req, timeout=None: Reply(data))
