# SPDX-License-Identifier: AGPL-3.0-or-later
# Builds HomePixSetup.exe on Windows (GitHub's Windows machines: homepix-downloads.yml; or a PC with uv, Node, pnpm,
# Go and Inno Setup 6). The web page, the Tailscale helper, PyInstaller's folder with ExifTool beside the program,
# a self-test of that folder, then the installer.
#   powershell -ExecutionPolicy Bypass -File apps\homepix\packaging\build_windows.ps1
#   → apps\homepix\packaging\dist\HomePixSetup.exe
$ErrorActionPreference = "Stop"
$Here = $PSScriptRoot
$Root = (Resolve-Path (Join-Path $Here "..\..\..")).Path
$Build = Join-Path $Here "build\windows"
$Dist = Join-Path $Here "dist"
New-Item -ItemType Directory -Force -Path $Build, $Dist | Out-Null
function Check($what) { if ($LASTEXITCODE -ne 0) { throw "$what failed ($LASTEXITCODE)" } }
$Version = (Select-String -Path (Join-Path $Root "apps\homepix\server\homepix_server\__init__.py") `
    -Pattern '^__version__ = "(.*)"').Matches[0].Groups[1].Value

Write-Host "1/5  The web page and the Tailscale helper..."
Push-Location $Root
pnpm --filter "@home/homepix-web" build | Out-Null; Check "the web page"
Pop-Location
Push-Location (Join-Path $Root "packages\tailnet")
$env:CGO_ENABLED = "0"
go build -trimpath -ldflags "-s -w -X main.version=homepix-$Version" -o (Join-Path $Build "home-tailnet.exe") .
Check "the helper"
Pop-Location

Write-Host "2/5  Python 3.13 and the locked packages..."
$Env = Join-Path $Build "env"
if (Test-Path $Env) { Remove-Item -Recurse -Force $Env }
Push-Location $Root
uv export --frozen --no-dev --no-emit-workspace --package homepix-server -q -o (Join-Path $Build "requirements.txt")
Check "uv export"
Pop-Location
uv venv -q --python 3.13 $Env; Check "uv venv"
$Py = Join-Path $Env "Scripts\python.exe"
uv pip install -q --python $Py --require-hashes -r (Join-Path $Build "requirements.txt"); Check "the packages"
uv pip install -q --python $Py --no-deps (Join-Path $Root "packages\core") (Join-Path $Root "apps\homepix\server")
Check "homepix"
uv pip install -q --python $Py -r (Join-Path $Here "build-requirements.txt"); Check "PyInstaller"

Write-Host "3/5  PyInstaller, and beside the program: the page, the helper and ExifTool..."
$Work = Join-Path $Build "work"
& (Join-Path $Env "Scripts\pyinstaller.exe") --noconfirm --clean --log-level ERROR `
    --distpath (Join-Path $Build "dist") --workpath $Work (Join-Path $Here "homepix.spec")
Check "PyInstaller"
$App = Join-Path $Build "dist\HomePix"
Copy-Item -Recurse (Join-Path $Root "apps\homepix\web\dist") (Join-Path $App "web")
Copy-Item (Join-Path $Build "home-tailnet.exe") (Join-Path $App "home-tailnet.exe")
& (Join-Path $Here "bundle_exiftool.ps1") (Join-Path $Build "exiftool")
Copy-Item -Recurse (Join-Path $Build "exiftool") (Join-Path $App "exiftool")

Write-Host "4/5  The self-test, on the folder as built..."
& (Join-Path $Here "selftest.ps1") (Join-Path $App "HomePix.exe") (Join-Path $Build "selftest")

Write-Host "5/5  The installer..."
$Iscc = (Get-Command iscc.exe -ErrorAction SilentlyContinue).Source
if (-not $Iscc) { $Iscc = "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe" }
& $Iscc /Q "/DAppVersion=$Version" "/DAppFolder=$App" "/DIconFile=$(Join-Path $Work 'homepix\homepix.ico')" "/DOutDir=$Dist" `
    (Join-Path $Here "homepix.iss")
Check "Inno Setup"
Write-Host "Done: $(Join-Path $Dist 'HomePixSetup.exe')"
