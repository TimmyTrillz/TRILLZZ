$ErrorActionPreference = 'Continue'
$root = Split-Path -Parent $PSScriptRoot
$logDir = Join-Path $root 'evidence\runtime'
$config = Get-Content (Join-Path $root 'config\autopilot.json') -Raw | ConvertFrom-Json
$pollSeconds = [Math]::Max(60, [int]$config.poll_seconds)
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
while ($true) {
  & python (Join-Path $PSScriptRoot 'autopilot.py') --once *>> (Join-Path $logDir 'autopilot.log')
  Start-Sleep -Seconds $pollSeconds
}
