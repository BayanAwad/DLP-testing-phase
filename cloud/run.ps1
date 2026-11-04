# Start (or resume) a live cloud run in two windows: the scenario and the connector.
#
#   powershell -ExecutionPolicy Bypass -File cloud\run.ps1                 # start day1
#   powershell -ExecutionPolicy Bypass -File cloud\run.ps1 -Resume         # continue after a pause
#
# Pause: press Ctrl+C in BOTH windows (scenario first). Restarting the PC is fine too:
# open Docker Desktop, wait for "Engine running", then run the -Resume command.
param(
    [string]$Run = 'day1',
    [int]$Episodes = 320,
    [double]$Hours = 24,
    [switch]$Resume
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$py = Join-Path $root '.venv\Scripts\python.exe'
$docker = 'C:\Program Files\Docker\Docker\resources\bin\docker.exe'

# Docker and Nextcloud must be up before anything starts
& $docker info --format '{{.ServerVersion}}' *> $null
if ($LASTEXITCODE -ne 0) { throw 'Docker is not running: open Docker Desktop, wait for "Engine running", then run this again.' }
& $docker compose -f (Join-Path $root 'cloud\docker-compose.yml') --env-file (Join-Path $root 'cloud\.env') up -d *> $null
Write-Host 'Waiting for Nextcloud...'
for ($i = 0; $i -lt 60; $i++) {
    try { if ((Invoke-WebRequest -UseBasicParsing http://localhost:8080/status.php -TimeoutSec 5).Content -match '"installed":true') { break } } catch {}
    Start-Sleep 5
}

$resumeArg = if ($Resume) { '--resume' } else { '' }
$scenario = "Set-Location '$root'; `$host.UI.RawUI.WindowTitle = 'DLP run $Run - scenario'; & '$py' -W ignore cloud\scenario.py --run $Run --episodes $Episodes --mode live --hours $Hours $resumeArg"
$connector = "Set-Location '$root'; `$host.UI.RawUI.WindowTitle = 'DLP run $Run - connector'; & '$py' -W ignore cloud\connector.py --run $Run --follow"
Start-Process powershell -ArgumentList '-NoExit', '-Command', $scenario
Start-Sleep 15                       # let the scenario create (or reopen) the run first
Start-Process powershell -ArgumentList '-NoExit', '-Command', $connector
Write-Host "Started run '$Run' in two windows. Leave them open; Ctrl+C in both pauses it."
