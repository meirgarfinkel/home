#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Builds an app's Mac download on a Mac (an Apple-chip one: the app is made for the kind of Mac it's built on):
# <Name>.app (the server, its tray, the Tailscale helper and the web page; no Dock icon, only the menu-bar icon),
# signed "ad hoc" (no Apple developer account yet, so macOS asks people to allow it once), in
# dist/<app>/<Name>-<version>-arm64.dmg with a link to Applications to drag it onto.
# Usage: build-mac.sh APP VERSION
set -euo pipefail
source "$(dirname "$0")/app.sh" "$1"
version="${2:-0.0.0}"
if [ "$(uname)" != Darwin ]; then
  echo "This builds the Mac app, so it runs on a Mac."
  exit 1
fi
(cd "$REPO/packages/tailnet" && go build -o bin/home-tailnet .)
pnpm --filter "$WEB" build

rm -rf "$WORK" "$OUT"
mkdir -p "$WORK"
printf 'from %s.__main__ import main\n\nif __name__ == "__main__":\n    main()\n' "$MODULE" > "$WORK/$APP.py"
printf '%s' "$version" > "$WORK/version.txt"
# HomeView's camera reader (go2rtc, ADR 0035): the pinned build, sha256-checked, into the bundle's go2rtc folder
extra=()
if [ "$GO2RTC" = yes ]; then
  uv run --package "$PROJECT" python "$REPO/apps/homeview/server/tools/fetch_go2rtc.py" --into "$WORK/go2rtc"
  extra+=(--add-binary "$WORK/go2rtc/go2rtc:go2rtc")
fi
args=()
while IFS= read -r f; do args+=(--add-data "$REPO/$f:$MODULE"); done <<< "$DATA"
if [ -n "${LLAMA:-}" ]; then  # (homedocs: llama.cpp's own build, which runs the chat model; ADR 0034)
  uv run --package "$PROJECT" python "$REPO/apps/homedocs/server/tools/fetch_llama.py" --into "$WORK/llama"
  args+=(--add-data "$WORK/llama:llama")
fi
uv run --package "$PROJECT" --with pyinstaller --with pillow pyinstaller \
  --noconfirm --clean --onedir --windowed --name "$APP" \
  --osx-bundle-identifier "home.$APP" --icon "$REPO/$ICON" \
  --distpath "$OUT" --workpath "$WORK" --specpath "$WORK" \
  --paths "$REPO/packages/core" --paths "$REPO/$SERVER_DIR" \
  --add-binary "$REPO/packages/tailnet/bin/home-tailnet:." \
  --add-data "$REPO/$WEB_DIST:web/dist" \
  --add-data "$WORK/version.txt:." \
  "${args[@]}" ${extra[@]+"${extra[@]}"} \
  --runtime-hook "$PACK/mac/cv2_hook.py" \
  --collect-submodules "$MODULE" --collect-submodules home_core \
  "$WORK/$APP.py"

bundle="$OUT/$NAME.app"
mv "$OUT/$APP.app" "$bundle"
rm -rf "${OUT:?}/$APP"  # (the plain one-folder copy PyInstaller leaves beside the .app)
plist="$bundle/Contents/Info.plist"
plutil -replace CFBundleName -string "$NAME" "$plist"
plutil -replace CFBundleDisplayName -string "$NAME" "$plist"
plutil -replace CFBundleShortVersionString -string "$version" "$plist"
plutil -replace CFBundleVersion -string "$version" "$plist"
plutil -replace LSUIElement -bool true "$plist"  # (the menu-bar icon is its only window, as the tray elsewhere)
plutil -replace LSMinimumSystemVersion -string "14.0" "$plist"
codesign --force --deep --sign - "$bundle"  # (Apple chips run nothing unsigned: one ad hoc signature over it all)

stage="$WORK/dmg"
rm -rf "$stage" && mkdir -p "$stage"
ditto "$bundle" "$stage/$NAME.app"
ln -s /Applications "$stage/Applications"
dmg="$OUT/$NAME-$version-arm64.dmg"
hdiutil create -quiet -volname "$NAME" -srcfolder "$stage" -ov -format UDZO "$dmg"
rm -rf "$stage"
echo "built $dmg"
