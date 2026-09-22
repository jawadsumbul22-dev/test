# Start and stop on Windows

Prerequisites: Docker Desktop with Linux containers, virtualization/WSL2 working, 16 GB RAM recommended. Docker supplies PostgreSQL, Redis and app runtimes. GitHub is not required for local use.

Open Docker Desktop and wait until its engine is running. In Command Prompt or PowerShell, run:

```powershell
cd "C:\Users\HP\Documents\Codex\2026-08-16\i\outputs\globalcommerce-enterprise-platform"
docker version
docker compose up -d --build
docker compose ps
```

A missing docker_engine pipe means the engine is stopped, not a problem with this project. Start Docker Desktop before retrying. The first build needs Internet access and may take several minutes. Later starts reuse images and saved volumes.

Console: http://localhost:3000. API docs: http://localhost:8000/docs. Grafana: http://localhost:3001. Prometheus: http://localhost:9090.

Demo app login: admin@globalcommerce.local / Admin123!. Initial Grafana login: admin / admin unless changed. All published ports bind only to localhost. These are not public-deployment settings.

Stop without deleting data: docker compose stop. Start again: docker compose up -d. Inspect problems: docker compose logs --tail 80 api frontend. Readiness: http://localhost:8000/ready.

Command Prompt does not recognize Set-ExecutionPolicy. Run scripts from either shell as: powershell -ExecutionPolicy Bypass -File .\scripts\backup-local.ps1. This does not permanently change execution policy.

Backups are in .backups and must stay out of GitHub. The reset script erases demo volumes only after an explicit confirmation and successful database backup; do not use it as a normal start command. Do not reset during your exam.

Local frontend development additionally needs Node 22.13+ and npm ci in frontend. Run npm test, npx tsc --noEmit and npm run build. The Sites scaffold is preserved but no hosting workflow is used. PostgreSQL, not D1, stores this project's data.
