import assert from "node:assert/strict";
import fs from "node:fs";

const consoleSource = fs.readFileSync(
  new URL("../app/components/CommerceConsole.tsx", import.meta.url),
  "utf8",
);
const layoutSource = fs.readFileSync(new URL("../app/layout.tsx", import.meta.url), "utf8");

for (const label of ["Marketplace", "Inventory", "Orders", "Forecasting", "Analytics", "Monitoring"]) {
  assert.match(consoleSource, new RegExp(label));
}

assert.ok(consoleSource.includes('request<Order>("/orders"'));
assert.ok(consoleSource.includes('`/shipments/${order.shipment.id}/advance`'));
assert.ok(consoleSource.includes('"/forecast/run"'));
assert.ok(consoleSource.includes('"/monitoring/summary"'));
assert.ok(consoleSource.includes('"/inventory/movements?limit=100"'));
assert.ok(consoleSource.includes('`/orders/${order.id}/cancel`'));
assert.ok(consoleSource.includes("function OrderDetail"));
assert.ok(consoleSource.includes("Stock movement history"));
assert.ok(consoleSource.includes("Product stock summary"));
assert.ok(consoleSource.includes("Orders created"));
assert.ok(consoleSource.includes("Checkout value in USD"));
assert.ok(consoleSource.includes("pendingOrder.current.key"));
assert.ok(consoleSource.includes("ForecastWorkbench"));
assert.ok(consoleSource.includes("AnalyticsReports"));
assert.ok(consoleSource.includes("Administration"));
assert.ok(consoleSource.includes("prefers-reduced-motion"));
assert.ok(consoleSource.includes('className="bento-grid"'));
assert.ok(consoleSource.includes("Open Grafana"));
assert.ok(consoleSource.includes("function CountUp"));
assert.ok(consoleSource.includes("function TrendChart"));

assert.match(layoutSource, /GlobalCommerce Enterprise Platform/);
assert.match(layoutSource, /\/og\.png/);
assert.doesNotMatch(layoutSource, /codex-preview|Starter Project/);

console.log("Frontend source contracts passed");
