#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Packs an app's Linux bundle (from build-in-container.sh) into an AppImage and a .deb (the installers spec).
# Usage: make-linux.sh APP VERSION [APPIMAGETOOL]
# Output, for this computer's processor (app.sh): dist/APP/NAME-VERSION-MACHINE.AppImage,
# dist/APP/APP_VERSION_DEB_ARCH.deb and their SHA-256 list (SUMS)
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
ARCH="$MACHINE" "$tool" --appimage-extract-and-run "$appdir" "$OUT/$NAME-$version-$MACHINE.AppImage"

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
Architecture: $DEB_ARCH
Maintainer: $NAME <noreply@example.invalid>
Depends: libc6 (>= 2.34)${DEB_DEPENDS:+, $DEB_DEPENDS}
Description: $COMMENT
 $NAME runs on your computer, opens in your browser, and is reached from your other devices over Tailscale.
CTRL
dpkg-deb --root-owner-group --build "$deb" "$OUT/${APP}_${version}_$DEB_ARCH.deb"
(cd "$OUT" && sha256sum "$NAME-$version-$MACHINE.AppImage" "${APP}_${version}_$DEB_ARCH.deb" > "$SUMS")
echo "wrote $OUT/$NAME-$version-$MACHINE.AppImage, $OUT/${APP}_${version}_$DEB_ARCH.deb and $SUMS"
