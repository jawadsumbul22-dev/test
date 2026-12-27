"use client";

import { FormEvent, useCallback, useEffect, useMemo, useRef, useState } from "react";
import Administration from "./Administration";
import { MerchantReport } from "./MerchantReport";
import { AnalyticsReports, ForecastWorkbench } from "./Insights";

const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

type Tab = "overview" | "marketplace" | "inventory" | "orders" | "forecast" | "analytics" | "monitoring" | "administration";
type Profile = { id: string; full_name: string; role: string };
type Merchant = { id: string; company_name: string; country_code: string; status: string; created_at: string };
type Customer = { id: string; display_name: string; country_code: string; preferred_currency: string; is_active: boolean };
type Product = { id: string; sku: string; name: string; unit_price_usd: number; merchant_id: string; weight_kg: number; hs_code: string; active: boolean };
type Warehouse = { id: string; code: string; name: string; city: string; country_code: string; capacity_units: number };
type Inventory = { id: string; product_id: string; warehouse_id: string; on_hand: number; reserved: number; available: number; reorder_point: number };
type StockMovement = { id: string; inventory_id: string; movement_type: string; quantity: number; reference: string; created_at: string };
type Shipment = { id: string; tracking_number: string; carrier: string; status: string; origin_country: string; destination_country: string; events: { status: string; location: string; note: string; occurred_at: string }[] };
type OrderItem = { product_id: string; warehouse_id: string; quantity: number; unit_price: number };
type Payment = { provider: string; transaction_reference: string; amount: number; currency: string; status: string; created_at: string };
type Order = { id: string; order_number: string; customer_id: string; destination_country: string; currency: string; exchange_rate: number; subtotal: number; shipping_amount: number; duty_amount: number; tax_amount: number; total_amount: number; status: string; payment_status: string; created_at: string; items: OrderItem[]; payment?: Payment; shipment?: Shipment };
type Recommendation = { id: string; product_id: string; warehouse_id: string; predicted_demand: number; available_stock: number; recommended_quantity: number; risk_level: string; rationale: string };
type Summary = { active_merchants: number; customers: number; products: number; warehouses: number; total_orders: number; orders_in_motion: number; confirmed_orders: number; fulfilling_orders: number; shipped_orders: number; delivered_orders: number; cancelled_orders: number; total_order_units: number; inventory_on_hand: number; inventory_reserved: number; inventory_available: number; inventory_units: number; low_stock_skus: number; gross_merchandise_value: number; on_time_delivery_rate: number; recent_orders: Order[]; recommendations: Recommendation[] };
type MetricPoint = { timestamp: string; value: number };
type Monitoring = { api_status: string; metrics_status: string; request_rate_per_second: number; p95_latency_ms: number; error_rate_percent: number; observed_at: string; request_rate_history: MetricPoint[]; latency_history: MetricPoint[]; error_rate_history: MetricPoint[] };

const labels: Record<Tab, string> = {
  overview: "Command center",
  marketplace: "Marketplace",
  inventory: "Inventory",
  orders: "Orders",
  forecast: "Forecasting",
  analytics: "Analytics",
  monitoring: "Monitoring",
  administration: "Administration",
};

const monitoringFallback: Monitoring = {
  api_status: "unknown",
  metrics_status: "warming_up",
  request_rate_per_second: 0,
  p95_latency_ms: 0,
  error_rate_percent: 0,
  observed_at: new Date(0).toISOString(),
  request_rate_history: [],
  latency_history: [],
  error_rate_history: [],
};

const money = (value: number, currency = "USD") =>
  new Intl.NumberFormat("en-US", { style: "currency", currency, minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(value || 0);

export default function CommerceConsole() {
  const [token, setToken] = useState("");
  const [profile, setProfile] = useState<Profile | null>(null);
  const [revision, setRevision] = useState(0);
  const pendingOrder = useRef<{ body: string; key: string } | null>(null);
  const [tab, setTab] = useState<Tab>("overview");
  const [loading, setLoading] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [summary, setSummary] = useState<Summary | null>(null);
  const [monitoring, setMonitoring] = useState<Monitoring>(monitoringFallback);
  const [merchants, setMerchants] = useState<Merchant[]>([]);
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [products, setProducts] = useState<Product[]>([]);
  const [warehouses, setWarehouses] = useState<Warehouse[]>([]);
  const [inventory, setInventory] = useState<Inventory[]>([]);
  const [movements, setMovements] = useState<StockMovement[]>([]);
  const [orders, setOrders] = useState<Order[]>([]);
  const [recommendations, setRecommendations] = useState<Recommendation[]>([]);
  const [email, setEmail] = useState("admin@globalcommerce.local");
  const [password, setPassword] = useState("Admin123!");
  const [selectedCustomer, setSelectedCustomer] = useState("");
  const [selectedProduct, setSelectedProduct] = useState("");
  const [destination, setDestination] = useState("GB");
  const [currency, setCurrency] = useState("GBP");
  const [quantity, setQuantity] = useState(1);
  const [selectedOrderId, setSelectedOrderId] = useState("");
  const [receiveProduct, setReceiveProduct] = useState("");
  const [receiveWarehouse, setReceiveWarehouse] = useState("");
  const [receiveQuantity, setReceiveQuantity] = useState(25);
  const [receiveReference, setReceiveReference] = useState(() => `PO-${Date.now()}`);

  const request = useCallback(async <T,>(path: string, options: RequestInit = {}, authToken = token): Promise<T> => {
    const headers = new Headers(options.headers);
    if (authToken) headers.set("Authorization", `Bearer ${authToken}`);
    if (options.body && !(options.body instanceof URLSearchParams) && !(options.body instanceof FormData)) headers.set("Content-Type", "application/json");
    let response: Response;
    try {
      response = await fetch(`${API}${path}`, { ...options, headers });
    } catch {
      throw new Error("Connection interrupted. Refresh to check whether the action completed. Retrying an order or receipt with the same reference is safe.");
    }
    if (!response.ok) {
      const body = await response.json().catch(() => ({ detail: "Request failed" }));
      if (response.status === 401 && authToken) {
        sessionStorage.removeItem("globalcommerce-token");
        setToken("");
        setProfile(null);
        throw new Error("Your session expired or the account changed. Please sign in again.");
      }
      throw new Error(typeof body.detail === "string" ? body.detail : Array.isArray(body.detail) ? body.detail.map((d: { msg: string }) => d.msg).join("; ") : "Request failed");
    }
    return response.json();
  }, [token]);

  const loadAll = useCallback(async (authToken = token) => {
    if (!authToken) return;
    setLoading(true);
    setError("");
    try {
      const me = await request<Profile>("/auth/me", {}, authToken);
      const staff = !["customer", "merchant"].includes(me.role);
      const [summaryData, monitoringData, merchantData, customerData, productData, warehouseData, inventoryData, movementData, orderData, recommendationData] = await Promise.all([
        staff ? request<Summary>("/dashboard/summary", {}, authToken) : Promise.resolve(null),
        staff ? request<Monitoring>("/monitoring/summary", {}, authToken).catch(() => monitoringFallback) : Promise.resolve(monitoringFallback),
        request<Merchant[]>("/marketplace/merchants", {}, authToken),
        request<Customer[]>("/customers", {}, authToken),
        request<Product[]>("/catalog/products", {}, authToken),
        request<Warehouse[]>("/inventory/warehouses", {}, authToken),
        staff ? request<Inventory[]>("/inventory/balances", {}, authToken) : Promise.resolve([]),
        staff ? request<StockMovement[]>("/inventory/movements?limit=100", {}, authToken) : Promise.resolve([]),
        request<Order[]>("/orders", {}, authToken),
        staff ? request<Recommendation[]>("/forecast/recommendations", {}, authToken) : Promise.resolve([]),
      ]);
      setSummary(summaryData);
      setMonitoring(monitoringData);
      setMerchants(merchantData);
      setCustomers(customerData);
      setProducts(productData);
      setWarehouses(warehouseData);
      setInventory(inventoryData);
      setMovements(movementData);
      setOrders(orderData);
      setRecommendations(recommendationData);
      setProfile(me);
      setRevision(value => value+1);
      if (me.role === "customer") setTab("orders");
      if (me.role === "merchant") setTab("marketplace");
      if (!customerData.some(c => c.id === selectedCustomer && c.is_active)) setSelectedCustomer(customerData.find(c => c.is_active)?.id || "");
      if (!productData.some(p => p.id === selectedProduct && p.active)) setSelectedProduct(productData.find(p => p.active)?.id || "");
      if (!productData.some(p => p.id === receiveProduct)) setReceiveProduct(productData[0]?.id || "");
      if (!warehouseData.some(w => w.id === receiveWarehouse)) setReceiveWarehouse(warehouseData[0]?.id || "");
      if (!orderData.some(o => o.id === selectedOrderId)) setSelectedOrderId(orderData[0]?.id || "");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Unable to load platform data");
    } finally {
      setLoading(false);
    }
  }, [receiveProduct, receiveWarehouse, request, selectedCustomer, selectedOrderId, selectedProduct, token]);

  useEffect(() => {
    const saved = sessionStorage.getItem("globalcommerce-token") || "";
    if (saved) {
      queueMicrotask(() => {
        setToken(saved);
        void loadAll(saved);
      });
    }
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  async function login(event: FormEvent) {
    event.preventDefault();
    setLoading(true);
    setError("");
    try {
      const body = new URLSearchParams({ username: email, password });
      const result = await request<{ access_token: string }>("/auth/token", { method: "POST", body }, "");
      sessionStorage.setItem("globalcommerce-token", result.access_token);
      setToken(result.access_token);
      await loadAll(result.access_token);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Login failed");
    } finally {
      setLoading(false);
    }
  }

  function logout() {
    sessionStorage.removeItem("globalcommerce-token");
    setToken("");
    setProfile(null);
    setTab("overview");
    setSummary(null);
    setNotice("");
  }

  async function placeOrder(event: FormEvent) {
    event.preventDefault();
    if (!selectedCustomer || !selectedProduct) return;
    setLoading(true);
    setError("");
    setNotice("");
    try {
      const orderBody = JSON.stringify({ customer_id: selectedCustomer, destination_country: destination, currency, items: [{ product_id: selectedProduct, quantity }] });
      if (pendingOrder.current?.body !== orderBody) pendingOrder.current = { body: orderBody, key: `web-${crypto.randomUUID()}` };
      const order = await request<Order>("/orders", {
        method: "POST",
        body: JSON.stringify({
          customer_id: selectedCustomer,
          destination_country: destination,
          currency,
          idempotency_key: pendingOrder.current.key,
          items: [{ product_id: selectedProduct, quantity }],
        }),
      });
      pendingOrder.current = null;
      setNotice(`${order.order_number} confirmed; inventory reserved and shipment ${order.shipment?.tracking_number} created.`);
      await loadAll();
      setSelectedOrderId(order.id);
      setTab("orders");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Order failed");
    } finally {
      setLoading(false);
    }
  }

  async function receiveInventory(event: FormEvent) {
    event.preventDefault();
    if (!receiveProduct || !receiveWarehouse) return;
    setLoading(true);
    setError("");
    setNotice("");
    try {
      const balance = await request<Inventory>("/inventory/receive", {
        method: "POST",
        body: JSON.stringify({ product_id: receiveProduct, warehouse_id: receiveWarehouse, quantity: receiveQuantity, reference: receiveReference }),
      });
      setNotice(`Receipt ${receiveReference} recorded once. Available stock is now ${balance.available}.`);
      setReceiveReference(`PO-${Date.now()}`);
      await loadAll();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Inventory receipt failed");
    } finally {
      setLoading(false);
    }
  }

  async function cancelOrder(order: Order) {
    setLoading(true);
    setError("");
    setNotice("");
    try {
      await request<Order>(`/orders/${order.id}/cancel`, { method: "POST" });
      setNotice(`${order.order_number} cancelled; its reserved inventory was released.`);
      await loadAll();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Order cancellation failed");
    } finally {
      setLoading(false);
    }
  }

  async function runForecast() {
    setLoading(true);
    setError("");
    setNotice("");
    try {
      const result = await request<Recommendation[]>("/forecast/run", {
        method: "POST",
        body: JSON.stringify({ horizon_days: 7 }),
      });
      setRecommendations(result);
      setNotice(`Forecast complete: ${result.length} inventory positions evaluated.`);
      await loadAll();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Forecast failed");
    } finally {
      setLoading(false);
    }
  }

  async function advanceShipment(order: Order, overrideStatus?: string) {
    if (!order.shipment) return;
    const nextByStatus: Record<string, string> = { created: "picked", picked: "in_transit", in_transit: "customs_clearance", customs_clearance: "out_for_delivery", out_for_delivery: "delivered", delayed: "in_transit" };
    const next = overrideStatus || nextByStatus[order.shipment.status];
    if (!next) return;
    setLoading(true);
    setError("");
    try {
      await request(`/shipments/${order.shipment.id}/advance`, {
        method: "POST",
        body: JSON.stringify({
          status: next,
          location: next === "delivered" ? order.destination_country : "Regional logistics checkpoint",
          note: `Demo workflow advanced to ${next.replaceAll("_", " ")}.`,
        }),
      });
      setNotice(`${order.order_number} advanced to ${next.replaceAll("_", " ")}.`);
      await loadAll();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Shipment update failed");
    } finally {
      setLoading(false);
    }
  }

  const inventoryRows = useMemo(() => inventory.map((balance) => ({
    ...balance,
    product: products.find((item) => item.id === balance.product_id),
    warehouse: warehouses.find((item) => item.id === balance.warehouse_id),
  })), [inventory, products, warehouses]);
  const reservedUnits = inventory.reduce((total, item) => total + item.reserved, 0);
  const onHandUnits = inventory.reduce((total, item) => total + item.on_hand, 0);
  const availableUnits = inventory.reduce((total, item) => total + item.available, 0);
  const lowStockUnits = inventory.filter((item) => item.available <= item.reorder_point).length;
  const selectedOrder = orders.find((order) => order.id === selectedOrderId) || orders[0];
  const productInventoryRows = products.map((product) => {
    const balances = inventoryRows.filter((row) => row.product_id === product.id);
    return {
      product,
      warehouses: balances.length,
      on_hand: balances.reduce((total, row) => total + row.on_hand, 0),
      reserved: balances.reduce((total, row) => total + row.reserved, 0),
      available: balances.reduce((total, row) => total + row.available, 0),
      alerts: balances.filter((row) => row.available <= row.reorder_point).length,
    };
  });
  const orderUnits = orders.filter((order) => order.status !== "cancelled").reduce((total, order) => total + order.items.reduce((sum, item) => sum + item.quantity, 0), 0);
  const activeOrders = orders.filter((order) => ["confirmed", "fulfilling", "shipped"].includes(order.status)).length;
  const deliveredOrders = orders.filter((order) => order.status === "delivered").length;
  const cancelledOrders = orders.filter((order) => order.status === "cancelled").length;
  const riskCount = recommendations.filter((item) => item.risk_level !== "low").length;
  const canCreateOrder = ["admin", "customer"].includes(profile?.role || "");
  const canTrain = ["admin", "analyst"].includes(profile?.role || "");
  const canMoveStock = ["admin", "warehouse"].includes(profile?.role || "");
  const canShip = ["admin", "warehouse", "logistics"].includes(profile?.role || "");
  const allowedTabs = (Object.keys(labels) as Tab[]).filter(t => profile?.role === "customer" ? t === "orders" : profile?.role === "merchant" ? t === "marketplace" : t !== "administration" || profile?.role === "admin");

  if (!token) {
    return (
      <main className="login-shell">
        <section className="login-story">
          <div className="brand-lockup"><span className="brand-mark">GC</span><span>GlobalCommerce</span></div>
          <div className="login-copy">
            <p className="eyebrow light">Enterprise cross-border operations</p>
            <h1>Every market.<br />One command center.</h1>
            <p>Run marketplace, inventory, fulfilment, forecasting, analytics, and service health from a unified operating workspace.</p>
          </div>
          <div className="login-proof"><span>5 commerce modules</span><span>3 regional hubs</span><span>Live service health</span></div>
        </section>
        <section className="login-panel">
          <form onSubmit={login}>
            <p className="eyebrow">Operations access</p>
            <h2>Welcome back.</h2>
            <p className="form-intro">Sign in to continue to the GlobalCommerce command center.</p>
            <label>Email<input value={email} onChange={(event) => setEmail(event.target.value)} type="email" required /></label>
            <label>Password<input value={password} onChange={(event) => setPassword(event.target.value)} type="password" required /></label>
            {error && <p className="alert error">{error}</p>}
            <button className="primary-button dark wide" disabled={loading} type="submit">{loading ? "Connecting…" : "Enter command center"}</button>
            <p className="demo-note">Local assessment environment</p>
          </form>
        </section>
      </main>
    );
  }

  if (!profile) return <main className="workspace"><p role="status">{error || "Loading your workspace…"}</p><button className="ghost-button" onClick={() => void loadAll()}>Retry</button><button className="ghost-button" onClick={logout}>Sign out</button></main>;

  return (
    <main className="app-shell">
      <aside className="side-rail">
        <div className="brand-lockup"><span className="brand-mark">GC</span><span>GlobalCommerce</span></div>
        <nav className="primary-nav" aria-label="Primary navigation">
          {allowedTabs.map((item, index) => (
            <button className={`nav-item ${tab === item ? "active" : ""}`} key={item} onClick={() => setTab(item)}>
              <span>{String(index + 1).padStart(2, "0")}</span>{labels[item]}
            </button>
          ))}
        </nav>
        <div className="rail-foot">
          <div className="rail-health"><i className={monitoring.api_status === "healthy" ? "online" : ""} /><div><span>Platform status</span><strong>{monitoring.api_status === "healthy" ? "Operational" : "Attention required"}</strong></div></div>
          <button className="signout" onClick={logout}>Sign out</button>
        </div>
      </aside>

      <section className="workspace">
        <header className="topbar">
          <div><p className="eyebrow">{profile.full_name} · {profile.role}</p><h1>{tab === "overview" ? "Your commerce workspace." : labels[tab]}</h1></div>
          <div className="topbar-actions">
            <button className="ghost-button" disabled={loading} onClick={() => void loadAll()}>{loading ? "Refreshing…" : "Refresh"}</button>
            {canCreateOrder && <button className="primary-button" onClick={() => setTab("orders")}>New order</button>}
          </div>
        </header>
        {error && <p className="alert error" role="alert">{error}</p>}
        {notice && <p className="alert success" role="status">{notice}</p>}
        {tab === "administration" && profile.role === "admin" && <Administration token={token} onChanged={() => loadAll()} />}

        {tab === "overview" && (
          <section className="bento-grid" aria-label="Unified command center">
            <article className="bento bento-hero span-7">
              <div><p className="eyebrow light">Today’s operating brief</p><h2>Global trade,<br />under control.</h2></div>
              <div className="hero-foot">
                <p>{summary?.low_stock_skus ? `${summary.low_stock_skus} stock positions require attention while ${summary.orders_in_motion} orders continue through the network.` : "Inventory, fulfilment, and service health are ready for the next order."}</p>
                <button onClick={() => setTab("orders")}>Review orders <span>→</span></button>
              </div>
            </article>

            <article className="bento system-card span-5">
              <div className="card-head"><div><p className="eyebrow">System health</p><h3>Operations pulse</h3></div><Status value={monitoring.metrics_status === "live" ? "live" : monitoring.metrics_status} /></div>
              <div className="health-grid">
                <HealthMetric label="API" value={monitoring.api_status === "healthy" ? "Online" : "Offline"} detail="FastAPI service" good={monitoring.api_status === "healthy"} />
                <HealthMetric label="Traffic" value={monitoring.request_rate_per_second} suffix="/s" precision={2} detail="Requests · 5 min" />
                <HealthMetric label="Latency" value={monitoring.p95_latency_ms} suffix=" ms" detail="95th percentile" good={monitoring.p95_latency_ms < 500} />
                <HealthMetric label="Errors" value={monitoring.error_rate_percent} suffix="%" precision={2} detail="Server responses" good={monitoring.error_rate_percent < 1} />
              </div>
              <div className="monitor-links"><button onClick={() => setTab("monitoring")}>Monitoring workspace</button><a href="http://localhost:3001/d/globalcommerce-api/globalcommerce-api-operations" target="_blank" rel="noreferrer">Open Grafana</a></div>
            </article>

            <MetricCard className="span-3" label="Checkout value in USD" value={summary?.gross_merchandise_value || 0} formatter={(value) => money(value)} detail={`${summary?.total_orders || 0} orders · includes shipping, duty & tax`} accent="mint" />
            <MetricCard className="span-3" label="Available inventory" value={summary?.inventory_available || 0} formatter={(value) => Math.round(value).toLocaleString()} detail={`${summary?.inventory_on_hand || 0} on hand − ${summary?.inventory_reserved || 0} reserved`} accent="violet" />

            <article className="bento corridor-card span-6">
              <div className="card-head"><div><p className="eyebrow">Example trade corridor</p><h3>Dubai → London</h3></div><span>All-network totals below</span></div>
              <div className="route-visual"><span className="route-city"><i />Dubai<small>Origin hub</small></span><div className="route-track"><b /><b /><b /></div><span className="route-city end"><i />London<small>Destination</small></span></div>
              <div className="route-stats"><div><strong><CountUp value={summary?.orders_in_motion || 0} formatter={(value) => Math.round(value).toString()} /></strong><span>Active orders</span></div><div><strong><CountUp value={summary?.total_order_units || 0} formatter={(value) => Math.round(value).toString()} /></strong><span>Units ordered</span></div><div><strong><CountUp value={summary?.warehouses || 0} formatter={(value) => Math.round(value).toString()} /></strong><span>Regional hubs</span></div></div>
            </article>

            <article className="bento orders-card span-8">
              <PanelTitle eyebrow="Latest transactions" title="Cross-border order flow" action="View all" onAction={() => setTab("orders")} />
              <OrderTable orders={summary?.recent_orders || []} products={products} compact />
            </article>

            <article className="bento signal-card span-4">
              <p className="eyebrow">Demand signal</p>
              <div className="signal-orbit"><strong>{recommendations.length ? riskCount : "—"}</strong><span>positions<br />to review</span></div>
              <h3>{recommendations.length ? "Replenishment priorities are ready." : "Generate the next seven-day outlook."}</h3>
              <p>{recommendations.length ? "Forecast demand and safety stock are compared with available units." : "Evaluate 120 days of sales history across every product and warehouse."}</p>
              <button className="primary-button dark wide" onClick={() => setTab("forecast")}>{recommendations.length ? "Review recommendations" : "Open forecasting"}</button>
            </article>
          </section>
        )}

        {tab === "marketplace" && (
          <section className="split-view">
            <article className="panel"><PanelTitle eyebrow="Seller network" title="Merchant governance" />{profile.role === "merchant" && <MerchantReport token={token} />}<div className="table-wrap"><table><thead><tr><th>Merchant</th><th>Country</th><th>Status</th><th>Joined</th></tr></thead><tbody>{merchants.map((merchant) => <tr key={merchant.id}><td><strong>{merchant.company_name}</strong></td><td>{merchant.country_code}</td><td><Status value={merchant.status} /></td><td>{new Date(merchant.created_at).toLocaleDateString()}</td></tr>)}</tbody></table></div></article>
            <article className="panel"><PanelTitle eyebrow="Buyer accounts" title="International customers" /><div className="record-list">{customers.map((customer) => <div className="record" key={customer.id}><span className="country-code">{customer.country_code}</span><div><strong>{customer.display_name}</strong><small>Preferred currency · {customer.preferred_currency}</small></div></div>)}</div></article>
          </section>
        )}

        {tab === "inventory" && (
          <section className="management-page">
            <div className="inventory-kpis">
              <MiniMetric label="On hand" value={onHandUnits} detail="Physical units in all warehouses" />
              <MiniMetric label="Reserved" value={reservedUnits} detail="Committed to confirmed orders" tone="violet" />
              <MiniMetric label="Available" value={availableUnits} detail="Ready for new orders" tone="mint" />
              <MiniMetric label="Reorder alerts" value={lowStockUnits} detail="At or below reorder point" tone="coral" />
            </div>
            <article className="panel">
              <PanelTitle eyebrow="One total per product" title="Product stock summary" />
              <p className="section-help">These totals combine every warehouse. Use the warehouse table below to see each recorded balance. In this prototype, dispatched units remain reserved until delivery.</p>
              <div className="table-wrap"><table><thead><tr><th>Product</th><th>Warehouses</th><th>On hand</th><th>Reserved</th><th>Available</th><th>Alerts</th></tr></thead><tbody>{productInventoryRows.map((row) => <tr key={row.product.id}><td><strong>{row.product.name}</strong><small>{row.product.sku}</small></td><td>{row.warehouses}</td><td><strong>{row.on_hand}</strong></td><td>{row.reserved}</td><td><strong>{row.available}</strong></td><td><Status value={row.alerts ? "reorder" : "healthy"} /></td></tr>)}</tbody></table></div>
            </article>
            <div className="inventory-layout">
              <article className="panel">
                <PanelTitle eyebrow="Fulfilment network" title="Warehouse-level balances" />
                <p className="section-help">Available = on hand − reserved. Creating an order increases reserved stock; delivery reduces both on hand and reserved.</p>
                <div className="table-wrap"><table><thead><tr><th>Product</th><th>Warehouse</th><th>On hand</th><th>Reserved</th><th>Available</th><th>Reorder at</th><th>Health</th></tr></thead><tbody>{inventoryRows.map((row) => <tr key={row.id}><td><strong>{row.product?.name}</strong><small>{row.product?.sku} · HS {row.product?.hs_code}</small></td><td><strong>{row.warehouse?.code}</strong><small>{row.warehouse?.city}, {row.warehouse?.country_code}</small></td><td>{row.on_hand}</td><td><strong>{row.reserved}</strong></td><td><strong>{row.available}</strong></td><td>{row.reorder_point}</td><td><Status value={row.available <= row.reorder_point ? "reorder" : "healthy"} /></td></tr>)}</tbody></table></div>
              </article>
              <article className="panel receive-panel">
                <PanelTitle eyebrow="Warehouse action" title="Receive stock" />
                <form className="order-form" onSubmit={receiveInventory}>
                  <label>Product<select value={receiveProduct} onChange={(event) => setReceiveProduct(event.target.value)}>{products.map((product) => <option value={product.id} key={product.id}>{product.name} · {product.sku}</option>)}</select></label>
                  <label>Warehouse<select value={receiveWarehouse} onChange={(event) => setReceiveWarehouse(event.target.value)}>{warehouses.map((warehouse) => <option value={warehouse.id} key={warehouse.id}>{warehouse.code} · {warehouse.city}</option>)}</select></label>
                  <label>Quantity<input min="1" max="100000" type="number" value={receiveQuantity} onChange={(event) => setReceiveQuantity(Number(event.target.value))} /></label>
                  <label>Reference<input minLength={2} maxLength={100} value={receiveReference} onChange={(event) => setReceiveReference(event.target.value)} placeholder="Purchase order reference" /></label>
                  <button className="primary-button dark wide" disabled={loading || !canMoveStock}>Receive into inventory</button>
                </form>
              </article>
            </div>
            <article className="panel">
              <PanelTitle eyebrow="Complete audit trail" title="Stock movement history" />
              <p className="section-help">Latest 100 movements. Receipt increases on hand. Reservation reduces available only. Release restores available. Delivery reduces on hand and reserved together. Opening seeded balances predate this ledger.</p>
              <div className="table-wrap"><table><thead><tr><th>Time</th><th>Type</th><th>Product</th><th>Warehouse</th><th>Quantity</th><th>Reference</th></tr></thead><tbody>{movements.map((movement) => { const balance = inventoryRows.find((row) => row.id === movement.inventory_id); const effect = movement.movement_type === "reservation" ? "Reserved +" : movement.movement_type === "release" ? "Reserved −" : movement.movement_type === "shipment" ? "On hand & reserved −" : "On hand "; return <tr key={movement.id}><td>{new Date(movement.created_at).toLocaleString()}</td><td><Status value={movement.movement_type} /></td><td><strong>{balance?.product?.name || "Inventory item"}</strong><small>{balance?.product?.sku}</small></td><td>{balance?.warehouse?.code || "—"}</td><td><strong>{effect}{movement.quantity}</strong></td><td>{movement.reference}</td></tr>; })}</tbody></table>{!movements.length && <Empty text="No movements yet. Receive stock or create an order to create an auditable entry." />}</div>
            </article>
          </section>
        )}

        {tab === "orders" && (
          <section className="management-page">
            <div className="order-kpis">
              <MiniMetric label="Orders created" value={orders.length} detail="Every submitted order" />
              <MiniMetric label="Active orders" value={activeOrders} detail="Confirmed, fulfilling or shipped" tone="violet" />
              <MiniMetric label="Units ordered" value={orderUnits} detail="Cancelled orders excluded" tone="mint" />
              <MiniMetric label="Delivered" value={deliveredOrders} detail="Completed successfully" tone="mint" />
              <MiniMetric label="Cancelled" value={cancelledOrders} detail="Inventory released" tone="coral" />
            </div>
            <div className="split-view orders-layout">
              <article className="panel order-form-panel"><PanelTitle eyebrow="International checkout" title="Create an order" /><form className="order-form" onSubmit={placeOrder}><label>Customer<select value={selectedCustomer} onChange={(event) => setSelectedCustomer(event.target.value)}>{customers.filter(c => c.is_active).map((customer) => <option value={customer.id} key={customer.id}>{customer.display_name} · {customer.country_code}</option>)}</select></label><label>Product<select value={selectedProduct} onChange={(event) => setSelectedProduct(event.target.value)}>{products.filter(p => p.active).map((product) => { const available = inventory.filter((row) => row.product_id === product.id).reduce((total, row) => total + row.available, 0); return <option value={product.id} key={product.id}>{product.name} · {profile.role === "customer" ? "stock checked at checkout" : `${available} available`} · {money(product.unit_price_usd)}</option>; })}</select></label><div className="form-grid"><label>Quantity<input min="1" max="100" type="number" value={quantity} onChange={(event) => setQuantity(Number(event.target.value))} /></label><label>Destination<select value={destination} onChange={(event) => setDestination(event.target.value)}><option value="GB">United Kingdom</option><option value="AE">United Arab Emirates</option><option value="PK">Pakistan</option><option value="DE">Germany</option></select></label><label>Currency<select value={currency} onChange={(event) => setCurrency(event.target.value)}><option>USD</option><option>GBP</option><option>AED</option><option>PKR</option><option>EUR</option></select></label></div><p className="form-note">One transaction selects the warehouse with the most available stock, reserves the quantity, calculates landed cost, authorizes payment, and creates a tracking number.</p><button className="primary-button dark wide" disabled={loading || !canCreateOrder || !selectedProduct || !selectedCustomer}>Confirm cross-border order</button></form></article>
              <article className="panel"><PanelTitle eyebrow="Order management" title="Lifecycle control" /><p className="section-help">Select an order to inspect every item, charge, payment, and logistics event.</p><OrderTable orders={orders} products={products} onSelect={setSelectedOrderId} selectedOrderId={selectedOrder?.id} /></article>
            </div>
            {selectedOrder && <OrderDetail order={selectedOrder} products={products} warehouses={warehouses} customers={customers} loading={loading} canShip={canShip} canCancelRole={canMoveStock} onAdvance={advanceShipment} onCancel={cancelOrder} />}
          </section>
        )}

        {tab === "forecast" && <ForecastWorkbench token={token} products={products} warehouses={warehouses} inventory={inventory} canTrain={canTrain} onChanged={() => loadAll()} />}
        {tab === "analytics" && <AnalyticsReports token={token} key={revision} />}

        {tab === "monitoring" && (
          <section className="monitoring-page">
            <article className="monitoring-hero">
              <div><p className="eyebrow light">Prometheus observability</p><h2>System health,<br />made readable.</h2><p>Live measurements from the commerce API are translated into clear operational signals. The charts show the most recent 30 minutes.</p></div>
              <div className="monitoring-actions"><button className="ghost-button light" onClick={() => void loadAll()}>Refresh measurements</button><a className="primary-button" href="http://localhost:3001/d/globalcommerce-api/globalcommerce-api-operations" target="_blank" rel="noreferrer">Open Grafana</a></div>
            </article>

            {monitoring.metrics_status !== "live" && <p className="alert" role="status">Metrics are {monitoring.metrics_status}. Zero values below are placeholders until Prometheus has measurements.</p>}
            <div className="monitoring-kpis">
              <article className="bento metric-card mint"><p>API response check</p><strong>{monitoring.api_status === "healthy" ? "Online" : "Unknown"}</strong><span>Point-in-time check, not uptime percentage</span></article>
              <MetricCard label="Request rate" value={monitoring.request_rate_per_second} formatter={(value) => `${value.toFixed(2)}/s`} detail="Average over five minutes" accent="blue" />
              <MetricCard label="P95 latency" value={monitoring.p95_latency_ms} formatter={(value) => `${Math.round(value)} ms`} detail={monitoring.p95_latency_ms < 500 ? "Within the local target" : "Review slow requests"} accent="violet" />
              <MetricCard label="Server errors" value={monitoring.error_rate_percent} formatter={(value) => `${value.toFixed(2)}%`} detail={monitoring.error_rate_percent < 1 ? "Healthy response quality" : "Investigation recommended"} accent="coral" />
            </div>

            <div className="trend-grid">
              <TrendChart title="Request traffic" subtitle="Requests per second" series={monitoring.request_rate_history} color="mint" formatter={(value) => `${value.toFixed(2)}/s`} />
              <TrendChart title="Response latency" subtitle="95th percentile in milliseconds" series={monitoring.latency_history} color="violet" formatter={(value) => `${Math.round(value)} ms`} />
              <TrendChart title="Error rate" subtitle="HTTP 5xx responses" series={monitoring.error_rate_history} color="coral" formatter={(value) => `${value.toFixed(2)}%`} />
            </div>

            <article className="monitoring-guide">
              <div><p className="eyebrow">How to read this page</p><h3>Four signals explain platform health.</h3></div>
              <div className="guide-grid">
                <div><span>01</span><strong>Availability</strong><p>Confirms that the FastAPI service can answer requests.</p></div>
                <div><span>02</span><strong>Traffic</strong><p>Shows how much activity the platform is processing.</p></div>
                <div><span>03</span><strong>Latency</strong><p>Measures how quickly 95% of requests complete.</p></div>
                <div><span>04</span><strong>Errors</strong><p>Highlights server failures that need investigation.</p></div>
              </div>
              <div className="monitoring-foot"><span>Last observed · {new Date(monitoring.observed_at).toLocaleTimeString()}</span><a href="http://localhost:9090" target="_blank" rel="noreferrer">Open raw Prometheus →</a></div>
            </article>
          </section>
        )}
      </section>
    </main>
  );
}

function CountUp({ value, formatter, duration = 950 }: { value: number; formatter: (value: number) => string; duration?: number }) {
  const [displayValue, setDisplayValue] = useState(0);

  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) { setDisplayValue(value); return; }
    const started = performance.now();
    let frame = 0;
    const tick = (now: number) => {
      const progress = Math.min((now - started) / duration, 1);
      const eased = 1 - Math.pow(1 - progress, 3);
      setDisplayValue(value * eased);
      if (progress < 1) frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [duration, value]);

  return <>{formatter(displayValue)}</>;
}

function MetricCard({ label, value, formatter, detail, accent, className = "" }: { label: string; value: number; formatter: (value: number) => string; detail: string; accent: string; className?: string }) {
  return <article className={`bento metric-card ${accent} ${className}`}><p>{label}</p><strong><CountUp value={value} formatter={formatter} /></strong><span>{detail}</span></article>;
}

function HealthMetric({ label, value, detail, good = true, suffix = "", precision = 0 }: { label: string; value: string | number; detail: string; good?: boolean; suffix?: string; precision?: number }) {
  return <div className="health-metric"><div><i className={good ? "good" : "warn"} /><span>{label}</span></div><strong>{typeof value === "number" ? <CountUp value={value} formatter={(number) => `${number.toFixed(precision)}${suffix}`} /> : value}</strong><small>{detail}</small></div>;
}

function TrendChart({ title, subtitle, series, color, formatter }: { title: string; subtitle: string; series: MetricPoint[]; color: string; formatter: (value: number) => string }) {
  const points = series;
  const maximum = Math.max(1, ...points.map((point) => point.value));
  const latest = points.at(-1)?.value || 0;
  return <article className="trend-card"><div className="trend-head"><div><p className="eyebrow">30-minute trend</p><h3>{title}</h3><span>{subtitle}</span></div><strong>{formatter(latest)}</strong></div><div className={`bar-chart ${color}`} aria-label={`${title} trend`}>{points.length ? points.map((point) => <i key={point.timestamp} style={{ height: `${Math.max(4, point.value / maximum * 100)}%` }} title={`${new Date(point.timestamp).toLocaleTimeString()} · ${formatter(point.value)}`} />) : <p className="empty-state">No measurements available yet</p>}</div><div className="chart-axis"><span>{points[0] ? new Date(points[0].timestamp).toLocaleTimeString() : "No data"}</span><span>{points.at(-1) ? new Date(points.at(-1)!.timestamp).toLocaleTimeString() : ""}</span></div></article>;
}

function PanelTitle({ eyebrow, title, action, onAction }: { eyebrow: string; title: string; action?: string; onAction?: () => void }) {
  return <div className="panel-heading"><div><p className="eyebrow">{eyebrow}</p><h3>{title}</h3></div>{action && <button className="text-button" onClick={onAction}>{action} →</button>}</div>;
}

function Status({ value }: { value: string }) {
  return <span className={`status-chip status-${value}`}>{value.replaceAll("_", " ")}</span>;
}

function Empty({ text }: { text: string }) {
  return <div className="empty-state">{text}</div>;
}

function MiniMetric({ label, value, detail, tone = "blue" }: { label: string; value: number; detail: string; tone?: string }) {
  return <article className={`mini-metric ${tone}`}><span>{label}</span><strong>{value.toLocaleString()}</strong><small>{detail}</small></article>;
}

function OrderTable({ orders, products, onAdvance, onSelect, selectedOrderId, compact = false }: { orders: Order[]; products: Product[]; onAdvance?: (order: Order) => void; onSelect?: (id: string) => void; selectedOrderId?: string; compact?: boolean }) {
  return <div className="table-wrap"><table className={compact ? "compact-table" : ""}><thead><tr><th>Order</th><th>Product / quantity</th><th>Destination</th><th>Total</th><th>Status</th><th>Shipment</th></tr></thead><tbody>{orders.map((order) => { const itemNames = order.items.map((item) => products.find((product) => product.id === item.product_id)?.name ? `${products.find((product) => product.id === item.product_id)?.name} × ${item.quantity}` : `Product × ${item.quantity}`); const totalQuantity = order.items.reduce((total, item) => total + item.quantity, 0); return <tr className={selectedOrderId === order.id ? "selected-row" : ""} key={order.id} onClick={() => onSelect?.(order.id)}><td>{onSelect ? <button className="text-button" onClick={() => onSelect(order.id)}>{order.order_number}</button> : <strong>{order.order_number}</strong>}<small>{new Date(order.created_at).toLocaleString()}</small></td><td><strong>{itemNames.join(", ")}</strong><small>{totalQuantity} {totalQuantity === 1 ? "unit" : "units"}</small></td><td>{order.destination_country}</td><td>{money(order.total_amount, order.currency)}<small>{order.payment_status.replaceAll("_", " ")}</small></td><td><Status value={order.status} /></td><td>{order.shipment ? compact && onAdvance ? <button className="table-action" disabled={order.shipment.status === "delivered" || order.status === "cancelled"} onClick={(event) => { event.stopPropagation(); onAdvance(order); }}>{order.shipment.status.replaceAll("_", " ")} →</button> : <span className="tracking-cell">{(order.status === "cancelled" ? "cancelled" : order.shipment.status).replaceAll("_", " ")}<small>{order.shipment.tracking_number}</small></span> : "—"}</td></tr>; })}</tbody></table>{!orders.length && <Empty text="No orders yet. Create one to demonstrate the international fulfilment workflow." />}</div>;
}

function OrderDetail({ order, products, warehouses, customers, loading, canShip, canCancelRole, onAdvance, onCancel }: { order: Order; products: Product[]; warehouses: Warehouse[]; customers: Customer[]; loading: boolean; canShip: boolean; canCancelRole: boolean; onAdvance: (order: Order, overrideStatus?: string) => void; onCancel: (order: Order) => void }) {
  const canAdvance = Boolean(canShip && order.shipment && order.shipment.status !== "delivered" && order.status !== "cancelled");
  const canCancel = Boolean(canCancelRole && order.status !== "cancelled" && order.status !== "delivered" && !["in_transit", "customs_clearance", "out_for_delivery", "delivered", "delayed"].includes(order.shipment?.status || ""));
  const customer = customers.find((item) => item.id === order.customer_id);
  const nextStatus = ({ created: "picked", picked: "in transit", in_transit: "customs clearance", customs_clearance: "out for delivery", out_for_delivery: "delivered", delayed: "in transit" } as Record<string, string>)[order.shipment?.status || ""];
  return <article className="panel order-detail">
    <div className="detail-heading"><div><p className="eyebrow">Selected order</p><h2>{order.order_number}</h2><p>Created {new Date(order.created_at).toLocaleString()} · {customer?.display_name || "Customer"} · Destination {order.destination_country}</p></div><div className="detail-actions">{canShip && ["in_transit", "customs_clearance", "out_for_delivery"].includes(order.shipment?.status || "") && order.status !== "cancelled" && <button className="ghost-button" disabled={loading} onClick={() => onAdvance(order, "delayed")}>Mark delayed</button>}<button className="ghost-button danger-button" disabled={!canCancel || loading} onClick={() => onCancel(order)}>Cancel & release stock</button><button className="primary-button dark" disabled={!canAdvance || loading} onClick={() => onAdvance(order)}>{nextStatus ? `Advance to ${nextStatus}` : "Shipment complete"}</button></div></div>
    <div className="detail-grid">
      <section className="detail-block detail-items"><div className="block-title"><span>01</span><div><strong>Items and allocation</strong><small>Product, warehouse, unit price, and reserved quantity</small></div></div><div className="table-wrap"><table><thead><tr><th>Product</th><th>Warehouse</th><th>Qty</th><th>Unit price</th><th>Line total</th></tr></thead><tbody>{order.items.map((item) => { const product = products.find((entry) => entry.id === item.product_id); const warehouse = warehouses.find((entry) => entry.id === item.warehouse_id); return <tr key={`${item.product_id}-${item.warehouse_id}`}><td><strong>{product?.name || "Product"}</strong><small>{product?.sku} · HS {product?.hs_code}</small></td><td><strong>{warehouse?.code || "—"}</strong><small>{warehouse?.city}, {warehouse?.country_code}</small></td><td>{item.quantity}</td><td>{money(item.unit_price, order.currency)}</td><td><strong>{money(item.unit_price * item.quantity, order.currency)}</strong></td></tr>; })}</tbody></table></div></section>
      <section className="detail-block"><div className="block-title"><span>02</span><div><strong>Landed cost</strong><small>Transparent cross-border pricing</small></div></div><dl className="cost-list"><div><dt>Merchandise subtotal</dt><dd>{money(order.subtotal, order.currency)}</dd></div><div><dt>International shipping</dt><dd>{money(order.shipping_amount, order.currency)}</dd></div><div><dt>Estimated duty</dt><dd>{money(order.duty_amount, order.currency)}</dd></div><div><dt>Tax</dt><dd>{money(order.tax_amount, order.currency)}</dd></div><div className="cost-total"><dt>Total</dt><dd>{money(order.total_amount, order.currency)}</dd></div></dl><p className="exchange-note">Simulated exchange rate: 1 USD = {order.exchange_rate} {order.currency}</p></section>
      <section className="detail-block"><div className="block-title"><span>03</span><div><strong>Payment</strong><small>Authorization and transaction evidence</small></div></div><div className="fact-list"><div><span>Status</span><Status value={order.payment?.status || order.payment_status} /></div><div><span>Provider</span><strong>{order.payment?.provider || "Simulated gateway"}</strong></div><div><span>Reference</span><strong>{order.payment?.transaction_reference || "—"}</strong></div><div><span>Amount</span><strong>{money(order.payment?.amount || order.total_amount, order.payment?.currency || order.currency)}</strong></div></div></section>
      <section className="detail-block detail-tracking"><div className="block-title"><span>04</span><div><strong>Logistics visibility</strong><small>{order.shipment?.carrier || "Carrier"} · {order.shipment?.tracking_number || "No shipment"}</small></div></div>{order.shipment && <><div className="shipment-route"><span>{order.shipment.origin_country}<small>Origin</small></span><i /><span>{order.shipment.destination_country}<small>Destination</small></span><Status value={order.status === "cancelled" ? "cancelled" : order.shipment.status} /></div><div className="event-timeline">{[...(order.shipment.events || [])].sort((a, b) => new Date(b.occurred_at).getTime() - new Date(a.occurred_at).getTime()).map((event, index) => <div className="timeline-event" key={`${event.occurred_at}-${index}`}><i /><div><strong>{event.status.replaceAll("_", " ")} · {event.location}</strong><p>{event.note}</p><small>{new Date(event.occurred_at).toLocaleString()}</small></div></div>)}</div></>}</section>
    </div>
  </article>;
}
