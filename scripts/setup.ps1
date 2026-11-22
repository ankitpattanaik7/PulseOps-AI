param([string]$AdminEmail = "admin@pulseops.local")
$ErrorActionPreference = "Stop"
$projectRoot = Split-Path -Parent $PSScriptRoot
$envPath = Join-Path $projectRoot '.env'
if (Test-Path -LiteralPath $envPath) { Write-Host '.env already exists; preserving it.'; exit 0 }
function New-Secret { $bytes = New-Object byte[] 32; $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create(); $rng.GetBytes($bytes); $rng.Dispose(); return ([BitConverter]::ToString($bytes)).Replace('-', '').ToLower() }
$content = Get-Content -LiteralPath (Join-Path $projectRoot '.env.example') -Raw
$content = $content.Replace('POSTGRES_PASSWORD=', ('POSTGRES_PASSWORD=' + (New-Secret)))
$content = $content.Replace('JWT_SECRET=', ('JWT_SECRET=' + (New-Secret)))
$content = $content.Replace('BOOTSTRAP_ADMIN_EMAIL=', ('BOOTSTRAP_ADMIN_EMAIL=' + $AdminEmail))
$content += "`nMETRICS_TOKEN=$(New-Secret)`nGRAFANA_PASSWORD=$(New-Secret)`n"
[System.IO.File]::WriteAllText($envPath, $content)
Write-Host "Created .env with random secrets. Register $AdminEmail in the app to create your administrator account; choose your own password."
