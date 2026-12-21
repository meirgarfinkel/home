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


def test_a_mac_copy_is_known_by_its_app_bundle(monkeypatch):
    exe = "/Applications/HomePix.app/Contents/MacOS/homepix"
    assert update.mac_bundle(exe) == update.Path("/Applications/HomePix.app")
    assert update.mac_bundle("/opt/homepix/homepix") is None
    monkeypatch.setattr(update.sys, "frozen", True, raising=False)
    monkeypatch.setattr(update.sys, "platform", "darwin")
    monkeypatch.setattr(update.sys, "executable", exe)
    monkeypatch.delenv("APPIMAGE", raising=False)
    assert update.install_kind() == "mac"


def test_a_mac_takes_the_disk_image_and_its_own_sha256_list(tmp_path):
    dmg = b"the new disk image"
    good = hashlib.sha256(dmg).hexdigest()
    releases = [release("homepix-0.2.0", ["HomePix-0.2.0-arm64.dmg", "SHA256SUMS.mac"])]

    def get(url, timeout=30):
        if url == update.RELEASES:
            return io.BytesIO(json.dumps(releases).encode())
        if url.endswith("SHA256SUMS.mac"):
            return io.BytesIO(f"{good}  HomePix-0.2.0-arm64.dmg\n".encode())
        return io.BytesIO(dmg)

    u = update.Updater("homepix", "HomePix", "0.1.0", "mac", tmp_path / "updates", get=get)
    offer = u.check()
    assert offer.path.name == "HomePix-0.2.0-arm64.dmg" and offer.path.read_bytes() == dmg and u.quits


def test_a_mac_update_waits_for_this_copy_then_replaces_the_app(tmp_path, monkeypatch):
    started = []
    monkeypatch.setattr(update.subprocess, "Popen", lambda args, **kw: started.append(args))
    update.apply_mac(tmp_path / "HomePix-0.2.0-arm64.dmg", update.Path("/Applications/HomePix.app"), "HomePix")
    args = started[0]
    assert args[:3] == ["/bin/sh", "-c", update.MAC_SCRIPT]
    dmg = str(tmp_path / "HomePix-0.2.0-arm64.dmg")
    assert args[4:] == [str(update.os.getpid()), dmg, "/Applications/HomePix.app", "HomePix"]


def test_a_copy_run_from_source_learns_the_newest_release():
    releases = [
        {"tag_name": "homepix-0.2.0", "assets": []},
        {"tag_name": "homepix-android-0.9", "assets": []},
        {"tag_name": "homepix-0.3.0", "prerelease": True, "assets": []},
        {"tag_name": "homepix-0.1.0", "assets": []},
    ]
    get = lambda url, timeout=30: io.BytesIO(json.dumps(releases).encode())  # noqa: E731
    assert update.newest_release("homepix", get) == "0.2.0"
    assert update.newest_release("homedocs", get) is None


def test_each_linux_file_is_for_its_machine():
    assert update.asset_name("homepix", "HomePix", "0.2.0", "appimage", "x86_64") == "HomePix-0.2.0-x86_64.AppImage"
    assert update.asset_name("homepix", "HomePix", "0.2.0", "appimage", "aarch64") == "HomePix-0.2.0-aarch64.AppImage"
    assert update.asset_name("homepix", "HomePix", "0.2.0", "deb", "x86_64") == "homepix_0.2.0_amd64.deb"
    assert update.asset_name("homepix", "HomePix", "0.2.0", "deb", "aarch64") == "homepix_0.2.0_arm64.deb"
    assert update.asset_name("homepix", "HomePix", "0.2.0", "mac", "arm64") == "HomePix-0.2.0-arm64.dmg"
    assert update.sums_name("appimage", "x86_64") == "SHA256SUMS"
    assert update.sums_name("deb", "aarch64") == "SHA256SUMS.arm64"
    assert update.sums_name("mac", "arm64") == "SHA256SUMS.mac"


def test_an_arm_computer_takes_the_arm_file_and_its_own_sha256_list(tmp_path):
    releases = [release("homepix-0.2.0", ["HomePix-0.2.0-x86_64.AppImage", "SHA256SUMS",
                                          "HomePix-0.2.0-aarch64.AppImage", "SHA256SUMS.arm64"])]  # fmt: skip
    get = fake_get(releases=releases)
    sums = f"{GOOD}  HomePix-0.2.0-aarch64.AppImage\n"
    real = get

    def arm_get(url, timeout=30):
        return io.BytesIO(sums.encode()) if url.endswith("SHA256SUMS.arm64") else real(url, timeout)

    u = update.Updater("homepix", "HomePix", "0.1.0", "appimage", tmp_path / "u", get=arm_get, machine_name="aarch64")
    assert u.check().path.name == "HomePix-0.2.0-aarch64.AppImage"


def test_a_deb_without_a_screen_is_updated_by_hand(tmp_path, monkeypatch):
    opened = []
    monkeypatch.setattr(update.subprocess, "Popen", lambda args, **kw: opened.append(args))
    monkeypatch.setattr(update, "headless", lambda: True)
    u = update.Updater("homepix", "HomePix", "0.1.0", "deb", tmp_path / "u")
    u.offer = update.Offer("0.2.0", tmp_path / "u" / "homepix_0.2.0_arm64.deb")
    assert u.by_hand == f"sudo apt install {tmp_path / 'u' / 'homepix_0.2.0_arm64.deb'}"
    u.apply()
    assert opened == []
    monkeypatch.setattr(update, "headless", lambda: False)
    assert u.by_hand is None
