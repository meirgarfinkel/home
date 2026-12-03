#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Builds the core (../core, Go) into HomePix/Frameworks/Homepixcore.xcframework for the iPhone app. On the Mac,
# with Xcode, Go and gomobile (see README.md).
set -euo pipefail
cd "$(dirname "$0")"
out="$PWD/HomePix/Frameworks/Homepixcore.xcframework"
mkdir -p HomePix/Frameworks
rm -rf "$out"
cd ../core # (gomobile runs in the core's module: its go.mod names gobind as a tool)
gomobile bind -target ios,iossimulator -iosversion 16 -trimpath -ldflags="-s -w" -o "$out" .
echo "built $out"
