# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tests run with this folder on the path, so `synthetic` imports as a module."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def own_recycle_bin(tmp_path, monkeypatch):
    """On Windows, every test's Recycle Bin is a folder of its own (as XDG_DATA_HOME is its Trash on Linux): never the
    test machine's."""
    monkeypatch.setenv("HOMEPIX_RECYCLE_BIN", str(tmp_path / "bin"))
