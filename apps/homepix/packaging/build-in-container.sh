#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Builds the homepix bundle inside an Ubuntu 22.04 container (glibc 2.34, the floor in the installers spec), so
# the bundle runs on the older Linux systems too. The host prepares the web page and the helper first (they're
# glibc-independent); the Python step (PyInstaller, the native libraries) runs in the container.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
repo="$(cd "$here/../../.." && pwd)"

(cd "$repo/packages/tailnet" && go build -o bin/home-tailnet .)
pnpm --filter @home/homepix-web build

podman run --rm \
  -v "$repo:/src:ro" \
  -v "$here:/out" \
  -e HOST_UID="$(id -u)" -e HOST_GID="$(id -g)" \
  docker.io/library/ubuntu:22.04 bash -c '
set -euo pipefail
for i in 1 2 3; do apt-get update -qq && apt-get install -y -qq ca-certificates curl binutils >/dev/null && break; sleep 5; done
curl -LsSf https://astral.sh/uv/install.sh | sh >/dev/null 2>&1
export PATH="$HOME/.local/bin:$PATH"
cp -r /src /work
cd /work
export UV_PROJECT_ENVIRONMENT=/opt/venv
uv sync --package homepix-server --python 3.13 >/dev/null
rm -rf /out/build /out/dist
uv run --python 3.13 --with pyinstaller pyinstaller \
  --noconfirm --clean --onedir --name homepix \
  --distpath /out/dist --workpath /out/build --specpath /out/build \
  --paths /work/packages/core --paths /work/apps/homepix/server \
  --add-binary /work/packages/tailnet/bin/home-tailnet:. \
  --add-data /work/apps/homepix/web/dist:web/dist \
  --add-data /work/apps/homepix/server/homepix_server/homepix-icon.png:homepix_server \
  --collect-submodules homepix_server --collect-submodules home_core \
  /work/apps/homepix/packaging/launcher.py
chown -R "$HOST_UID:$HOST_GID" /out/dist /out/build
'
