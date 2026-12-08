#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Runs the AppImage's self-test in a fresh container of another Linux, as an ordinary user, with nothing installed.
#   bash apps/homepix/packaging/smoke_test.sh debian:12 [HomePix-x86_64.AppImage] [models folder]
# With a models folder (the five downloaded model files), it also checks search and faces run.
# Images it knows: debian:12, ubuntu:22.04, ubuntu:24.04, fedora:latest, archlinux:latest.
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
IMAGE="$1"
APP="$(readlink -f "${2:-$HERE/dist/HomePix-x86_64.AppImage}")"
MODELS="${3:-}"
ENGINE="${CONTAINER_ENGINE:-$(command -v podman || command -v docker || true)}"

case "$IMAGE" in
  debian:*|ubuntu:*|fedora:*|archlinux:*) ;;
  *) echo "Not a Linux this knows: $IMAGE"; exit 1 ;;
esac
MOUNT_MODELS=()
[ -n "$MODELS" ] && MOUNT_MODELS=(-v "$(readlink -f "$MODELS"):/models:ro")

"$ENGINE" run --rm -v "$APP:/HomePix.AppImage:ro" "${MOUNT_MODELS[@]}" "$IMAGE" sh -c '
  set -e
  useradd -m tester 2>/dev/null || adduser -D tester
  su tester -c "
    set -e
    cd ~
    mkdir -p data/homepix/models
    [ -d /models ] && cp /models/* data/homepix/models/
    cp /HomePix.AppImage . && chmod +x HomePix.AppImage
    echo \"== '"$IMAGE"' (glibc \$(ldd --version | head -1 | grep -o \"[0-9.]*\$\"))\"
    HOME_DATA_DIR=~/data APPIMAGE_EXTRACT_AND_RUN=1 timeout 300 ./HomePix.AppImage --self-test > log.txt 2>&1 || true
    grep -E \"ok:|SELF-TEST\" log.txt
    grep -q \"SELF-TEST OK\" log.txt || { echo \"--- full log\"; cat log.txt; exit 1; }
  "
'
