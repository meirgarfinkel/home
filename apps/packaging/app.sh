# SPDX-License-Identifier: AGPL-3.0-or-later
# Sourced by the packaging scripts: reads one app's entry from apps.json into shell variables (APP, NAME, PORT,
# MODULE, PROJECT, WEB, SERVER_DIR, WEB_DIST, ICON, COMMENT, CATEGORIES, SECTION, WINDOWS_ID, GO2RTC (yes for an app that runs go2rtc),
# DEB_DEPENDS (its .deb's own dependencies), ARM64 (yes for an app also built for Linux on ARM), DATA as lines),
# the folders: REPO, PACK (this folder), WORK (build/<app>), OUT (dist/<app>, the bundle at OUT/<app>), and this
# computer's processor as each format names it: MACHINE (x86_64, aarch64), DEB_ARCH (amd64, arm64), SUMS (the
# SHA-256 list's name: SHA256SUMS, or SHA256SUMS.arm64, as both builds upload to one release).
PACK="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "$PACK/../.." && pwd)"
APP="${1:?the app: homepix, homedocs or homeview}"
GO2RTC=""
DEB_DEPENDS=""
ARM64=""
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
MACHINE="$(uname -m)"
case "$MACHINE" in
  x86_64) DEB_ARCH=amd64 SUMS=SHA256SUMS ;;
  aarch64 | arm64) MACHINE=aarch64 DEB_ARCH=arm64 SUMS=SHA256SUMS.arm64 ;;
  *) echo "no Linux build for $MACHINE" >&2; exit 1 ;;
esac
