# Architecture and Engineering Decisions

## Communication objective

The platform demonstrates how a centralized, observable commerce system can replace disconnected merchant, inventory, order, logistics, forecasting, and reporting tools while remaining runnable on a 16 GB Windows laptop.

## Component responsibilities

### React operations console

- Authenticated operational and executive interface.
- Marketplace, inventory, order, forecasting, and analytics views.
- No authoritative business state is stored in the browser.
- JWT is kept only for the browser session.

### FastAPI modular application

- REST contracts and OpenAPI documentation.
- JWT authentication and role authorization.
- Transactional order and inventory coordination.
- Simulated landed-cost and payment logic.
- Logistics state management.
- Forecast orchestration and KPI aggregation.
- Security headers, request identifiers, rate limiting, and Prometheus metrics.

### PostgreSQL

- Authoritative relational store.
- Unique idempotency keys and business identifiers.
- Transactional inventory reservation with row locks.
- Audit, stock movement, payment, and tracking histories.

### Redis

- Per-IP local rate-limit counters.
- A future location for short-lived caching and background-job coordination.
- Failure is treated as degraded control functionality rather than loss of transactional commerce state.

### Forecasting service

- Runs inside the modular application to meet laptop constraints.
- Uses small product/warehouse datasets and one CPU thread.
- Stores forecasts and recommendations back in PostgreSQL.
- Can later be separated into an asynchronous worker.

### Prometheus and Grafana

- Prometheus scrapes request count and latency metrics.
- Grafana is provisioned automatically with request-rate, p95-latency, and HTTP-status panels.

## Critical transaction boundary

Order creation is atomic:

1. Validate customer access and lock the customer; compare any existing idempotency key with the full payload.
2. Validate products and currency.
3. Lock candidate inventory rows.
4. Select one warehouse with enough available stock for every item, favouring available quantity.
5. Reserve inventory and record movements.
6. Calculate exchange, shipping, duty, and tax.
7. Create simulated payment authorization.
8. Create shipment and first tracking event.
9. Write an audit event.
10. Commit all changes together.

Any exception rolls the transaction back. This prevents a confirmed order without stock, payment, or shipment evidence.

## Failure and recovery design

| Failure | Current behavior | Enterprise evolution |
|---|---|---|
| PostgreSQL unavailable | Readiness fails; transactional requests fail safely | Multi-zone managed database, replicas, tested backups |
| Redis unavailable | Rate limiting degrades; core orders remain available | Redis Sentinel/cluster and fail-closed policy for sensitive routes |
| Duplicate order request | Existing order returned by unique idempotency key | Durable API gateway idempotency and event deduplication |
| Insufficient stock | HTTP 409; no partial state committed | Alternative warehouse split or back-order workflow |
| Forecast failure | Existing operational data remains available | Background queue, retries, last-known-good forecast |
| Logistics delay | Shipment enters delayed state with event history | Carrier webhook integration and escalation rules |
| Frontend unavailable | API and data remain intact | Replicated static edge deployment |

## Scaling path

The proof of concept does not process five million real transactions per day. A credible scale-up path is:

1. Run multiple stateless API replicas behind a load balancer.
2. Add connection pooling and PostgreSQL read replicas.
3. Partition large order, event, and sales tables by time or region.
4. Introduce a message broker/outbox for order, stock, shipment, and analytics events.
5. Separate forecasting, logistics integration, and analytics workloads.
6. Add CDN/edge caching for catalogue reads.
7. Use regional data placement and disaster recovery objectives.
8. Establish SLOs, distributed tracing, alerting, and capacity testing.

## Architecture decision records

### ADR-001: Modular monolith

**Decision:** one FastAPI deployment with explicit domain modules.  
**Reason:** lower resource cost, reliable local demonstration, simple transactions.  
**Alternative:** independent microservices.  
**Trade-off:** reduced independent scaling in exchange for lower operational complexity.  
**Evolution trigger:** separate teams, deployment cadence, or workload profiles require isolation.

### ADR-002: PostgreSQL inventory reservation

**Decision:** reserve stock with a database transaction and row lock.  
**Reason:** avoid overselling under concurrent orders.  
**Alternative:** read-then-update without locking or Redis-only stock.  
**Trade-off:** contention on very hot SKUs; mitigate later with partitioning or reservation services.

### ADR-003: Lightweight explainable forecasting

**Decision:** Random Forest versus a seasonal-naive baseline, with past-only features and fixed-origin recursive chronological evaluation.  
**Reason:** no GPU, small data, nonlinear patterns, clear feature explanation.  
**Alternative:** Prophet, ARIMA, gradient boosting, or deep learning.  
**Trade-off:** recursive forecasts accumulate error; compare models and retrain as evidence grows.
