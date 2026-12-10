# SPDX-License-Identifier: AGPL-3.0-or-later
# Builds the homepix bundle on Windows (run on a Windows machine or CI runner): the server, its tray, the Tailscale
# helper and the web page, in apps\homepix\packaging\dist\homepix\ (ADR 0013). PyInstaller can't cross-compile, so this runs
# on Windows only. Then build-windows.ps1 is followed by the installer (windows\homepix.iss, Inno Setup).
$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$repo = Resolve-Path (Join-Path $here "..\..\..")
$dist = Join-Path $here "dist"
$work = Join-Path $here "build"

Push-Location (Join-Path $repo "packages\tailnet")
go build -o bin\home-tailnet.exe .
Pop-Location
pnpm --filter @home/homepix-web build

Remove-Item -Recurse -Force $work, $dist -ErrorAction SilentlyContinue
# On Windows, --add-data and --add-binary separate source and destination with ';'.
uv run --with pyinstaller pyinstaller --noconfirm --clean --onedir --name homepix `
  --distpath $dist --workpath $work --specpath $work `
  --paths (Join-Path $repo "packages\core") --paths (Join-Path $repo "apps\homepix\server") `
  --add-binary "$repo\packages\tailnet\bin\home-tailnet.exe;." `
  --add-data "$repo\apps\homepix\web\dist;web\dist" `
  --add-data "$repo\apps\homepix\server\homepix_server\homepix-icon.png;homepix_server" `
  --collect-submodules homepix_server --collect-submodules home_core `
  (Join-Path $here "launcher.py")
