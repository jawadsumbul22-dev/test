# Database Data Dictionary

| Table | Purpose | Important fields and controls |
|---|---|---|
| `users` | Authenticated identities | Unique email, role, active flag, Argon2 password hash |
| `merchants` | Seller organizations | Country, verification status, notes, optional owning user |
| `customers` | Buyer profiles | Country and preferred currency; simulated data only |
| `categories` | Product classification | Unique category name |
| `products` | Marketplace catalogue | Unique SKU, merchant, category, USD base price, weight, HS-like code |
| `warehouses` | Fulfilment locations | Unique code, country, city, capacity |
| `inventory_balances` | Current product/location stock | Unique product/warehouse, on hand, reserved, reorder point |
| `stock_movements` | Immutable-style operational ledger | Receipt/reservation/release/shipment/adjustment, quantity, reference, time |
| `orders` | International commercial transaction | Unique order and idempotency key, destination, currency/rate, cost breakdown, states |
| `order_items` | Products fulfilled by an order | Product, assigned warehouse, quantity, converted unit price |
| `payments` | Simulated payment evidence | Unique order and transaction reference, amount/currency/status |
| `shipments` | Logistics entity | Unique order/tracking number, origin, destination, carrier, status |
| `tracking_events` | Shipment event history | Status, location, note, event time |
| `sales_history` | Forecast training facts | Product, warehouse, date, daily quantity |
| `forecast_results` | Daily future predictions | Date, prediction, interval, model, MAE, RMSE |
| `replenishment_recommendations` | Decision-support result | Horizon, demand, availability, recommended units, risk, rationale |
| `audit_logs` | Accountability evidence | Actor, action, entity, details, timestamp |

## Key integrity rules

- User email, merchant name, SKU, warehouse code, order number, idempotency key, payment reference, and tracking number are unique.
- One balance exists per product/warehouse pair.
- One payment and one shipment exist per order in the proof of concept.
- Foreign keys connect all commercial, inventory, logistics, and forecasting evidence.
- Application transactions protect multi-table order state.

