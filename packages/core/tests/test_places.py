# SPDX-License-Identifier: Apache-2.0
from pathlib import Path

from home_core.places import Places


def test_folders_live_under_the_data_dir_and_are_created(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME_DATA_DIR", str(tmp_path))
    places = Places("homepix")
    assert places.data_dir == tmp_path / "homepix"
    assert places.data_dir.is_dir()
    assert places.tailscale_dir == tmp_path / "homepix" / "tailscale"
    assert places.tailscale_dir.is_dir()
    assert places.instance_file == tmp_path / "homepix" / "instance.json"


def test_without_the_override_it_uses_the_systems_data_folder(monkeypatch):
    monkeypatch.delenv("HOME_DATA_DIR", raising=False)
    monkeypatch.setattr("home_core.places.user_data_dir", lambda name, appauthor: f"/fake/{name}")
    assert Places.root_for("homepix") == Path("/fake/homepix")
