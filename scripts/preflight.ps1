$ErrorActionPreference = "Stop"

Write-Host "GlobalCommerce local preflight" -ForegroundColor Cyan
Write-Host "Checking Docker..."
docker version --format "Client {{.Client.Version}} / Server {{.Server.Version}}"
Write-Host "Checking Compose..."
docker compose version
Write-Host "Checking project configuration..."
docker compose config --quiet
Write-Host "Preflight passed." -ForegroundColor Green

