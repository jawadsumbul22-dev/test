# Requirements to evidence

| Assessment area | Implementation | Verification / demonstration |
| --- | --- | --- |
| Marketplace registration and verification | administration.py, api.py; Administration People | Customer registration/deactivation and merchant verification tests |
| Account management and merchant reporting | access.py, security.py, administration.py; MerchantReport.tsx | Cross-customer rejection and owned-product authorization tests |
| Inventory and catalogue | models.py, administration.py; Inventory and Catalogue | Receipt retry, capacity, reserved-stock adjustment tests |
| Warehouses and analytics | administration.py report_data | Unit capacity, utilization and CSV reports |
| Orders and international costing | services/orders.py | Line/charge reconciliation; same-key/conflicting-key tests |
| Logistics visibility and history | strict shipment transition service; Orders detail | Invalid transition, delayed cancellation and concurrent delivery tests |
| AI sales preprocessing and forecasts | history.py, services/forecasting.py; ForecastWorkbench | Atomic CSV validation, future dates, recursive holdout and baseline evidence |
| Replenishment and uncertainty | forecast recommendations and evaluation metadata | Snapshot labelling, illustrative bounds and human review |
| Executive analytics | report_data and seven CSV reports | Export tests and cross-dashboard definitions |
| Security and operations | JWT, Argon2, roles, locks, Redis, Prometheus, Grafana | Regression suite, concurrency JSON and dated scan results |
| Engineering diagrams | diagrams/01 through 18 | Editable Mermaid sources and rendered index |
| Report and presentation | final DOCX/PPTX plus source Markdown | Speaking notes, demo script, viva preparation |
| GitHub submission | Deferred at student's request | Student reviews and uploads personally |

This maps implemented assessment features, not production certification or a guaranteed examination mark. External commerce providers remain explicitly simulated.
