param([int]$BackendPort = 8000, [int]$FrontendPort = 5173)
$ErrorActionPreference = 'Stop'
if ($BackendPort -ne 8000 -or $FrontendPort -ne 5173) { throw 'This Vite proxy is configured for ports 8000 and 5173. Update the proxy and CORS before changing ports.' }
$projectRoot = Split-Path -Parent $PSScriptRoot
$backendPath = Join-Path $projectRoot 'backend'
$frontendPath = Join-Path $projectRoot 'frontend'
$pythonPath = Join-Path $projectRoot '.venv/Scripts/python.exe'
$vitePath = Join-Path $frontendPath 'node_modules/vite/bin/vite.js'
$runtimePath = Join-Path $projectRoot '.dist'
$statePath = Join-Path $runtimePath 'local-processes.json'
foreach ($required in @($pythonPath, $vitePath, (Join-Path $projectRoot '.env'), (Join-Path $backendPath 'artifacts/manifest.json'))) {
    if (-not (Test-Path -LiteralPath $required)) { throw "Required file missing: $required. Follow the native setup section in README.md first." }
}
foreach ($port in @($BackendPort, $FrontendPort)) {
    $occupied = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
    if ($occupied) { throw "Port $port is already in use. Stop the existing server before starting a second instance." }
}
New-Item -ItemType Directory -Path $runtimePath -Force | Out-Null
Push-Location $backendPath
try {
    & $pythonPath -m alembic upgrade head
    if ($LASTEXITCODE -ne 0) { throw 'Database migration failed.' }
} finally { Pop-Location }
$nodePath = (Get-Command node.exe -ErrorAction Stop).Source
$started = @()
try {
    $backendProcess = Start-Process -FilePath $pythonPath -ArgumentList @('-m','uvicorn','app.main:app','--host','127.0.0.1','--port',"$BackendPort") -WorkingDirectory $backendPath -WindowStyle Hidden -RedirectStandardOutput (Join-Path $runtimePath 'backend.stdout.log') -RedirectStandardError (Join-Path $runtimePath 'backend.stderr.log') -PassThru
    $started += $backendProcess
    $frontendProcess = Start-Process -FilePath $nodePath -ArgumentList @("`"$vitePath`"",'--host','127.0.0.1','--port',"$FrontendPort",'--strictPort') -WorkingDirectory $frontendPath -WindowStyle Hidden -RedirectStandardOutput (Join-Path $runtimePath 'frontend.stdout.log') -RedirectStandardError (Join-Path $runtimePath 'frontend.stderr.log') -PassThru
    $started += $frontendProcess
    $ready = $false
    for ($attempt = 0; $attempt -lt 45; $attempt++) {
        if ($backendProcess.HasExited -or $frontendProcess.HasExited) { throw 'A server exited. Inspect the .dist/*.stderr.log files.' }
        try {
            $health = Invoke-RestMethod -Uri "http://127.0.0.1:$BackendPort/health" -TimeoutSec 2
            $frontendResponse = Invoke-WebRequest -Uri "http://127.0.0.1:$FrontendPort/" -UseBasicParsing -TimeoutSec 2
            if ($health.status -eq 'ok' -and $frontendResponse.StatusCode -eq 200) { $ready = $true; break }
        } catch { Start-Sleep -Milliseconds 1000 }
    }
    if (-not $ready) { throw 'Servers did not become ready. Inspect .dist logs.' }
    $state = @{ root = $projectRoot; processes = @($started | ForEach-Object { @{ id = $_.Id; started = $_.StartTime.ToUniversalTime().ToString('o') } }) }
    [System.IO.File]::WriteAllText($statePath, ($state | ConvertTo-Json -Depth 4))
    Write-Host "PulseOps AI is ready: http://localhost:$FrontendPort"
    Write-Host "API documentation: http://localhost:$BackendPort/docs"
    Write-Host 'Register the BOOTSTRAP_ADMIN_EMAIL from .env and choose your own password.'
    Write-Host 'Stop these servers with: powershell -NoProfile -ExecutionPolicy Bypass -File scripts/stop-local.ps1'
} catch {
    foreach ($process in $started) { if (-not $process.HasExited) { Stop-Process -Id $process.Id -ErrorAction SilentlyContinue } }
    throw
}
