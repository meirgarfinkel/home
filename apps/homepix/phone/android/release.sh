#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Builds the signed release APK (arm64 phones only) into build/HomePix-<version>.apk, for the releases page that
# Use on your phone's "Get the HomePix app" points at. Needs what build-core.sh needs, and the release key outside
# the repo: ~/.config/homepix/release.properties (storeFile, storePassword, keyAlias, keyPassword).
set -euo pipefail
cd "$(dirname "$0")"
props="${HOMEPIX_RELEASE_PROPS:-$HOME/.config/homepix/release.properties}"
[ -f "$props" ] || { echo "No release key: $props" >&2; exit 1; }
TARGETS=android/arm64 ./build-core.sh
./gradlew --no-daemon -q assembleRelease
version=$(sed -n 's/.*versionName = "\(.*\)".*/\1/p' app/build.gradle.kts)
mkdir -p build
out="build/HomePix-$version.apk"
cp app/build/outputs/apk/release/app-release.apk "$out"
"$ANDROID_HOME"/build-tools/*/apksigner verify "$out"
echo "built $out"
