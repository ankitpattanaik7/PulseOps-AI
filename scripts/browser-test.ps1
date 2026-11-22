$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$credentialPath = Join-Path $projectRoot '.env.e2e'
if (Test-Path -LiteralPath $credentialPath) {
    $credentials = Get-Content -LiteralPath $credentialPath -Raw | ConvertFrom-StringData
    $env:E2E_EMAIL = $credentials.E2E_EMAIL
    $env:E2E_PASSWORD = $credentials.E2E_PASSWORD
}
Push-Location (Join-Path $projectRoot 'frontend')
try { npm.cmd run test:e2e; exit $LASTEXITCODE } finally { Pop-Location }
