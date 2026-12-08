# SPDX-License-Identifier: AGPL-3.0-or-later
# Runs a built HomePix.exe's self-test with its own data folder, and fails if it fails. A windowed program has no
# console: Start-Process waits for it and gives its exit code; its report goes to a file (HOMEPIX_SELFTEST_LOG).
#   selftest.ps1 <HomePix.exe> <data folder>   (models in <data folder>\homepix\models are checked too)
param([Parameter(Mandatory = $true)][string]$Exe, [Parameter(Mandatory = $true)][string]$Data)
$ErrorActionPreference = "Stop"
$Log = Join-Path $Data "selftest.log"
New-Item -ItemType Directory -Force -Path $Data | Out-Null
$env:HOME_DATA_DIR = $Data
$env:HOMEPIX_SELFTEST_LOG = $Log
$p = Start-Process -FilePath $Exe -ArgumentList "--self-test" -Wait -PassThru
Remove-Item Env:\HOME_DATA_DIR, Env:\HOMEPIX_SELFTEST_LOG
if (Test-Path $Log) { Get-Content $Log }
if ($p.ExitCode -ne 0) { throw "The self-test failed ($($p.ExitCode))" }
