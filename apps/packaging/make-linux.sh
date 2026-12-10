#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Packs an app's Linux bundle (from build-in-container.sh) into an AppImage and a .deb (the installers spec).
# Usage: make-linux.sh APP VERSION [APPIMAGETOOL]
# Output: dist/APP/NAME-VERSION-x86_64.AppImage and dist/APP/APP_VERSION_amd64.deb
set -euo pipefail
source "$(dirname "$0")/app.sh" "$1"
version="${2:?usage: make-linux.sh APP VERSION [appimagetool]}"
tool="${3:-appimagetool}"
bundle="$OUT/$APP"
icon="$REPO/$ICON"
work="$WORK/linux"
rm -rf "$work"
mkdir -p "$work"

# --- AppImage: an AppDir holding the bundle, an AppRun, a menu entry and the icon ---
appdir="$work/$NAME.AppDir"
mkdir -p "$appdir/usr/lib/$APP"
cp -r "$bundle/." "$appdir/usr/lib/$APP/"
cp "$icon" "$appdir/$APP.png"
cat > "$appdir/$APP.desktop" <<DESK
[Desktop Entry]
Type=Application
Name=$NAME
Comment=$COMMENT
Exec=$APP
Icon=$APP
Categories=$CATEGORIES
Terminal=false
DESK
cat > "$appdir/AppRun" <<RUN
#!/bin/sh
HERE="\$(dirname "\$(readlink -f "\$0")")"
exec "\$HERE/usr/lib/$APP/$APP" "\$@"
RUN
chmod +x "$appdir/AppRun"
ARCH=x86_64 "$tool" --appimage-extract-and-run "$appdir" "$OUT/$NAME-$version-x86_64.AppImage"

# --- .deb: the bundle in /opt/APP, a command and a menu entry ---
deb="$work/deb"
mkdir -p "$deb/DEBIAN" "$deb/opt/$APP" "$deb/usr/bin" "$deb/usr/share/applications" "$deb/usr/share/pixmaps"
cp -r "$bundle/." "$deb/opt/$APP/"
ln -s "/opt/$APP/$APP" "$deb/usr/bin/$APP"
cp "$appdir/$APP.desktop" "$deb/usr/share/applications/$APP.desktop"
cp "$icon" "$deb/usr/share/pixmaps/$APP.png"
cat > "$deb/DEBIAN/control" <<CTRL
Package: $APP
Version: $version
Section: $SECTION
Priority: optional
Architecture: amd64
Maintainer: $NAME <noreply@example.invalid>
Depends: libc6 (>= 2.34)
Description: $COMMENT
 $NAME runs on your computer, opens in your browser, and is reached from your other devices over Tailscale.
CTRL
dpkg-deb --root-owner-group --build "$deb" "$OUT/${APP}_${version}_amd64.deb"
(cd "$OUT" && sha256sum "$NAME-$version-x86_64.AppImage" "${APP}_${version}_amd64.deb" > SHA256SUMS)
echo "wrote $OUT/$NAME-$version-x86_64.AppImage, $OUT/${APP}_${version}_amd64.deb and SHA256SUMS"
