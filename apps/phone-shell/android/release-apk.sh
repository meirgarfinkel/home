#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Builds a phone app's signed release APK (arm64 phones only) into <app>/build/<Name>-<version>.apk, for the
# releases page its computer's "Use on your phone" points at. Each app's release.sh calls it:
#   release-apk.sh <the app's android folder> <Name>
# Needs what the app's build-core.sh needs, and the release key outside the repo (both apps use the same one):
# ~/.config/homepix/release.properties (storeFile, storePassword, keyAlias, keyPassword), or HOMEPIX_RELEASE_PROPS.
set -euo pipefail
app="$(cd "${1:?usage: release-apk.sh APP_DIR NAME}" && pwd)"
name="${2:?usage: release-apk.sh APP_DIR NAME}"
props="${HOMEPIX_RELEASE_PROPS:-$HOME/.config/homepix/release.properties}"
[ -f "$props" ] || { echo "No release key: $props" >&2; exit 1; }
cd "$app"
[ ! -f build-core.sh ] || TARGETS=android/arm64 ./build-core.sh # (HomePlay has no core)
./gradlew --no-daemon -q ${GRADLE_ARGS:-} assembleRelease
version=$(sed -n 's/.*versionName = "\(.*\)".*/\1/p' app/build.gradle.kts)
mkdir -p build
out="build/$name-$version.apk"
cp app/build/outputs/apk/release/app-release.apk "$out"
signer=$(ls "$ANDROID_HOME"/build-tools/*/apksigner | sort -V | tail -1) # (the newest, when there are several)
"$signer" verify "$out"
echo "built $app/$out"
