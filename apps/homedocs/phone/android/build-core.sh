#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Builds the phone core (apps/homepix/phone/core, Go: one for both apps; HomeDocs uses its NewDocs) into
# app/libs/homedocscore.aar: arm64 for phones, x86_64 for the emulator (TARGETS=android/arm64 for a release).
# Needs what HomePix's build-core.sh needs (see CLAUDE.md, Running and testing).
set -euo pipefail
cd "$(dirname "$0")"
[ -n "${JAVA_HOME:-}" ] && PATH="$JAVA_HOME/bin:$PATH"
ndk=$(ls -d "${ANDROID_HOME:?set ANDROID_HOME}"/ndk/* 2>/dev/null | sort -V | tail -1)
[ -n "$ndk" ] || { echo "No NDK in $ANDROID_HOME/ndk" >&2; exit 1; }
mkdir -p app/libs
out="$PWD/app/libs/homedocscore.aar"
cd ../../../homepix/phone/core
ANDROID_NDK_HOME="$ndk" gomobile bind -target "${TARGETS:-android/arm64,android/amd64}" -androidapi 30 -javapkg app.homedocs \
  -trimpath -ldflags="-s -w" -o "$out" .
echo "built $out"
