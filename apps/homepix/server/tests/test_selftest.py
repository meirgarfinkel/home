# SPDX-License-Identifier: AGPL-3.0-or-later
# --self-test: what the downloads' checks run, never touching the person's own data folder.
import json
import shutil
import sys
from pathlib import Path

import pytest

from home_core.places import Places
from homepix_server import bundle, selftest

FAKE = str(Path(__file__).resolve().parents[4] / "packages" / "core" / "tests" / "fake_helper.py")

needs_page = pytest.mark.skipif(not (bundle.web_dir() / "index.html").is_file(), reason="the web page isn't built")
needs_exiftool = pytest.mark.skipif(shutil.which("exiftool") is None, reason="no ExifTool here")


@pytest.fixture(autouse=True)
def fake_helper(monkeypatch):
    monkeypatch.delenv("HOME_DATA_DIR", raising=False)
    monkeypatch.setenv("HOME_HELPER_COMMAND", json.dumps([sys.executable, FAKE]))


@needs_page
@needs_exiftool
def test_selftest_passes_from_source(capsys):
    assert selftest.run() == 0
    assert capsys.readouterr().out.rstrip().endswith("SELF-TEST OK")


@needs_page
def test_selftest_reports_missing_exiftool(monkeypatch, capsys):
    monkeypatch.setenv("HOMEPIX_EXIFTOOL", "/nonexistent/exiftool")
    assert selftest.run() == 1
    assert "SELF-TEST FAILED: exiftool" in capsys.readouterr().out


def test_selftest_reports_a_failing_helper(monkeypatch, capsys):
    monkeypatch.setenv("HOME_HELPER_COMMAND", json.dumps([sys.executable, FAKE, "exit:3"]))
    assert selftest.run() == 1
    assert "SELF-TEST FAILED: helper" in capsys.readouterr().out


def test_selftest_never_uses_real_data(monkeypatch):
    real = Places.root_for("homepix")
    seen = []
    monkeypatch.setattr(selftest, "_checks", lambda: [("where", lambda: seen.append(Places.root_for("homepix")))])
    assert selftest.run() == 0
    assert seen and seen[0] != real and "homepix-selftest" in str(seen[0])


@needs_page
@needs_exiftool
def test_selftest_given_a_data_folder_not_made_yet(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("HOME_DATA_DIR", str(tmp_path / "not yet"))
    assert selftest.run() == 0, capsys.readouterr().out


def test_without_a_console_the_report_goes_to_the_log_file(tmp_path, monkeypatch):
    """A built Windows program has no console (sys.stdout is None): the report goes to HOMEPIX_SELFTEST_LOG."""
    log = tmp_path / "selftest.log"
    monkeypatch.setenv("HOMEPIX_SELFTEST_LOG", str(log))
    monkeypatch.setattr(sys, "stdout", None)
    monkeypatch.setattr(selftest, "_checks", lambda: [("nothing", lambda: None)])
    assert selftest.run() == 0
    assert log.read_text().splitlines() == ["ok: nothing", "SELF-TEST OK"]
