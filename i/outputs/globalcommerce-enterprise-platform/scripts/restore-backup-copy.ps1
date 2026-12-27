param([Parameter(Mandatory=$true)][string]$BackupFile)
$ErrorActionPreference = 'Stop'
$CommerceProject = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $CommerceProject
$CommerceDump = (Resolve-Path -LiteralPath $BackupFile).Path
if (-not $CommerceDump.EndsWith('.dump')) { throw 'Select a PostgreSQL .dump backup file.' }
$CommerceRestoreDb = 'globalcommerce_restore_' + (Get-Date -Format 'yyyyMMddHHmmss')
docker cp $CommerceDump globalcommerce-postgres-1:/tmp/globalcommerce-restore.dump
if ($LASTEXITCODE -ne 0) { throw 'Backup copy failed.' }
docker compose exec -T postgres createdb -U globalcommerce $CommerceRestoreDb
if ($LASTEXITCODE -ne 0) { throw 'Could not create the separate restore database.' }
docker compose exec -T postgres pg_restore -U globalcommerce --no-owner --exit-on-error -d $CommerceRestoreDb /tmp/globalcommerce-restore.dump
if ($LASTEXITCODE -ne 0) { throw "Restore failed. Live data is unchanged. Inspect separate database $CommerceRestoreDb." }
Write-Host "Backup restored into separate database: $CommerceRestoreDb" -ForegroundColor Green
Write-Host 'The live application database was not replaced. Inspect the restored copy before planning any database switch.'
