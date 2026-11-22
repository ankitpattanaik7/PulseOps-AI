$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$statePath = Join-Path $projectRoot '.dist/local-processes.json'
if (-not (Test-Path -LiteralPath $statePath)) { Write-Host 'No managed local servers recorded.'; exit 0 }
$state = Get-Content -LiteralPath $statePath -Raw | ConvertFrom-Json
if ($state.root -ne $projectRoot) { throw 'Runtime ownership does not match this workspace.' }
foreach ($entry in $state.processes) {
    $process = Get-Process -Id $entry.id -ErrorAction SilentlyContinue
    if ($process -and $process.StartTime.ToUniversalTime().ToString('o') -eq $entry.started) {
        Stop-Process -Id $entry.id
        Write-Host "Stopped workspace server process $($entry.id)."
    }
}
Remove-Item -LiteralPath $statePath
