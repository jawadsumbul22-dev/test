$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $ProjectRoot

docker compose build api frontend
if ($LASTEXITCODE -ne 0) { throw 'Container build failed' }
$CommerceReports = Join-Path $ProjectRoot 'reports/verification'
New-Item -ItemType Directory -Force -Path $CommerceReports | Out-Null
docker compose run --rm --no-deps -v "${CommerceReports}:/reports" api python -m pytest -q --cov=app --cov-report=term-missing --cov-report=xml:/reports/coverage.xml --junitxml=/reports/backend-tests.xml
if ($LASTEXITCODE -ne 0) { throw 'Backend tests failed' }
Push-Location frontend
try {
    npm test
    if ($LASTEXITCODE -ne 0) { throw 'Frontend contracts failed' }
    npx tsc --noEmit
    if ($LASTEXITCODE -ne 0) { throw 'Type checking failed' }
    npm run build
    if ($LASTEXITCODE -ne 0) { throw 'Frontend build failed' }
} finally { Pop-Location }
Write-Host 'Local checks passed. Evidence is in reports/verification.' -ForegroundColor Green
