param([switch]$Once)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$logDir = Join-Path $root 'evidence\runtime'
$config = Get-Content -LiteralPath (Join-Path $root 'config\autopilot.json') -Raw | ConvertFrom-Json
$pollSeconds = [Math]::Max(60, [int]$config.poll_seconds)
New-Item -ItemType Directory -Force -Path $logDir | Out-Null

# OS releases the open file handle if this runner crashes or Windows restarts.
# Do not delete the file; only the exclusive handle represents ownership.
$lockPath = Join-Path $logDir 'autopilot-single-instance.lock'
try {
  $owner = [System.IO.File]::Open($lockPath, 'OpenOrCreate', 'ReadWrite', 'None')
} catch [System.IO.IOException] {
  $code = $_.Exception.InnerException
  if ($null -eq $code) { $code = $_.Exception }
  $native = $code.HResult -band 0xffff
  if ($native -in 32,33) { Write-Output 'AUTOPILOT_ALREADY_RUNNING'; exit 0 }
  throw
}
try {
  # Before the first guarded sign-in, the already-running old wrapper will not
  # hold this lock. A same-script process created before this script revision
  # is therefore treated as the owner until that process naturally exits.
  $installedUtc = (Get-Item -LiteralPath $PSCommandPath).LastWriteTimeUtc
  $entryPattern = '(?i)(?:^|\s)-File\s+(?:"' + [regex]::Escape($PSCommandPath) + '"|' + [regex]::Escape($PSCommandPath) + ')(?:\s|$)'
  $legacy = Get-CimInstance Win32_Process -Filter "Name='powershell.exe'" -ErrorAction Stop |
    Where-Object { $_.ProcessId -ne $PID -and $_.CommandLine -match $entryPattern -and $_.CreationDate.ToUniversalTime() -lt $installedUtc } |
    Select-Object -First 1
  if ($null -ne $legacy) { Write-Output 'AUTOPILOT_LEGACY_INSTANCE_ACTIVE'; exit 0 }
  do {
    $passClock = [System.Diagnostics.Stopwatch]::StartNew()
    try {
      # PowerShell 5 may surface redirected native stderr as an ErrorRecord.
      # Keep the guard owned and log errors, rather than stopping future cycles.
      $ErrorActionPreference = 'Continue'
      & python -B (Join-Path $PSScriptRoot 'autopilot.py') --once *>> (Join-Path $logDir 'autopilot.log')
      $exitCode = $LASTEXITCODE
    } finally {
      $ErrorActionPreference = 'Stop'
    }
    if ($Once) { exit $exitCode }
    $elapsedSeconds = $passClock.Elapsed.TotalSeconds
    $sleepSeconds = [int][Math]::Max(1, [Math]::Ceiling($pollSeconds - $elapsedSeconds))
    Start-Sleep -Seconds $sleepSeconds
  } while ($true)
} finally {
  $owner.Dispose()
}
