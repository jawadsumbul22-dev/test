param([string]$OutputDirectory)
$ErrorActionPreference = "Stop"
$CommerceProject = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $CommerceProject
if (-not $OutputDirectory) { $OutputDirectory = Join-Path $CommerceProject '.backups' }
New-Item -ItemType Directory -Force -Path $OutputDirectory | Out-Null
$CommerceBackup = Join-Path (Resolve-Path -LiteralPath $OutputDirectory).Path ("globalcommerce-" + (Get-Date -Format 'yyyyMMdd-HHmmss') + '.dump')
docker compose exec -T postgres pg_dump -U globalcommerce -d globalcommerce -Fc -f /tmp/globalcommerce-backup.dump
if ($LASTEXITCODE -ne 0) { throw 'Database backup failed. No reset or restore was performed.' }
docker cp globalcommerce-postgres-1:/tmp/globalcommerce-backup.dump $CommerceBackup
if ($LASTEXITCODE -ne 0) { throw 'Could not copy the backup to Windows.' }
Write-Host "Backup saved: $CommerceBackup" -ForegroundColor Green
