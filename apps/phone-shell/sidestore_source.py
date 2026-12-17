# SPDX-License-Identifier: AGPL-3.0-or-later
"""Adds an iPhone app's release to its SideStore source (apps/<app>/phone/ios/sidestore-source.json, newest first).

SideStore reads each source from GitHub's main branch and offers each new version as an update in My Apps. The version,
bundle identifier and lowest iOS come from the .ipa itself, so the source always matches what it downloads.

    python3 apps/phone-shell/sidestore_source.py homeplay path/to/HomePlay.ipa "What changed"
    python3 apps/phone-shell/sidestore_source.py homepix path/to/HomePix.ipa "What changed"

Run it for each `<app>-ios-<version>` release, with that release's own .ipa, and commit the source with it.
"""

import datetime
import hashlib
import json
import pathlib
import plistlib
import sys
import zipfile

APPS_DIR = pathlib.Path(__file__).parent.parent
REPO = "https://github.com/meirgarfinkel/home"
RAW_MAIN = "https://raw.githubusercontent.com/meirgarfinkel/home/main"

# What SideStore shows for each app.
APPS = {
    "homeplay": {
        "name": "HomePlay",
        "subtitle": "Music: web playlists, radio and liked songs",
        "description": "HomePlay plays YouTube Music's songs and playlists, a song's radio, and your liked songs.",
        "category": "entertainment",
    },
    "homepix": {
        "name": "HomePix",
        "subtitle": "Your photos, sent to HomePix on your computer",
        "description": (
            "HomePix's iPhone app pairs with HomePix on your own computer, sends it your photos and videos, and "
            "shows your library from it."
        ),
        "category": "photo-video",
    },
}


def source_path(app: str) -> pathlib.Path:
    return APPS_DIR / app / "phone" / "ios" / "sidestore-source.json"


def info(ipa: pathlib.Path) -> dict:
    with zipfile.ZipFile(ipa) as z:
        plists = [n for n in z.namelist() if n.startswith("Payload/") and n.endswith(".app/Info.plist")]
        name = next(n for n in plists if n.count("/") == 2)
        return plistlib.loads(z.read(name))


def empty(app: str) -> dict:
    name = APPS[app]["name"]
    raw = f"{RAW_MAIN}/apps/{app}/phone/ios"
    return {
        "name": name,
        "identifier": f"app.{app}.source",
        "sourceURL": f"{raw}/sidestore-source.json",
        "subtitle": f"{name}'s iPhone app",
        "description": f"Each release of {name} for iPhone, so SideStore can install and update it.",
        "iconURL": f"{raw}/{name}/Assets.xcassets/AppIcon.appiconset/icon-1024.png",
        "website": REPO,
        "apps": [],
        "news": [],
    }


def add(app: str, ipa: pathlib.Path, notes: str, today: datetime.date) -> dict:
    meta = APPS[app]
    plist = info(ipa)
    data = ipa.read_bytes()
    version = plist["CFBundleShortVersionString"]
    entry = {
        "version": version,
        "buildVersion": plist["CFBundleVersion"],
        "date": today.isoformat(),
        "localizedDescription": notes,
        "downloadURL": f"{REPO}/releases/download/{app}-ios-{version}/{meta['name']}.ipa",
        "size": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "minOSVersion": plist.get("MinimumOSVersion", "16.0"),
    }
    path = source_path(app)
    source = json.loads(path.read_text()) if path.exists() else empty(app)
    if not source["apps"]:
        source["apps"].append(
            {
                "name": meta["name"],
                "bundleIdentifier": plist["CFBundleIdentifier"],
                "developerName": meta["name"],
                "subtitle": meta["subtitle"],
                "localizedDescription": meta["description"],
                "iconURL": source["iconURL"],
                "tintColor": "#AD552B",
                "category": meta["category"],
                "versions": [],
            }
        )
    entry_app = source["apps"][0]
    if entry_app["bundleIdentifier"] != plist["CFBundleIdentifier"]:
        sys.exit(f"This .ipa is {plist['CFBundleIdentifier']}, the source's app is {entry_app['bundleIdentifier']}")
    entry_app["versions"] = [entry] + [v for v in entry_app["versions"] if v["version"] != version]
    return source


if __name__ == "__main__":
    if len(sys.argv) != 4 or sys.argv[1] not in APPS:
        sys.exit(__doc__)
    app, ipa, notes = sys.argv[1], pathlib.Path(sys.argv[2]), sys.argv[3]
    result = add(app, ipa, notes, datetime.date.today())
    source_path(app).write_text(json.dumps(result, indent=2) + "\n")
    print(f"{source_path(app)}: {APPS[app]['name']} {result['apps'][0]['versions'][0]['version']}")
