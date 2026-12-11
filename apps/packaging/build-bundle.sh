#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Builds an app's one-folder bundle (ADR 0013): the server, its tray, the Tailscale helper and the web page, on
# this machine. Usage: build-bundle.sh APP [VERSION]   Output: apps/packaging/dist/APP/APP/ (its APP executable
# starts the app). For downloads use build-in-container.sh (the glibc floor); this one is for trying a bundle here.
set -euo pipefail
source "$(dirname "$0")/app.sh" "$1"
version="${2:-}"
(cd "$REPO/packages/tailnet" && go build -o bin/home-tailnet .)
pnpm --filter "$WEB" build
"$PACK/pyinstall.sh" "$APP" "$version" uv run --package "$PROJECT"
