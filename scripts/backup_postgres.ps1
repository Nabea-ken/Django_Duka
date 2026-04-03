#Requires -Version 5.1
<#
.SYNOPSIS
  Full PostgreSQL backup for Django Duka (uses DB_* from project root .env).

.DESCRIPTION
  Runs pg_dump in custom format (-F c) suitable for pg_restore.
  Requires PostgreSQL client tools on PATH (pg_dump).

.PARAMETER ProjectRoot
  Path to repository root (folder containing .env). Defaults to parent of scripts/.

.EXAMPLE
  .\scripts\backup_postgres.ps1
#>
param(
    [string]$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
)

$ErrorActionPreference = "Stop"

function Import-DotEnv {
    param([string]$Path)
    if (-not (Test-Path -LiteralPath $Path)) {
        throw "Env file not found: $Path"
    }
    Get-Content -LiteralPath $Path | ForEach-Object {
        $line = $_.Trim()
        if ($line -match '^\s*#' -or $line -eq "") { return }
        if ($line -match '^\s*([^=]+)=(.*)$') {
            $name = $matches[1].Trim()
            $val = $matches[2].Trim()
            if (($val.StartsWith('"') -and $val.EndsWith('"')) -or ($val.StartsWith("'") -and $val.EndsWith("'"))) {
                $val = $val.Substring(1, $val.Length - 2)
            }
            Set-Item -Path "Env:$name" -Value $val
        }
    }
}

$envFile = Join-Path $ProjectRoot ".env"
Import-DotEnv -Path $envFile

$required = @("DB_NAME", "DB_USER", "DB_PASSWORD", "DB_HOST", "DB_PORT")
foreach ($k in $required) {
    $val = [Environment]::GetEnvironmentVariable($k, "Process")
    if ([string]::IsNullOrWhiteSpace($val)) {
        throw "Missing or empty $k in .env"
    }
}

$backupDir = Join-Path $ProjectRoot "backups"
if (-not (Test-Path -LiteralPath $backupDir)) {
    New-Item -ItemType Directory -Path $backupDir | Out-Null
}

$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$outFile = Join-Path $backupDir ("myduka_" + $stamp + ".dump")

$env:PGPASSWORD = $env:DB_PASSWORD

$pgDump = Get-Command pg_dump -ErrorAction SilentlyContinue
if (-not $pgDump) {
    throw "pg_dump not found on PATH. Add PostgreSQL bin (e.g. C:\Program Files\PostgreSQL\16\bin) to PATH, or run from a shell where it is available."
}

& $pgDump.Source `
    -h $env:DB_HOST `
    -p $env:DB_PORT `
    -U $env:DB_USER `
    -d $env:DB_NAME `
    -F c `
    -f $outFile

Write-Host "Backup written: $outFile"
