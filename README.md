# GlobalCommerce Enterprise Platform

A local assessment proof of concept for an enterprise cross-border digital marketplace. The platform integrates merchant governance, product and warehouse inventory, international order processing, simulated payments, logistics visibility, AI-assisted demand forecasting, and executive commerce analytics.

Start with [START_HERE.md](START_HERE.md) for the final report, 19-slide presentation, demonstration script, diagrams and verification evidence. Use files containing **Final** rather than the earlier draft artifacts. Nothing has been uploaded to GitHub. Remaining verification limitations are recorded in [the completion checklist](docs/completion-checklist.md).

**Student:** Jawad Ahmad  
**Qualification:** EduQual Level 6 Diploma in Artificial Intelligence Operations  
**Assessment client:** GlobalCommerce Marketplace International (fictional)

## What is working

- JWT authentication and role-based access for administrators, merchants, customers, warehouse, logistics, and analyst roles.
- Merchant registration, verification status, customer accounts, product catalogue, and marketplace statistics.
- Three simulated regional warehouses with stock balances, reservations, movement history, and low-stock controls.
- Transactional international checkout with idempotency, warehouse assignment, inventory locking, simulated exchange rates, shipping, duty, tax, and payment authorization.
- Shipment creation and auditable progression through picked, in transit, customs clearance, out for delivery, delivered, and delayed states.
- CPU Random Forest versus weekly-baseline forecasting with lag features, chronological holdout validation, MAE/RMSE, illustrative uncertainty ranges, safety stock, and replenishment recommendations.
- Unified bento-grid command center combining executive commerce KPIs, inventory risk, logistics activity, forecast signals, and selected Prometheus service-health metrics, with Grafana available for detailed investigation.
- Unit/integration workflow tests, GitHub-ready quality workflow, Postman collection, and all 18 required editable diagrams.

## Quick start on Windows 10

Requirements: Docker Desktop using Linux containers, Docker Compose, 16 GB RAM, and approximately 12 GB free disk space.

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\start-local.ps1
```

Open:

After source changes, add `-Rebuild` to the startup command. Normal startup reuses local images and preserves database volumes. The command above works from Command Prompt or PowerShell.

| Service | Address | Credentials |
|---|---|---|
| GlobalCommerce UI | http://localhost:3000 | `admin@globalcommerce.local` / `Admin123!` |
| API documentation | http://localhost:8000/docs | Use the UI-issued JWT or OAuth2 login |
| Grafana | http://localhost:3001 | `admin` / `admin` |
| Prometheus | http://localhost:9090 | None in the local environment |

Stop without deleting data:

```powershell
.\scripts\stop-local.ps1
```

Reset only this project's Docker volumes and restore the deterministic demo data:

```powershell
.\scripts\reset-demo.ps1
```

## Demonstration journey

1. Sign in as the local administrator.
2. Review the verified merchant and international customer.
3. Inspect products and stock across Dubai, London, and Karachi.
4. Create a GBP order for a UK destination.
5. Explain the landed-cost calculation and transactional inventory reservation.
6. Advance the shipment through the logistics lifecycle.
7. Run the seven-day forecast and inspect replenishment risk.
8. Show executive KPIs, Swagger/OpenAPI, Prometheus, and Grafana.

## Architecture choice

The project uses a **modular monolith** rather than many microservices. This preserves enterprise module boundaries while remaining reliable on an 8-16 GB assessment laptop. FastAPI modules share one PostgreSQL database and can later be separated behind events or APIs when scale, independent deployment, or team ownership justifies the operational cost.

```text
React console
    |
FastAPI modular application
    |-- Marketplace and merchant management
    |-- Catalogue, inventory, and warehouse management
    |-- International orders and logistics
    |-- AI-assisted forecasting
    `-- Executive analytics
    |
PostgreSQL + Redis + Prometheus/Grafana
```

## Repository map

```text
backend/          FastAPI application, domain models, services, and tests
frontend/         React/Vinext operations console
infrastructure/   Prometheus and Grafana provisioning
diagrams/         All 18 editable Mermaid diagram sources
docs/             Architecture, guides, report source, demo, and viva material
postman/          Executable API demonstration collection
scripts/          Windows preflight, start, stop, reset, and test commands
reports/          Generated test, model, and security evidence
```

## Responsible AI boundary

Forecast output is decision support, not an autonomous purchasing instruction. Every recommendation displays its demand basis, available stock, safety-stock logic, model error, and limitations. Operational implementation requires human validation. Development-assistance disclosure is maintained in [AI_USAGE.md](AI_USAGE.md).

## Assumptions

- Customers, merchants, products, exchange rates, payments, duties, shipments, and sales histories are simulated.
- The local environment uses HTTP; a real deployment requires TLS, managed secrets, backups, and protected monitoring access.
- Currency conversion is a deterministic demo snapshot, not a financial-market feed.
- Duty and tax calculations demonstrate orchestration only and are not legal or customs advice.
- The proof of concept demonstrates enterprise design but does not execute five million real daily transactions.

## Evidence index

- [Requirements traceability](docs/requirements-traceability.md)
- [Architecture and decisions](docs/architecture.md)
- [Installation and deployment](docs/installation-guide.md)
- [User and administrator guide](docs/user-guide.md)
- [Forecasting model evaluation](docs/model-evaluation.md)
- [Security and standards mapping](docs/security-and-standards.md)
- [Testing strategy](docs/testing.md)
- [Live demonstration script](docs/demo-script.md)
- [Viva preparation](docs/viva-preparation.md)
- [Project report source](docs/project-report.md)

## Important local-only status

This copy is intentionally local. It has not been pushed to GitHub or deployed to any hosting provider. A private repository can be created later by the student after local review and approval.
