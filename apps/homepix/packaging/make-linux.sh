#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Packs the Linux bundle (dist/homepix, from build-in-container.sh) into an AppImage and a .deb (the installers spec).
# Usage: make-linux.sh VERSION [APPIMAGETOOL]   Output: dist/HomePix-VERSION-x86_64.AppImage, dist/homepix_VERSION_amd64.deb
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
version="${1:?usage: make-linux.sh VERSION [appimagetool]}"
tool="${2:-appimagetool}"
bundle="$here/dist/homepix"
out="$here/dist"
icon="$here/../server/homepix_server/homepix-icon.png"
work="$here/build/linux"
rm -rf "$work"
mkdir -p "$work"

# --- AppImage: an AppDir holding the bundle, an AppRun, a menu entry and the icon ---
appdir="$work/HomePix.AppDir"
mkdir -p "$appdir/usr/lib/homepix"
cp -r "$bundle/." "$appdir/usr/lib/homepix/"
cp "$icon" "$appdir/homepix.png"
cat > "$appdir/homepix.desktop" <<DESK
[Desktop Entry]
Type=Application
Name=HomePix
Comment=Photos and videos on your own computer, opened in your browser
Exec=homepix
Icon=homepix
Categories=Graphics;Photography;
Terminal=false
DESK
cat > "$appdir/AppRun" <<'RUN'
#!/bin/sh
HERE="$(dirname "$(readlink -f "$0")")"
exec "$HERE/usr/lib/homepix/homepix" "$@"
RUN
chmod +x "$appdir/AppRun"
ARCH=x86_64 "$tool" --appimage-extract-and-run "$appdir" "$out/HomePix-$version-x86_64.AppImage"

# --- .deb: the bundle in /opt/homepix, a command and a menu entry ---
deb="$work/deb"
mkdir -p "$deb/DEBIAN" "$deb/opt/homepix" "$deb/usr/bin" "$deb/usr/share/applications" "$deb/usr/share/pixmaps"
cp -r "$bundle/." "$deb/opt/homepix/"
ln -s /opt/homepix/homepix "$deb/usr/bin/homepix"
cp "$appdir/homepix.desktop" "$deb/usr/share/applications/homepix.desktop"
cp "$icon" "$deb/usr/share/pixmaps/homepix.png"
cat > "$deb/DEBIAN/control" <<CTRL
Package: homepix
Version: $version
Section: graphics
Priority: optional
Architecture: amd64
Maintainer: HomePix <noreply@example.invalid>
Depends: libc6 (>= 2.34)
Description: Photos and videos on your own computer, opened in your browser
 HomePix runs on your computer, opens in your browser, and is reached from your other devices over Tailscale.
CTRL
dpkg-deb --root-owner-group --build "$deb" "$out/homepix_${version}_amd64.deb"
echo "wrote $out/HomePix-$version-x86_64.AppImage and $out/homepix_${version}_amd64.deb"
