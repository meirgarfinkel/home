#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Builds the release AppImage: the web page and the Tailscale helper here (they don't depend on the Linux they run
# on), then the rest inside AlmaLinux 9 (glibc 2.34), so the AppImage runs on Debian 12+, Ubuntu 22.04+, Fedora, Arch
# and the like, whatever Linux this computer runs.
# Needs Podman (or Docker), and the repo's tools (mise: Node, pnpm, Go; uv).
#   bash apps/homepix/packaging/build_in_container.sh     →  apps/homepix/packaging/dist/HomePix-x86_64.AppImage
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../../.." && pwd)"
BUILD="$HERE/build/alma9"
ENGINE="${CONTAINER_ENGINE:-$(command -v podman || command -v docker || true)}"
if [ -z "$ENGINE" ]; then
  echo "This needs Podman (or Docker): sudo apt install podman"
  exit 1
fi
VERSION="$(sed -n 's/^__version__ = "\(.*\)"/\1/p' "$ROOT/apps/homepix/server/homepix_server/__init__.py")"
mkdir -p "$BUILD"

echo "1/3  The web page and the Tailscale helper..."
(cd "$ROOT" && pnpm --filter @home/homepix-web build >/dev/null)
(cd "$ROOT/packages/tailnet" && CGO_ENABLED=0 GOOS=linux GOARCH=amd64 \
  go build -trimpath -ldflags "-s -w -X main.version=homepix-$VERSION" -o "$BUILD/home-tailnet" .)
(cd "$ROOT" && uv export --frozen --no-dev --no-emit-workspace --package homepix-server -q -o "$BUILD/requirements.txt")

echo "2/3  The build machine (AlmaLinux 9)..."
IMAGE=homepix-build:alma9
"$ENGINE" build -q -t "$IMAGE" -f "$HERE/Containerfile" "$HERE" >/dev/null

echo "3/3  Bundling, inside it..."
# As this user, so the files it makes belong to them (rootless Podman needs keep-id for that).
USERNS=()
case "$(basename "$ENGINE")" in podman*) USERNS=(--userns=keep-id) ;; esac
"$ENGINE" run --rm "${USERNS[@]}" \
  --user "$(id -u):$(id -g)" -e HOME=/tmp \
  -e HOMEPIX_BUILD=/src/apps/homepix/packaging/build/alma9 \
  -v "$ROOT:/src:z" -v "$(command -v uv):/usr/local/bin/uv:ro" -w /src \
  "$IMAGE" bash apps/homepix/packaging/build_linux.sh | sed "s#/src/#$ROOT/#"
