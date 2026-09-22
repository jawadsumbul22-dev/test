# API guide

Interactive OpenAPI documentation: http://localhost:8000/docs. API prefix: /api/v1. Obtain a JWT through POST /auth/token (form username/password), then use Authorization: Bearer TOKEN. Do not save real tokens in screenshots, reports or GitHub.

Core routes: /auth/me; /marketplace/merchants; /marketplace/my-report; /customers; /admin/accounts; /admin/audit; /catalog/categories; /catalog/products; /inventory/warehouses; /inventory/balances; /inventory/movements; /inventory/receive; /orders; /orders/{id}/cancel; /shipments/{id}/advance; /forecast/history.csv; /forecast/import; /forecast/run; /forecast/results; /forecast/recommendations; /forecast/evaluation; /dashboard/summary; /analytics/detail; /reports/{kind}; /monitoring/summary.

Read exact HTTP methods and schemas from the generated OpenAPI specification. Administrative writes require administrator role; stock writes accept warehouse staff; forecasting writes accept analysts; shipment progression accepts logistics staff. Customer and merchant routes enforce record ownership.

Order requests carry an idempotency_key and items. Retain the key for the same logical retry. Reusing it with changed contents returns 409. Shipment updates must follow the allowed state machine. Unknown IDs, inactive records and insufficient stock return clear errors rather than partial writes.

CSV import is multipart form data using file. Reports are downloadable CSV. All quantities and currencies must be interpreted using each report's column names and the analytics definitions.
