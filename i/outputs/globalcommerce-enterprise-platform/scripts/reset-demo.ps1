$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $ProjectRoot

Write-Host "This permanently resets GlobalCommerce orders, stock, accounts and monitoring history." -ForegroundColor Yellow
$CommerceConfirm = Read-Host 'Type RESET GLOBALCOMMERCE to continue, or press Enter to cancel'
if ($CommerceConfirm -cne 'RESET GLOBALCOMMERCE') { Write-Host 'Cancelled. No data was changed.'; exit 0 }
& (Join-Path $PSScriptRoot 'backup-local.ps1')
if ($LASTEXITCODE -ne 0) { throw 'Backup failed. Reset cancelled.' }
docker compose down --volumes
if ($LASTEXITCODE -ne 0) { throw 'Reset failed. Check Docker before continuing.' }
docker compose up --build -d
if ($LASTEXITCODE -ne 0) { throw 'Rebuild failed. Your database backup remains in .backups.' }
docker compose ps
