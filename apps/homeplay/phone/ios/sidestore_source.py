# SPDX-License-Identifier: AGPL-3.0-or-later
"""Adds a HomePlay.ipa release to SideStore's source for HomePlay (sidestore-source.json, newest first).

SideStore reads the source from GitHub's main branch and offers each new version as an update in My Apps. The version,
bundle identifier and lowest iOS come from the .ipa itself, so the source always matches what it downloads.

    python3 apps/homeplay/phone/ios/sidestore_source.py path/to/HomePlay.ipa "What changed"

Run it for each `homeplay-ios-<version>` release, with that release's own .ipa, and commit the source with it.
"""

import datetime
import hashlib
import json
import pathlib
import plistlib
import sys
import zipfile

HERE = pathlib.Path(__file__).parent
SOURCE = HERE / "sidestore-source.json"
REPO = "https://github.com/meirgarfinkel/home"
RAW = "https://raw.githubusercontent.com/meirgarfinkel/home/main/apps/homeplay/phone/ios"


def info(ipa: pathlib.Path) -> dict:
    with zipfile.ZipFile(ipa) as z:
        plists = [n for n in z.namelist() if n.startswith("Payload/") and n.endswith(".app/Info.plist")]
        name = next(n for n in plists if n.count("/") == 2)
        return plistlib.loads(z.read(name))


def empty() -> dict:
    return {
        "name": "HomePlay",
        "identifier": "app.homeplay.source",
        "sourceURL": f"{RAW}/sidestore-source.json",
        "subtitle": "HomePlay's iPhone app",
        "description": "Each release of HomePlay for iPhone, so SideStore can install and update it.",
        "iconURL": f"{RAW}/HomePlay/Assets.xcassets/AppIcon.appiconset/icon-1024.png",
        "website": REPO,
        "apps": [],
        "news": [],
    }


def add(ipa: pathlib.Path, notes: str, today: datetime.date) -> dict:
    plist = info(ipa)
    data = ipa.read_bytes()
    version = plist["CFBundleShortVersionString"]
    entry = {
        "version": version,
        "buildVersion": plist["CFBundleVersion"],
        "date": today.isoformat(),
        "localizedDescription": notes,
        "downloadURL": f"{REPO}/releases/download/homeplay-ios-{version}/HomePlay.ipa",
        "size": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "minOSVersion": plist.get("MinimumOSVersion", "16.0"),
    }
    source = json.loads(SOURCE.read_text()) if SOURCE.exists() else empty()
    if not source["apps"]:
        source["apps"].append(
            {
                "name": "HomePlay",
                "bundleIdentifier": plist["CFBundleIdentifier"],
                "developerName": "HomePlay",
                "subtitle": "Music: web playlists, radio and liked songs",
                "localizedDescription": (
                    "HomePlay plays YouTube Music's songs and playlists, a song's radio, and your liked songs."
                ),
                "iconURL": source["iconURL"],
                "tintColor": "#AD552B",
                "category": "entertainment",
                "versions": [],
            }
        )
    app = source["apps"][0]
    if app["bundleIdentifier"] != plist["CFBundleIdentifier"]:
        sys.exit(f"This .ipa is {plist['CFBundleIdentifier']}, the source's app is {app['bundleIdentifier']}")
    app["versions"] = [entry] + [v for v in app["versions"] if v["version"] != version]
    return source


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    result = add(pathlib.Path(sys.argv[1]), sys.argv[2], datetime.date.today())
    SOURCE.write_text(json.dumps(result, indent=2) + "\n")
    print(f"{SOURCE}: HomePlay {result['apps'][0]['versions'][0]['version']}")
