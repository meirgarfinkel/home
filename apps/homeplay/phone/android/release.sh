#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# HomePlay's signed release APK: build/HomePlay-<version>.apk (see apps/phone-shell/android/release-apk.sh).
exec "$(dirname "$0")/../../../phone-shell/android/release-apk.sh" "$(dirname "$0")" HomePlay
