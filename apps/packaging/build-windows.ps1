# SPDX-License-Identifier: AGPL-3.0-or-later
# Builds an app's bundle on Windows (a Windows machine or CI runner): the server, its tray, the Tailscale helper and
# the web page, in apps\packaging\dist\<app>\<app>\ (ADR 0013). PyInstaller can't cross-compile, so this runs on
# Windows only; the installer (windows\app.iss, Inno Setup) follows.
# Usage: build-windows.ps1 -App homepix -Version 0.2.0
param([Parameter(Mandatory)][string]$App, [string]$Version = "")
$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$repo = Resolve-Path (Join-Path $here "..\..")
$a = (Get-Content (Join-Path $here "apps.json") -Raw | ConvertFrom-Json).$App
if (-not $a) { throw "no app $App in apps.json" }
$work = Join-Path $here "build\$App"
$dist = Join-Path $here "dist\$App"

Push-Location (Join-Path $repo "packages\tailnet")
go build -o bin\home-tailnet.exe .
if ($LASTEXITCODE -ne 0) { throw "the Tailscale helper didn't build" }
Pop-Location
pnpm --filter $a.web build
if ($LASTEXITCODE -ne 0) { throw "the web page didn't build" }

Remove-Item -Recurse -Force $work, $dist -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force $work | Out-Null
$entry = Join-Path $work "$App.py"
"from $($a.module).__main__ import main`n`nif __name__ == `"__main__`":`n    main()" | Out-File -Encoding ascii $entry
$version = Join-Path $work "version.txt"
[IO.File]::WriteAllText($version, $Version)
# On Windows, --add-data and --add-binary separate source and destination with ';'.
$data = @()
foreach ($f in $a.data) { $data += @("--add-data", "$repo\$($f.Replace('/', '\'));$($a.module)") }
if ($a.llama) {  # (homedocs: llama.cpp's own build, which runs the chat model; ADR 0034)
  $llama = Join-Path $work "llama"
  uv run --package $a.project python (Join-Path $repo "apps\homedocs\server\tools\fetch_llama.py") --into $llama
  if ($LASTEXITCODE -ne 0) { throw "llama.cpp's build didn't download" }
  $data += @("--add-data", "$llama;llama")
}
# HomeView's camera reader (go2rtc, ADR 0035): the pinned build, sha256-checked, into the bundle's go2rtc folder
if ($a.go2rtc -eq "yes") {
  $g = Join-Path $work "go2rtc"
  uv run --package $a.project python (Join-Path $repo "apps\homeview\server\tools\fetch_go2rtc.py") --into $g
  if ($LASTEXITCODE -ne 0) { throw "go2rtc didn't download" }
  $data += @("--add-binary", "$g\go2rtc.exe;go2rtc")
}
uv run --package $a.project --with pyinstaller pyinstaller --noconfirm --clean --onedir --name $App `
  --distpath $dist --workpath $work --specpath $work `
  --paths (Join-Path $repo "packages\core") --paths (Join-Path $repo $a.server_dir.Replace('/', '\')) `
  --add-binary "$repo\packages\tailnet\bin\home-tailnet.exe;." `
  --add-data "$repo\$($a.web_dist.Replace('/', '\'));web\dist" `
  --add-data "$version;." `
  @data `
  --collect-submodules $a.module --collect-submodules home_core `
  $entry
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed" }
