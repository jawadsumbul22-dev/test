param([switch]$Rebuild)
$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $ProjectRoot

if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    throw "Docker is not installed or not on PATH. Install/start Docker Desktop first."
}
docker info --format '{{.ServerVersion}}'
if ($LASTEXITCODE -ne 0) {
    throw "Docker is not running. Open Docker Desktop, wait for the engine to start, then run this script again."
}
if ($Rebuild) { docker compose up --build -d --wait --wait-timeout 180 }
else { docker compose up -d --wait --wait-timeout 180 }
if ($LASTEXITCODE -ne 0) { throw "Startup failed. Run docker compose logs --tail 80 to inspect the error. Your data has not been reset." }
docker compose ps

Write-Host "" 
Write-Host "GlobalCommerce: http://localhost:3000" -ForegroundColor Green
Write-Host "API documentation: http://localhost:8000/docs"
Write-Host "Grafana: http://localhost:3001 (admin / admin)"
Write-Host "Prometheus: http://localhost:9090"
