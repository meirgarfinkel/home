#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Builds an app's bundle inside a manylinux_2_34 container (glibc 2.34, the floor in the installers spec), so the
# bundle runs on older Linux systems too. Usage: build-in-container.sh APP VERSION. The host builds the web page
# and the helper first (they're glibc-independent); the Python step (PyInstaller, the native libraries) runs in
# the container, the one for this computer's processor (x86_64 or aarch64). Output: apps/packaging/dist/APP/APP/.
set -euo pipefail
source "$(dirname "$0")/app.sh" "$1"
version="${2:?usage: build-in-container.sh APP VERSION}"
(cd "$REPO/packages/tailnet" && go build -o bin/home-tailnet .)
pnpm --filter "$WEB" build

podman unshare rm -rf "$WORK" "$OUT"
mkdir -p "$PACK/build" "$PACK/dist"
podman run --rm \
  -v "$REPO:/src:ro" \
  -v "$PACK/build:/work-build" -v "$PACK/dist:/work-dist" \
  "quay.io/pypa/manylinux_2_34_$MACHINE" bash -c "
set -euo pipefail
yum install -y -q binutils >/dev/null 2>&1 || yum install -y binutils
curl -LsSf https://astral.sh/uv/install.sh | sh >/dev/null 2>&1
export PATH=\"\$HOME/.local/bin:\$PATH\" UV_PYTHON_PREFERENCE=only-managed UV_PROJECT_ENVIRONMENT=/opt/venv
cp -r /src /work
rm -rf /work/apps/packaging/build /work/apps/packaging/dist
ln -s /work-build /work/apps/packaging/build
ln -s /work-dist /work/apps/packaging/dist
cd /work
uv sync --package $PROJECT --python 3.13 >/dev/null
apps/packaging/pyinstall.sh $APP '$version' uv run --python 3.13 --package $PROJECT
"
