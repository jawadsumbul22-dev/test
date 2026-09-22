# User guide

Administrator: use Administration for people, merchant verification, categories, products, warehouses, stock counts and staff accounts. Use Inventory for receipts and the movement ledger. Use Orders for creation, lifecycle details, pre-dispatch cancellation and shipment progress. Use Forecasting for CSV import and model runs. Use Analytics for defined totals and seven CSV reports.

Warehouse staff: view operations, receive stock, adjust counts and cancel pre-dispatch orders. Logistics staff: view operations and advance shipments. Analysts: view operational reports and import/run forecasts. Customers: view their own profile/orders and place an order. Merchants: view owned profiles, products and performance; owned-product changes are available through authenticated API endpoints.

Every API enforces its role even if a control is disabled or absent in the interface. Use active, verified catalogue records. Read errors rather than repeating clicks. A 401 means the login is invalid, expired or deactivated; 403 means the role/object is not permitted; 409 is a state or data conflict; 422 is validation failure; 429 asks you to wait.

For a complete walkthrough see demo-script.md. For definitions see project-report.md sections 4–7. For start, stop and backup commands see installation-guide.md.
