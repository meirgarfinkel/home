#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Builds the homepix one-folder bundle (ADR 0013): the server, its tray, the Tailscale helper and the web page.
# Output: apps/homepix/packaging/dist/homepix/ (its `homepix` executable starts the app).
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
repo="$(cd "$here/../../.." && pwd)"
work="$here/build"
out="$here/dist"

(cd "$repo/packages/tailnet" && go build -o bin/home-tailnet .)
pnpm --filter @home/homepix-web build

rm -rf "$work" "$out"
uv run --with pyinstaller pyinstaller \
  --noconfirm --clean --onedir --name homepix \
  --distpath "$out" --workpath "$work" --specpath "$work" \
  --paths "$repo/packages/core" --paths "$repo/apps/homepix/server" \
  --add-binary "$repo/packages/tailnet/bin/home-tailnet:." \
  --add-data "$repo/apps/homepix/web/dist:web/dist" \
  --add-data "$repo/apps/homepix/server/homepix_server/homepix-icon.png:homepix_server" \
  --collect-submodules homepix_server --collect-submodules home_core \
  "$here/launcher.py"
