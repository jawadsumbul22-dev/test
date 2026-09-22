# GlobalCommerce Enterprise Platform
Jawad Ahmad | Diploma in Artificial Intelligence Operations, EduQual Level 6
Local assessment release | 6 September 2026

## 1. Purpose and scope
This project connects marketplace records, inventory, international orders, shipment visibility, demand planning and executive reporting in one local application. The assigned title is: Design and Implementation of an Enterprise Cross-Border Digital Commerce Platform for Marketplace Management, Intelligent Inventory Optimization, AI-Assisted Demand Forecasting, International Order Processing, Logistics Visibility, and Executive Commerce Analytics.

The problem is inconsistent information across separate sales, warehouse and logistics systems. A customer order must reserve genuine available stock, keep its charge components and currency, and remain traceable through delivery. Managers also need clear stock, order and financial definitions.

The delivered scope is a working assessment proof of concept on a Windows laptop with 16 GB RAM. It uses real persistence, authentication, transactions, model execution and monitoring. External payments, carrier events, exchange rates, duties, tax rules and seed sales are simulated. It is not a live trading service, certified system or tested five-million-transactions-per-day deployment.

The assessment materials supplied by the college define the project and evidence expectations. This report and the slide notes support explanation and demonstration; they do not establish an examination mark. Jawad must personally rehearse, understand and defend the implementation. GitHub upload remains a separate student action and has not been performed.

## 2. Architecture and design decisions
The React interface provides a bento-grid workspace. The browser calls FastAPI directly on localhost with a bearer token. FastAPI is a modular monolith: administration, catalogue, orders, inventory, forecasting and reports share one application and relational database. PostgreSQL stores business records. Redis provides rate-limit counters, not the authoritative inventory. Prometheus scrapes request metrics; Grafana visualizes them. Docker Compose runs six services.

This design fits the available laptop and short assessment schedule. PostgreSQL transactions suit the connected order, stock, payment and shipment records. A modular monolith avoids distributed transactions and separate deployments for each feature. Forecasting uses a small CPU model inside the API; longer production jobs would require background workers.

Ports are bound to 127.0.0.1. Services communicate on a single Compose bridge, not separate security zones. HTTP and demonstration credentials remain local conveniences. The enterprise network diagram distinguishes this implementation from a future TLS, WAF and private-subnet design.

The implementation is organized in backend/app, frontend/app, infrastructure, scripts, tests, diagrams, docs and reports. Eighteen editable Mermaid diagrams cover architecture, workflows, network flows, DFDs, an ERD and an end-to-end sequence. The ERD is conceptual; model definitions are authoritative for column types and constraints.

## 3. Marketplace and administration
An administrator registers customers and linked login accounts, registers merchants, changes merchant verification status, maintains categories and products, and manages staff access. Products have an SKU, merchant, category, price, weight, customs-code field and active flag. Merchants use pending, verified and suspended states. Only active products from verified merchants can be ordered.

The Administration workspace includes people, catalogue, warehouses, access and audit controls. Customer deactivation also disables the linked login. Staff roles are administrator, warehouse, logistics and analyst. Self-deactivation is blocked. Records are deactivated instead of deleted, preserving order history.

Customer requests are restricted to their own profile and orders. Merchant reports show only their products and order lines, excluding cancelled orders and other merchants' customer details. Merchants can manage their own products through the API. Staff access is intentionally cross-merchant for enterprise operations; this is not strict tenant isolation for each staff account.

Validation rejects duplicate SKUs and category names, unknown foreign keys, invalid quantities and unsupported currencies. Administrative changes create audit entries. Audit display is limited to recent records and is not tamper-proof external logging. Production would add MFA, external identity, finer staff scopes and a formal merchant due-diligence process.

## 4. Inventory and warehouse integrity
Each product and warehouse pair has on-hand, reserved and available units. Available equals on hand minus reserved. A new order increases reserved stock and reduces available stock. A cancellation before dispatch releases the reservation. In this prototype, delivery decreases both on-hand and reserved stock; dispatch does not yet transfer stock to a separate in-transit ledger.

Example: start with 120 on hand, 0 reserved and 120 available. Ordering 2 units gives 120, 2 and 118. Delivery gives 118, 0 and 118. A separate 2-unit order cancelled before dispatch would return its available units. Receiving 10 units increases on hand and available by 10 without changing reserved units.

Receipts have references. Retrying the same receipt reference and quantity returns the prior result; conflicting quantities are rejected. Warehouse capacity is measured in units, not cubic volume. A locked warehouse record protects capacity checks. Stock-count adjustments cannot reduce on hand below reserved and require an audit reason.

Orders reserve only when one warehouse can satisfy every requested product. Candidate inventory rows are locked in a consistent order. The allocation favours available quantity, not distance or cost. Movements explain reservations, releases, receipts, adjustments and delivery deductions. Seeded opening stock is a starting balance, so summing later movements alone does not reconstruct it.

## 5. International orders and logistics
Order creation validates customer access, active status, products and quantities. It locks the customer before checking the idempotency key. The same key and matching payload returns the existing order. A changed customer, item list, currency or destination with that key is rejected. Candidate stock is locked before availability is used to reserve units.

Creation commits the order, lines, reservation movements, simulated payment authorization, shipment and audit entry together. A failed request rolls back rather than leaving a partly created order. The client retains the key for a retry of the same request after a network interruption.

Each order stores its currency and exchange rate. Line prices and charge components are rounded to two decimals. The displayed total equals merchandise subtotal plus shipping, duty and tax. The five supported currencies are USD, GBP, AED, PKR and EUR. Rates and charge formulas are demonstration rules, not current trade or tax advice.

The normal shipment path is created, picked, in transit, customs clearance, out for delivery, delivered. In-transit, customs and out-for-delivery shipments can be marked delayed. Delayed shipments can recover to a valid operational state. Each event records a location, note and time. The UI supports the normal path and delay marking; the API also accepts the other allowed recovery states.

Cancellation is allowed only before dispatch. Delivery locks the same order used by cancellation, captures the simulated payment and deducts stock once. Repeated delivery and invalid transitions return a conflict. Cancellation uses the simulated refunded status; this is not a real payment-provider refund or an implemented returns process.

## 6. Forecasting and responsible use
The Forecasting workspace exports a CSV template/history, imports validated daily sales, runs a one-to-thirty-day horizon, and displays daily predictions, comparison metrics and replenishment recommendations. Import columns are sku, warehouse_code, sale_date and quantity. The importer validates all rows before updating supplied date keys. Files are limited to 2 MB and 20,000 rows; duplicate keys, future dates and unknown catalogue codes are rejected.

Sales history is a separate seeded or imported dataset. Creating or delivering an order does not automatically append a training sale. Importing history clears current forecasts and recommendations, while previous evaluation records remain. New order activity changes live stock; recommendations remain labelled with the stock snapshot from their run until forecasting is rerun.

Eligible product/warehouse series need at least 35 daily observations, with latest history within 90 days. Missing calendar days mean zero demand. The earlier 80 percent of history trains the model and the later 20 percent evaluates it. Features use lag 1, 7 and 14, a shifted seven-day mean, weekday and trend.

Random Forest predictions are evaluated recursively from a fixed origin without substituting future holdout actuals into later predictions. A seasonal-naive baseline repeats the last seven training days. The lower holdout MAE selects the model. The model is refitted on all eligible history, stale dates are bridged, and future output starts tomorrow.

MAE is average absolute unit error; RMSE penalizes larger misses. Ranges use historical residuals and a widening heuristic; they are illustrative, not calibrated 95 percent confidence intervals. Replenishment is max(0, ceiling(predicted demand + safety stock - available stock)). Safety stock is a heuristic based on error and horizon.

The same holdout selects the model, so its metrics are not an independent final test. Synthetic data cannot establish real commercial accuracy. A deployment needs real-data rolling-origin evaluation, drift monitoring, supplier lead times and calibrated inventory policies. Recommendations never create purchase orders automatically; a person must review them.

## 7. Executive analytics and monitoring
Business totals use explicit definitions. Orders created includes cancelled orders. Active orders are confirmed, fulfilling or shipped. Units ordered excludes cancelled orders. Available inventory is the sum of on hand minus reserved across warehouses. The warehouse table provides the underlying balances.

Merchandise value includes goods only. Checkout value includes goods, shipping, duty and tax. Captured payments include delivered orders with captured status. Reports normalize values to USD using each stored order rate. These values differ legitimately; neither all checkout value nor all authorized payments should be called earned revenue.

Delivery completion is delivered shipments divided by non-cancelled shipments. It is not an on-time delivery rate because promised dates are not stored. Warehouse utilization is recorded on-hand units divided by unit capacity. Financial, orders, deliveries, inventory, warehouse, merchant and forecast reports are downloadable CSV files. Orders CSV has one row per line: order totals repeat and must not be summed across lines.

The console handles business operations. Prometheus stores technical time series, and Grafana displays request rate, p95 latency and response statuses. Request rate counts API requests, not orders. P95 latency is the duration below which approximately 95 percent of measured requests fall; it is not the average. HTTP 200 means a successful response, 201 indicates resource creation and 401 indicates authentication rejection.

The integrated Monitoring page shows a point-in-time API response check, five-minute rate summaries and recent trends. It does not claim measured 100 percent uptime. Missing measurements are labelled warming or unavailable. A restart or short observation period can temporarily leave sparse charts.

## 8. Verification and security evidence
The local verification directory records dated outputs rather than unsupported completion claims. The backend regression suite contains 20 passing tests in the recorded run, with approximately 90 percent application line coverage. Coverage does not prove all behaviours correct; branch coverage and production load are not measured.

The suite covers authentication, roles and object ownership, administration, stock capacity, stock adjustments, receipt retries, order cost components, idempotency conflicts, invalid shipment transitions, cancellation, CSV import validation, report exports, forecast dates and evaluation output, and rate-limit response headers. SQLite isolates most functional tests from the user's database.

A separate PostgreSQL test verifies actual concurrent transactions in a disposable database. Eight identical concurrent requests return one order ID. Competing reservations do not oversell the available stock. Concurrent delivery requests produce one success and no duplicate deduction. The saved JSON records exact outcomes. This is focused safety testing, not an enterprise throughput benchmark.

The final dependency, source and container reports must be read with their scope and date. Source scanning is not a penetration test. Filesystem dependency scans do not cover every operating-system package in an image. Development tools and non-production default credentials require review before any public deployment.

Security controls include Argon2 password hashing, signed expiring JWTs, active-account checks, role and ownership enforcement, input validation, transactional locks, request IDs, security headers and Redis rate limiting. Redis failures currently fail open to preserve local availability. A production policy should explicitly decide fail-open versus fail-closed behaviour.

## 9. Operation, recovery and assessment
Start Docker Desktop and wait for the engine to run. From the project folder, run docker compose up -d --build, then docker compose ps. Open http://localhost:3000 for the console, http://localhost:8000/docs for API documentation, http://localhost:3001 for Grafana and http://localhost:9090 for Prometheus.

The local demo administrator is admin@globalcommerce.local with password Admin123!. Grafana begins with admin/admin unless it was changed. These credentials are for the localhost demonstration only. Never expose them in a public deployment or upload private account data.

Use scripts/backup-local.ps1 to create a PostgreSQL dump before risky changes. Normal shutdown is docker compose stop. Do not use down --volumes unless deliberately resetting the demo. The reset script requires an explicit phrase and a successful backup first. Existing live records and monitoring volumes were preserved during the completion work.

For the exam, prepare a 15-to-20-minute presentation, a five-to-ten-minute live demonstration and answers for a 30-to-40-minute interview, subject to the college's confirmed schedule. Rehearse a two-unit order, reservation, cancellation or delivery, a forecast run, a CSV report and monitoring. Record starting quantities instead of relying on fixed seeded numbers.

Use the final slides and their speaker notes, the demonstration script, viva preparation and numbered diagrams. Make a clearly labelled backup recording yourself. Upload the reviewed source and required evidence to your own private GitHub repository only when satisfied and confirm examiner access. No repository has been uploaded by this completion workflow.

## 10. Evaluation, limitations and references
The proof of concept demonstrates connected business records, safer stock reservations, controlled shipment transitions, role-aware administration, evaluated demand planning and operational visibility. Its value is the working integration and explainable decisions. Cost reductions, better forecasts and enterprise-scale throughput are objectives to measure in a real pilot, not established outcomes.

Future work includes real payment and carrier adapters, current exchange and trade rules, split shipments, returns, procurement, MFA, managed secrets, TLS, background forecasting, transactional integration events, calibrated forecasts, supplier lead times, query pagination and load testing. Monetary values are stored in floating-point database columns despite two-decimal calculation rules; a production financial ledger should use fixed-precision numeric types and a migration plan.

The standards mapping is conceptual, not a certification claim: ISO 8000 and GS1 inform data-quality and product identifiers; ISO 9001 informs repeatable processes; ISO 28000 informs supply-chain traceability; ISO/IEC 27001, 27017 and 27018 inform information/cloud/privacy controls; ISO/IEC 42001 and NIST AI RMF inform responsible model governance; NIST CSF, OWASP, CIS, COBIT and ITIL inform security and operations. See security-and-standards.md for evidence and gaps.

Assessment sources: Oral Presentation Exam Guide.pdf; Jawad Ahmad _Exam Topic for Oral Presentation_DAIOL6.pdf; Sample Presentation EduQual Diplomas (1).pptx, supplied by the student. Implementation sources: backend/app, frontend/app, docker-compose.yml and reports/verification. Public framework references are listed in security-and-standards.md.

AI tools assisted implementation and preparation. The student must accurately describe that assistance, review the work, and demonstrate personal understanding. The supplied guide's responsible-use expectations are preserved; assistance does not establish unaided authorship or guarantee a 90 percent grade.
