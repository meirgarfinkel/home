# SPDX-License-Identifier: AGPL-3.0-or-later
# Sourced by the packaging scripts: reads one app's entry from apps.json into shell variables (APP, NAME, PORT,
# MODULE, PROJECT, WEB, SERVER_DIR, WEB_DIST, ICON, COMMENT, CATEGORIES, SECTION, WINDOWS_ID, GO2RTC (yes for an app that runs go2rtc), DATA as lines),
# and the folders: REPO, PACK (this folder), WORK (build/<app>), OUT (dist/<app>, the bundle at OUT/<app>).
PACK="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "$PACK/../.." && pwd)"
APP="${1:?the app: homepix, homedocs or homeview}"
GO2RTC=""
eval "$(python3 - "$PACK/apps.json" "$APP" <<'PY'
import json, shlex, sys
apps = json.load(open(sys.argv[1]))
if sys.argv[2] not in apps:
    sys.exit(f"no app {sys.argv[2]!r} in apps.json")
a = apps[sys.argv[2]]
for key, value in a.items():
    if key != "data":
        print(f"{key.upper()}={shlex.quote(str(value))}")
print(f"DATA={shlex.quote(chr(10).join(a['data']))}")
PY
)"
WORK="$PACK/build/$APP"
OUT="$PACK/dist/$APP"
