# GlobalCommerce: Enterprise Cross-Border Digital Commerce Platform

**Student:** Jawad Ahmad
**Programme:** Diploma in Artificial Intelligence Operations (EduQual Level 6), Al Nafi
**Assessment:** Enterprise Capstone Project 21, oral presentation and viva
**Client (fictional):** GlobalCommerce Marketplace International

---

## 1. What this project is

A **working proof of concept** of an enterprise platform for a cross-border online marketplace. It replaces disconnected systems with one platform for marketplace management, inventory, international orders, logistics tracking, AI demand forecasting and executive reporting.

**Everything is simulated:** customers, products, payments, carriers and stock. No real money, personal data or external services are used.

## 2. The business problem

The client runs products, merchants, warehouses, logistics and analytics on **separate systems**. This causes:

- **poor inventory visibility**
- **delayed order fulfilment**
- **overstocking and stock shortages**
- **slow merchant onboarding**
- **limited executive reporting**
- **an inconsistent customer experience**

## 3. What the platform does

| Module | What it does |
|---|---|
| **1. Marketplace and merchants** | Merchant registration, administrator verification, role-based access. Only verified merchants' active products can be ordered. |
| **2. Product, inventory and warehouse** | Stock receipts, reservations, deliveries and counts. Every stock change writes a movement record. Available stock = on hand minus reserved. |
| **3. Orders and logistics** | One locked transaction validates the customer, reserves stock, picks one warehouse and saves the order, payment and shipment together. Shipments move only through allowed stages with tracking history. |
| **4. AI demand forecasting** | Compares a Random Forest model with a repeat-last-week baseline on past sales, then suggests replenishment. A person approves any action. |
| **5. Executive dashboard** | Reports, CSV export and Grafana monitoring. |

## 4. Technology

- **Backend:** Python, FastAPI (OpenAPI / Swagger UI documentation)
- **Frontend:** React
- **Database and cache:** PostgreSQL, Redis (rate-limit counters)
- **Machine learning:** pandas, NumPy, scikit-learn
- **Security:** JWT authentication, role and record-ownership checks, rate limiting
- **Deployment:** Docker, Docker Compose (one bridge network, ports bound to localhost)
- **Monitoring:** Prometheus, Grafana
- **Version control:** Git, GitHub

## 5. Key results (recorded 6 September 2026)

- **Forecasting:** Random Forest **MAE 1.287 vs 1.5** for the weekly baseline (RMSE 1.453). Trained on 96 days, tested on 24 holdout days, one synthetic series.
- **Testing:** **20 backend tests passed, 89.91% line coverage**. Tests include duplicate retries, competing stock orders, repeated delivery and a backup restore.

## 6. Running locally

Requirements: Docker Desktop, 8 GB RAM minimum (16 GB recommended). No GPU needed.

```bash
docker compose up --build
```

Default local addresses:

| Service | Address |
|---|---|
| React console | http://localhost:3000 |
| API and Swagger docs | http://localhost:8000/docs |
| Grafana | http://localhost:3001 |
| Prometheus | http://localhost:9090 |

## 7. Honest limits

- **Synthetic data** and **simulated payments and carriers** only.
- One synthetic forecast series; this shows the method works, not commercial accuracy.
- **Local HTTP prototype:** no TLS, no MFA, demo secrets must be replaced.
- No load test. Commercial savings have not been measured.
- Standards (ISO/IEC 27001, NIST, OWASP and others) are used as design guides. The prototype is **not certified**.

## 8. Future work

Multiple currencies, regional warehouses, AI-driven pricing, international fulfilment centres, TLS gateway with web application firewall, managed database with backups, job queue for forecasting, real payment and carrier integrations, MFA and secret management.
