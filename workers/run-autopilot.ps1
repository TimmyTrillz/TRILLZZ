$ErrorActionPreference = 'Continue'
$root = Split-Path -Parent $PSScriptRoot
$logDir = Join-Path $root 'evidence\runtime'
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
while ($true) {
  & python (Join-Path $PSScriptRoot 'autopilot.py') --once *>> (Join-Path $logDir 'autopilot.log')
  Start-Sleep -Seconds 600
}
