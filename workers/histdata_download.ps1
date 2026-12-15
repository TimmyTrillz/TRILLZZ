param([Parameter(Mandatory=$true)][ValidatePattern('^20[0-9]{2}(0[1-9]|1[0-2])$')][string]$Month)
$ErrorActionPreference='Stop'
$year=$Month.Substring(0,4)
$monthNumber=[int]$Month.Substring(4,2)
$url="https://www.histdata.com/download-free-forex-historical-data/?/ascii/tick-data-quotes/audusd/$year/$monthNumber"
$session=New-Object Microsoft.PowerShell.Commands.WebRequestSession
$page=Invoke-WebRequest -UseBasicParsing -Uri $url -WebSession $session
$form=[regex]::Match($page.Content,'(?s)<form id="file_down".*?</form>').Value
if (-not $form) { throw 'Download form unavailable' }
$body=@{}
foreach ($m in [regex]::Matches($form,'name="([^"]+)"[^>]*value="([^"]*)"')) { $body[$m.Groups[1].Value]=$m.Groups[2].Value }
if ($body.datemonth -ne $Month -or $body.fxpair -ne 'AUDUSD' -or $body.timeframe -ne 'T' -or -not $body.tk) { throw 'Unexpected download form fields' }
$destination=Join-Path $PSScriptRoot '..\data\histdata\inbox'
New-Item -ItemType Directory -Path $destination -Force | Out-Null
$file=Join-Path $destination "HISTDATA_COM_ASCII_AUDUSD_T_$Month.zip"
Invoke-WebRequest -UseBasicParsing -Uri 'https://www.histdata.com/get.php' -Method Post -Body $body -WebSession $session -Headers @{Referer=$url} -OutFile $file
$item=Get-Item -LiteralPath $file
if ($item.Length -lt 1000) { throw 'Download too small to be a valid archive' }
Write-Output "Downloaded AUDUSD $Month, $($item.Length) bytes."
