$ErrorActionPreference = 'Continue'
$root = Split-Path -Parent $PSScriptRoot
$logDir = Join-Path $root 'evidence\runtime'
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
& python (Join-Path $PSScriptRoot 'autopilot.py') --once *>> (Join-Path $logDir 'autopilot.log')
exit $LASTEXITCODE
