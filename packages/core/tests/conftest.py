# SPDX-License-Identifier: Apache-2.0
import pytest


@pytest.fixture(autouse=True)
def a_desktop(monkeypatch):
    """Tests run as on a computer with a desktop unless they say otherwise (CI has none: that's headless)."""
    monkeypatch.setenv("DISPLAY", ":0")
    monkeypatch.delenv("WAYLAND_DISPLAY", raising=False)
