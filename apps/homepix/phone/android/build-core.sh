#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Builds the core (../core, Go) into app/libs/homepixcore.aar for the Android app: arm64 for phones, x86_64 for
# the emulator (TARGETS=android/arm64 for a release: phones only). Needs Go, gomobile and gobind (go install golang.org/x/mobile/cmd/{gomobile,gobind}@latest),
# ANDROID_HOME and an NDK in it (see CLAUDE.md, Running and testing).
set -euo pipefail
cd "$(dirname "$0")"
[ -n "${JAVA_HOME:-}" ] && PATH="$JAVA_HOME/bin:$PATH" # (javac: the JDK named, before any shim)
ndk=$(ls -d "${ANDROID_HOME:?set ANDROID_HOME}"/ndk/* 2>/dev/null | sort -V | tail -1)
[ -n "$ndk" ] || { echo "No NDK in $ANDROID_HOME/ndk" >&2; exit 1; }
mkdir -p app/libs
out="$PWD/app/libs/homepixcore.aar"
cd ../core # (gomobile wants to run in the core's module: its go.mod names gobind as a tool)
ANDROID_NDK_HOME="$ndk" gomobile bind -target "${TARGETS:-android/arm64,android/amd64}" -androidapi 30 -javapkg app.homepix \
  -trimpath -ldflags="-s -w" -o "$out" .
echo "built $out"
