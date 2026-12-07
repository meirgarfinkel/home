# SPDX-License-Identifier: AGPL-3.0-or-later
# The AppImage puts HomePix in the applications menu, pointing at itself wherever it is.
import os

from PIL import Image

from homepix_server import menu_entry


def setup(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))
    icon = tmp_path / "icon.png"
    Image.new("RGBA", (8, 8)).save(icon)
    return icon, tmp_path / "data", tmp_path / "share" / "applications" / "homepix.desktop"


def test_written_once(tmp_path, monkeypatch):
    icon, data, entry = setup(tmp_path, monkeypatch)
    menu_entry.write("/home/ann/Apps/HomePix-x86_64.AppImage", icon, data)
    text = entry.read_text()
    assert "Name=HomePix\n" in text and "Categories=Graphics;Photography;Viewer;\n" in text
    assert f"Icon={data / 'homepix-icon.png'}\n" in text and (data / "homepix-icon.png").is_file()
    os.utime(entry, (1, 1))
    menu_entry.write("/home/ann/Apps/HomePix-x86_64.AppImage", icon, data)
    assert entry.stat().st_mtime == 1


def test_moved_appimage_rewrites(tmp_path, monkeypatch):
    icon, data, entry = setup(tmp_path, monkeypatch)
    menu_entry.write("/home/ann/Apps/HomePix-x86_64.AppImage", icon, data)
    menu_entry.write("/home/ann/Downloads/HomePix-x86_64.AppImage", icon, data)
    text = entry.read_text()
    assert "Exec=/home/ann/Downloads/HomePix-x86_64.AppImage\n" in text
    assert "TryExec=/home/ann/Downloads/HomePix-x86_64.AppImage\n" in text


def test_path_with_spaces_quoted(tmp_path, monkeypatch):
    icon, data, entry = setup(tmp_path, monkeypatch)
    menu_entry.write("/home/ann/My Apps/HomePix-x86_64.AppImage", icon, data)
    assert 'Exec="/home/ann/My Apps/HomePix-x86_64.AppImage"\n' in entry.read_text()


def test_unwritable_is_quiet(tmp_path, monkeypatch):
    icon, data, entry = setup(tmp_path, monkeypatch)
    (tmp_path / "share").write_text("not a folder")  # nowhere to write
    menu_entry.write("/home/ann/Apps/HomePix-x86_64.AppImage", icon, data)
    assert not entry.exists()
