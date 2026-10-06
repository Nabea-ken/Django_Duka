#Requires -Version 5.1
<#
.SYNOPSIS
  Guided setup for Django Duka on a Windows shop PC.

.DESCRIPTION
  Creates a virtualenv, installs dependencies, copies .env.example if needed,
  optionally prompts for secret key / DB password, runs migrations, syncs role
  groups, and collectstatic.

.PARAMETER ProjectRoot
  Path to repository root (folder containing .env / requirements.txt).

.PARAMETER SkipCollectStatic
  Skip collectstatic (useful during local DEBUG development).

.PARAMETER NonInteractive
  Do not prompt; only copy .env.example if .env is missing.

.EXAMPLE
  .\scripts\setup_shop.ps1
#>
param(
    [string]$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path,
    [switch]$SkipCollectStatic,
    [switch]$NonInteractive
)

$ErrorActionPreference = "Stop"

Write-Host "Django Duka setup"
Write-Host "Project root: $ProjectRoot"

Set-Location -LiteralPath $ProjectRoot

$venvPython = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $venvPython)) {
    Write-Host "Creating virtual environment (.venv)..."
    python -m venv .venv
}

Write-Host "Installing dependencies..."
& $venvPython -m pip install --upgrade pip
& $venvPython -m pip install -r (Join-Path $ProjectRoot "requirements.txt")

$envFile = Join-Path $ProjectRoot ".env"
$envExample = Join-Path $ProjectRoot ".env.example"
if (-not (Test-Path -LiteralPath $envFile)) {
    if (-not (Test-Path -LiteralPath $envExample)) {
        throw ".env.example not found at $envExample"
    }
    Copy-Item -LiteralPath $envExample -Destination $envFile
    Write-Host "Created .env from .env.example"
} else {
    Write-Host ".env already exists — leaving base file in place."
}

if (-not $NonInteractive) {
    Write-Host ""
    Write-Host "Optional .env prompts (press Enter to keep current values):"
    $secret = Read-Host "DJANGO_SECRET_KEY"
    $dbPass = Read-Host "DB_PASSWORD"
    $allowed = Read-Host "DJANGO_ALLOWED_HOSTS (comma-separated)"
    $lines = Get-Content -LiteralPath $envFile
    $updated = @()
    foreach ($line in $lines) {
        if ($secret -and $line -match '^\s*DJANGO_SECRET_KEY=') {
            $updated += "DJANGO_SECRET_KEY=$secret"
        } elseif ($dbPass -and $line -match '^\s*DB_PASSWORD=') {
            $updated += "DB_PASSWORD=$dbPass"
        } elseif ($allowed -and $line -match '^\s*#?\s*DJANGO_ALLOWED_HOSTS=') {
            $updated += "DJANGO_ALLOWED_HOSTS=$allowed"
        } else {
            $updated += $line
        }
    }
    Set-Content -LiteralPath $envFile -Value $updated
}

$backend = Join-Path $ProjectRoot "backend"
Set-Location -LiteralPath $backend

Write-Host "Running migrations..."
& $venvPython manage.py migrate

Write-Host "Syncing role groups..."
& $venvPython manage.py sync_role_groups

if (-not $SkipCollectStatic) {
    Write-Host "Collecting static files..."
    & $venvPython manage.py collectstatic --noinput
}

Write-Host ""
Write-Host "Setup finished. Next steps:"
Write-Host "  1. Review .env (DEBUG=0 for production, ALLOWED_HOSTS, optional MPESA_*)."
Write-Host "  2. Create admin:  cd backend; ..\.venv\Scripts\python.exe manage.py createsuperuser"
Write-Host "  3. Dev:           ..\.venv\Scripts\python.exe manage.py runserver"
Write-Host "  4. Tests:         ..\.venv\Scripts\python.exe manage.py test duka"
Write-Host "  5. Production:    SETUP_SHOP_OWNER.md (Waitress, NSSM, backups, Cloudflare Tunnel for M-Pesa)."
