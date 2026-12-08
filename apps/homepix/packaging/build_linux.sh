#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Bundles HomePix into HomePix-x86_64.AppImage. Run by build_in_container.sh inside AlmaLinux 9, after it has built
# the web page, the helper (home-tailnet) and the locked requirements into $HOMEPIX_BUILD.
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../../.." && pwd)"
BUILD="${HOMEPIX_BUILD:?run build_in_container.sh}"
ARCH="$(uname -m)"
# Pinned so builds are repeatable; update each pair together.
APPIMAGETOOL_URL="https://github.com/AppImage/appimagetool/releases/download/1.9.1/appimagetool-x86_64.AppImage"
APPIMAGETOOL_SHA256="ed4ce84f0d9caff66f50bcca6ff6f35aae54ce8135408b3fa33abfc3cb384eb0"
RUNTIME_URL="https://github.com/AppImage/type2-runtime/releases/download/20251108/runtime-x86_64"
RUNTIME_SHA256="2fca8b443c92510f1483a883f60061ad09b46b978b2631c807cd873a47ec260d"
[ "$ARCH" = "x86_64" ] || { echo "Only x86_64 builds are supported."; exit 1; }

export UV_CACHE_DIR="$BUILD/uv-cache" UV_PYTHON_INSTALL_DIR="$BUILD/python"
ENV="$BUILD/env"

echo "     Python 3.13 and the locked packages..."
rm -rf "$ENV"
uv venv -q --python 3.13 --python-preference only-managed "$ENV"
uv pip install -q --python "$ENV/bin/python" --require-hashes -r "$BUILD/requirements.txt"
uv pip install -q --python "$ENV/bin/python" --no-deps "$ROOT/packages/core" "$ROOT/apps/homepix/server"
uv pip install -q --python "$ENV/bin/python" -r "$HERE/build-requirements.txt"

echo "     PyInstaller..."
rm -rf "$BUILD/dist" "$BUILD/work"
"$ENV/bin/pyinstaller" --noconfirm --clean --log-level ERROR \
  --distpath "$BUILD/dist" --workpath "$BUILD/work" "$HERE/homepix.spec"
APP="$BUILD/dist/HomePix"

echo "     The page, the helper and ExifTool beside the program..."
cp -r "$ROOT/apps/homepix/web/dist" "$APP/web"
cp "$BUILD/home-tailnet" "$APP/home-tailnet"
bash "$HERE/bundle_exiftool.sh" "$BUILD/exiftool" "$ENV/bin/python"
cp -r "$BUILD/exiftool" "$APP/exiftool"

if [ -n "${GLIBC_MAX:-}" ]; then  # set by the release build: nothing may need a newer glibc than this
  need="$(find "$APP" -type f \( -name "*.so*" -o -perm -u+x \) -print0 | xargs -0 objdump -T 2>/dev/null \
          | grep -o "GLIBC_[0-9][0-9.]*" | sed "s/GLIBC_//" | sort -uV | tail -1)"
  if [ "$(printf '%s\n%s\n' "$need" "$GLIBC_MAX" | sort -V | tail -1)" != "$GLIBC_MAX" ]; then
    echo "A bundled file needs glibc $need, newer than $GLIBC_MAX. These ones:"
    find "$APP" -type f \( -name "*.so*" -o -perm -u+x \) -exec sh -c \
      'objdump -T "$1" 2>/dev/null | grep -q "GLIBC_$2" && echo "  $1"' _ {} "$need" \;
    exit 1
  fi
  echo "     glibc needed: $need (limit $GLIBC_MAX)"
fi

echo "     The self-test, on the bundle as built..."
HOME_DATA_DIR="$(mktemp -d)" "$APP/HomePix" --self-test > "$BUILD/selftest.log" 2>&1 \
  || { cat "$BUILD/selftest.log"; exit 1; }
sed 's/^/     /' "$BUILD/selftest.log" | grep -E "ok:|SELF-TEST"

echo "     The AppImage..."
APPDIR="$BUILD/HomePix.AppDir"
rm -rf "$APPDIR"
mkdir -p "$APPDIR/usr/lib"
cp -r "$APP" "$APPDIR/usr/lib/"
cp "$ROOT/apps/homepix/server/homepix_server/homepix-icon.png" "$APPDIR/homepix.png"
cat > "$APPDIR/homepix.desktop" <<'DESKTOP'
[Desktop Entry]
Type=Application
Name=HomePix
Comment=Your photos and videos, in your browser
Exec=HomePix
Icon=homepix
Terminal=false
Categories=Graphics;Photography;Viewer;
DESKTOP
cat > "$APPDIR/AppRun" <<'APPRUN'
#!/bin/sh
HERE="$(dirname "$(readlink -f "$0")")"
exec "$HERE/usr/lib/HomePix/HomePix" "$@"
APPRUN
chmod +x "$APPDIR/AppRun"

fetch() {  # url sha256 dest: download once, check it, keep it
  if [ ! -f "$3" ]; then
    curl -fsSL -o "$3.part" "$1"
    echo "$2  $3.part" | sha256sum -c --quiet
    mv "$3.part" "$3"
  fi
}
TOOL="$BUILD/appimagetool-1.9.1-$ARCH.AppImage"
RUNTIME="$BUILD/runtime-20251108-$ARCH"
fetch "$APPIMAGETOOL_URL" "$APPIMAGETOOL_SHA256" "$TOOL"
fetch "$RUNTIME_URL" "$RUNTIME_SHA256" "$RUNTIME"
chmod +x "$TOOL"
mkdir -p "$HERE/dist"
OUT="$HERE/dist/HomePix-$ARCH.AppImage"
if ! ARCH="$ARCH" "$TOOL" --appimage-extract-and-run --no-appstream --runtime-file "$RUNTIME" "$APPDIR" \
    "$OUT.new" > "$BUILD/appimagetool.log" 2>&1; then
  cat "$BUILD/appimagetool.log"
  exit 1
fi
mv -f "$OUT.new" "$OUT"
echo
echo "Done: $OUT ($(du -h "$OUT" | cut -f1))"
