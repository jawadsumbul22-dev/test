# Viva practice: simple answers with evidence

Use this pattern: what it does, why that decision was made, where it is implemented, and its limitation. Do not memorize words you cannot explain.

## Business and architecture
- What is a marketplace? A place where multiple merchants offer products and customers place orders. This project manages those records and their operations.
- What problem does it solve? Stock, orders and shipment information stay connected instead of being reconciled across separate tools.
- Why a modular monolith? One API and shared transactions fit this laptop and deadline. Microservices would add deployment and distributed-failure complexity.
- Why PostgreSQL? Related records and atomic transactions are central to order correctness.
- What does Redis do? It counts requests for rate limiting. It is not the inventory database.
- What does Docker do? It runs the six services in repeatable, isolated environments with persistent volumes.

## Orders and inventory
- When does a product quantity decrease? Available decreases when reserved. In this POC, recorded on hand decreases at delivery. A receipt increases on hand and available.
- Why do two dashboards show different numbers? Compare scope, unit, currency and timestamp. Available is not on hand; checkout value is not captured payment; forecast stock is a run snapshot.
- How is overselling prevented? Lock candidate balances, check stock inside the transaction and reserve atomically. Focused concurrent PostgreSQL tests verify competing requests.
- What is idempotency? Repeating the same logical order request returns the same order. Reusing its key for a different payload is rejected.
- What is rollback? If a transaction fails, uncommitted changes are discarded so a partial order is not saved.
- Can an order use multiple warehouses? Not now. One warehouse must satisfy all items. Split fulfilment is future work.
- Can a delivered shipment be delivered again? No. The state machine and shared order lock reject it; concurrent tests confirm no double deduction.
- How real are payments and duties? They are simulations. Real providers and jurisdiction rules require separate integrations and validation.

## Forecasting
- What is forecasting? Estimating future demand from historical patterns, with uncertainty.
- What data is used? Separate seeded or imported daily product/warehouse sales. Orders do not automatically write training history.
- Why these features? Recent lags, a past-only rolling mean, weekday and trend describe recurring and recent demand patterns.
- Why not shuffle the data? Future observations must not help predict earlier observations during evaluation.
- What is recursive prediction? Each predicted day can become an input for the next day, so errors can accumulate.
- Why compare a baseline? A complex model should be compared with a simple repeating weekly pattern. The lower holdout MAE selects the model.
- What are MAE and RMSE? Both measure errors in units. MAE averages absolute misses; RMSE penalizes big misses more.
- Are the ranges guaranteed? No. They are illustrative residual-based ranges, not calibrated 95 percent confidence.
- What is a recommendation? Demand plus safety stock minus available stock, floored at zero. It does not automatically buy stock.
- What is the main model limitation? Synthetic data and model selection on the same holdout. Real-data rolling-origin testing is needed.

## Security and evidence
- Authentication versus authorization? Authentication identifies you; authorization checks whether you may access or change a record.
- How are passwords stored? Argon2 hashes, not plaintext. Never show tokens or passwords in the presentation.
- What do the tests prove? Specific functional and concurrency cases passed. They do not prove every future input or production performance.
- What is p95? Approximately 95 percent of measured requests completed within that duration. It is not average latency.
- What are the three dashboards? The commerce console handles business; Prometheus stores metrics; Grafana draws technical graphs.
- Are standards certifications claimed? No. The controls are conceptually mapped to frameworks and gaps are stated.
- What if the API fails? Inspect readiness and logs, use request IDs, verify persisted state before retrying, and restore from a checked backup if necessary.
- How were AI tools used? Describe assistance honestly and explain what you personally reviewed, tested and understood.

## Practice routine
Rehearse the opening and closing without slides. Explain create_order, advance_shipment and run_forecasts from source. Perform the demo twice using different quantities. Ask someone to challenge one security rule and one forecast limitation. Personally record a backup demonstration. No preparation can guarantee 90 percent; clear evidence and understanding are essential.
