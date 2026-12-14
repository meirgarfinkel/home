#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# The PyInstaller step both Linux builds share. Usage: pyinstall.sh APP VERSION UV_RUN...   (UV_RUN: how to run uv
# with the app's packages, e.g. `uv run --package homepix-server`). Writes the frozen entry script and version.txt
# (the version the update check compares; empty for a bundle built without one) into build/APP first.
set -euo pipefail
source "$(dirname "$0")/app.sh" "$1"
version="$2"
shift 2
rm -rf "$WORK" "$OUT"
mkdir -p "$WORK"
# The entry script: the server's own entry must be imported, not run, from a frozen script.
printf 'from %s.__main__ import main\n\nif __name__ == "__main__":\n    main()\n' "$MODULE" > "$WORK/$APP.py"
printf '%s' "$version" > "$WORK/version.txt"
# HomeView's camera reader (go2rtc, ADR 0035): the pinned build, sha256-checked, into the bundle's go2rtc folder
extra=()
if [ "$GO2RTC" = yes ]; then
  "$@" python "$REPO/apps/homeview/server/tools/fetch_go2rtc.py" --into "$WORK/go2rtc"
  extra+=(--add-binary "$WORK/go2rtc/go2rtc:go2rtc")
fi
args=()
while IFS= read -r f; do args+=(--add-data "$REPO/$f:$MODULE"); done <<< "$DATA"
if [ -n "${LLAMA:-}" ]; then  # (homedocs: llama.cpp's own build, which runs the chat model; ADR 0034)
  "$@" python "$REPO/apps/homedocs/server/tools/fetch_llama.py" --into "$WORK/llama"
  args+=(--add-data "$WORK/llama:llama")
fi
"$@" --with pyinstaller pyinstaller \
  --noconfirm --clean --onedir --name "$APP" \
  --distpath "$OUT" --workpath "$WORK" --specpath "$WORK" \
  --paths "$REPO/packages/core" --paths "$REPO/$SERVER_DIR" \
  --add-binary "$REPO/packages/tailnet/bin/home-tailnet:." \
  --add-data "$REPO/$WEB_DIST:web/dist" \
  --add-data "$WORK/version.txt:." \
  "${args[@]}" ${extra[@]+"${extra[@]}"} \
  --collect-submodules "$MODULE" --collect-submodules home_core \
  "$WORK/$APP.py"
# libgcc_s comes from the build image; every Linux system has its own, so the bundle uses that one
rm -f "$OUT/$APP/_internal/libgcc_s.so.1"
echo "built $OUT/$APP"
