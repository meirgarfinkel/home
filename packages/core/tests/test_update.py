# SPDX-License-Identifier: Apache-2.0
import hashlib
import io
import json

import pytest

from home_core import launch, update

FILE = b"the new AppImage"
GOOD = hashlib.sha256(FILE).hexdigest()


def release(tag, assets=(), **kw):
    return {"tag_name": tag, "assets": [{"name": n, "browser_download_url": f"https://dl/{n}"} for n in assets], **kw}


RELEASES = [
    release("homepix-android-0.9"),
    release("homedocs-9.0.0"),
    release("homepix-0.3.0", prerelease=True),
    release("homepix-0.2.0", ["HomePix-0.2.0-x86_64.AppImage", "SHA256SUMS"]),
    release("homepix-0.1.1"),
]


def fake_get(sums=f"{GOOD}  HomePix-0.2.0-x86_64.AppImage\n", releases=RELEASES, body=FILE):
    got = []

    def get(url, timeout=30):
        got.append(url)
        if url == update.RELEASES:
            return io.BytesIO(json.dumps(releases).encode())
        if url.endswith("SHA256SUMS"):
            return io.BytesIO(sums.encode())
        return io.BytesIO(body)

    get.got = got
    return get


def updater(tmp_path, get, version="0.1.0"):
    return update.Updater("homepix", "HomePix", version, "appimage", tmp_path / "updates", get=get)


def test_the_newest_of_this_app_only():
    assert update.newest(RELEASES, "homepix", "0.1.0")[0] == "0.2.0"  # (not the phone app, homedocs, a pre-release)
    assert update.newest(RELEASES, "homepix", "0.2.0") is None
    assert update.newest(RELEASES, "homepix", "0.10.0") is None  # (numbers, not text: 0.10 > 0.2)


def test_a_checked_download_is_offered(tmp_path):
    changed = []
    u = updater(tmp_path, fake_get())
    u.on_change = lambda: changed.append(1)
    offer = u.check()
    assert offer.version == "0.2.0" and offer.path.read_bytes() == FILE
    assert u.label == "Update to HomePix 0.2.0" and changed == [1] and u.quits


def test_a_file_that_doesnt_match_its_sha256_is_not_offered(tmp_path):
    u = updater(tmp_path, fake_get(body=b"something else"))
    with pytest.raises(ValueError, match="SHA-256"):
        u.check()
    assert u.offer is None and not list((tmp_path / "updates").iterdir())


def test_no_file_for_this_system_no_offer(tmp_path):
    assert updater(tmp_path, fake_get(sums=f"{GOOD}  homepix_0.2.0_amd64.deb\n")).check() is None


def test_up_to_date_downloads_nothing(tmp_path):
    get = fake_get()
    assert updater(tmp_path, get, version="0.2.0").check() is None
    assert get.got == [update.RELEASES]


def test_an_appimage_is_replaced_where_it_lies(tmp_path, monkeypatch):
    started = []
    monkeypatch.setattr(update.subprocess, "Popen", lambda args, **kw: started.append(args))
    old = tmp_path / "Apps" / "HomePix.AppImage"
    old.parent.mkdir()
    old.write_bytes(b"old")
    new = tmp_path / "new.AppImage"
    new.write_bytes(FILE)
    update.apply_appimage(new, old)
    assert old.read_bytes() == FILE and old.stat().st_mode & 0o111
    assert started and started[0][-1] == str(old)


def test_from_source_there_is_no_update_check(monkeypatch):
    monkeypatch.delattr(update.sys, "frozen", raising=False)
    assert update.current_version() == "" and update.install_kind() is None


def test_start_with_this_computer_uses_the_appimages_own_path(monkeypatch):
    monkeypatch.setenv("APPIMAGE", "/home/ann/Apps/HomePix.AppImage")
    assert launch.start_command("homepix_server") == ["/home/ann/Apps/HomePix.AppImage", launch.AT_LOGIN]
