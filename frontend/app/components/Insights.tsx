"use client";
import { FormEvent, useCallback, useEffect, useState } from "react";
import { apiCall, downloadReport, Row } from "./Administration";

type Series = { product_id: string; warehouse_id: string; series: string; observations: number; training_days: number; test_days: number; train_end: string; test_start: string; test_end: string; stale_days: number; mae: number; rmse: number; baseline_mae: number; selected_model: string; holdout: { date: string; actual: number; model: number; baseline: number }[] };
type Evaluation = { created_at?: string; method?: string; limitations?: string; series: Series[]; skipped?: { series: string; reason: string }[] };
type Forecast = { product_id: string; warehouse_id: string; forecast_date: string; predicted_demand: number; lower_bound: number; upper_bound: number; model_name: string };
type Recommendation = { id: string; product_id: string; warehouse_id: string; predicted_demand: number; available_stock: number; recommended_quantity: number; risk_level: string; rationale: string; created_at: string };
type Named = { id: string; name: string; code?: string };
type Balance = { product_id: string; warehouse_id: string; available: number };

export function ForecastWorkbench({ token, products, warehouses, inventory, onChanged, canTrain }: { token: string; products: Named[]; warehouses: Named[]; inventory: Balance[]; onChanged: () => Promise<void>; canTrain: boolean }) {
  const [evaluation, setEvaluation] = useState<Evaluation>({ series: [] });
  const [forecasts, setForecasts] = useState<Forecast[]>([]);
  const [recommendations, setRecommendations] = useState<Recommendation[]>([]);
  const [seriesId, setSeriesId] = useState("");
  const [horizon, setHorizon] = useState(7);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const load = useCallback(async () => {
    try {
      const [e, f, r] = await Promise.all([apiCall<Evaluation>(token, "/forecast/evaluation"), apiCall<Forecast[]>(token, "/forecast/results"), apiCall<Recommendation[]>(token, "/forecast/recommendations")]);
      setEvaluation(e); setForecasts(f); setRecommendations(r);
    } catch (caught) { setError(caught instanceof Error ? caught.message : "Unable to load forecasts"); }
  }, [token]);
  useEffect(() => { void load(); }, [load]);
  async function run() {
    setBusy(true); setError(""); setMessage("");
    try {
      await apiCall(token, "/forecast/run", { method: "POST", body: JSON.stringify({ horizon_days: horizon }) });
      await load(); await onChanged(); setMessage("Forecast and evaluation saved. Review the evidence before receiving stock.");
    } catch (caught) { setError(caught instanceof Error ? caught.message : "Forecast failed"); }
    finally { setBusy(false); }
  }
  async function importHistory(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setError(""); setMessage("");
    try {
      const result = await apiCall<{ message: string }>(token, "/forecast/import", { method: "POST", body: new FormData(event.currentTarget) });
      await load(); await onChanged(); setMessage(result.message);
    } catch (caught) { setError(caught instanceof Error ? caught.message : "Import failed"); }
    finally { setBusy(false); }
  }
  async function download(path: string, name: string) {
    try { await downloadReport(token, path, name); } catch (caught) { setError(String(caught)); }
  }
  const selected = evaluation.series.find(s => s.product_id+":"+s.warehouse_id === seriesId) || evaluation.series[0];
  const future = forecasts.filter(f => f.product_id === selected?.product_id && f.warehouse_id === selected?.warehouse_id);
  return <section className="management-page">
    <article className="panel forecast-workbench-head"><div><p className="eyebrow">Demand planning</p><h2>Forecasts you can explain</h2><p className="section-help">The model compares its predictions with a weekly baseline. The better holdout performer supplies the forecast. A person decides whether to replenish.</p></div>
      {canTrain && <div className="forecast-controls"><label>Forecast days<input type="number" min={1} max={30} value={horizon} onChange={e => setHorizon(Number(e.target.value))} /></label><button className="primary-button dark" disabled={busy || horizon < 1 || horizon > 30} onClick={() => void run()}>{busy ? "Working…" : "Run forecast"}</button></div>}
    </article>
    {error && <p role="alert" className="alert error">{error}</p>}{message && <p role="status" className="alert success">{message}</p>}
    {canTrain && <details className="panel"><summary>Import or download daily sales history</summary><p className="section-help">CSV header: <code>sku,warehouse_code,sale_date,quantity</code>. Dates use YYYY-MM-DD. Maximum 2 MB / 20,000 rows. Imports replace only matching product, warehouse and date rows. Missing calendar days count as zero sales during training. At least 35 observations are required per series.</p>
      <button className="ghost-button" onClick={() => void download("/forecast/history.csv", "sales-history.csv")}>Download current history / template</button>
      <form className="import-form" onSubmit={importHistory}><label>Daily sales CSV<input type="file" name="file" accept=".csv,text/csv" required /></label><label className="checkbox-label"><input type="checkbox" required /> I understand this updates history and clears the previous forecast.</label><button className="primary-button dark" disabled={busy}>Validate and import</button></form>
    </details>}
    <article className="panel"><div className="panel-heading"><div><p className="eyebrow">Stock decisions</p><h3>Replenishment recommendations</h3></div><button className="ghost-button" onClick={() => void download("/reports/forecast", "forecast-report.csv")}>Download forecast CSV</button></div>
      <p className="section-help">“At run” is the stock snapshot used by the model. “Now” is the current available balance. Run again after stock changes to update the recommendation.</p>
      <div className="table-wrap"><table><thead><tr><th>Product / warehouse</th><th>Demand</th><th>Available at run</th><th>Available now</th><th>Suggested receipt</th><th>Risk / explanation</th></tr></thead><tbody>{recommendations.map(r => {
        const now = inventory.find(b => b.product_id === r.product_id && b.warehouse_id === r.warehouse_id)?.available ?? 0;
        return <tr key={r.id}><td><strong>{products.find(p => p.id === r.product_id)?.name}</strong><small>{warehouses.find(w => w.id === r.warehouse_id)?.code} · {new Date(r.created_at).toLocaleString()}</small></td><td>{r.predicted_demand.toFixed(1)}</td><td>{r.available_stock}</td><td>{now}{now !== r.available_stock && <small>Changed since run</small>}</td><td><strong>{r.recommended_quantity}</strong></td><td><span className={`status-chip status-${r.risk_level}`}>{r.risk_level}</span><small>{r.rationale}</small></td></tr>;
      })}</tbody></table></div>{!recommendations.length && <p className="empty-state">No current forecast. Import history or run the model to begin.</p>}
    </article>
    {selected && <>
      <article className="panel"><p className="eyebrow">Recorded evaluation</p><h3>Model versus actual sales</h3><p className="section-help">{evaluation.method}</p><label>Product and warehouse<select value={selected.product_id+":"+selected.warehouse_id} onChange={e => setSeriesId(e.target.value)}>{evaluation.series.map(s => <option key={s.series} value={s.product_id+":"+s.warehouse_id}>{s.series}</option>)}</select></label>
        <div className="evaluation-kpis"><div><span>Model MAE</span><strong>{selected.mae.toFixed(2)}</strong><small>Average absolute error, units/day</small></div><div><span>Model RMSE</span><strong>{selected.rmse.toFixed(2)}</strong><small>Penalizes larger errors</small></div><div><span>Weekly baseline MAE</span><strong>{selected.baseline_mae.toFixed(2)}</strong><small>Repeat the last training week</small></div><div><span>Selected model</span><strong className="model-label">{selected.selected_model}</strong><small>{selected.training_days} train / {selected.test_days} test days</small></div></div>
        <p className="section-help">Training ends {selected.train_end}. Holdout: {selected.test_start} to {selected.test_end}. History age at run: {selected.stale_days} days. Evaluation saved {evaluation.created_at ? new Date(evaluation.created_at).toLocaleString() : ""}.</p>
        <HoldoutChart series={selected} />
        <details><summary>View exact holdout values</summary><div className="table-wrap"><table><thead><tr><th>Date</th><th>Actual units</th><th>Model units</th><th>Weekly baseline</th></tr></thead><tbody>{selected.holdout.map(p => <tr key={p.date}><td>{p.date}</td><td>{p.actual}</td><td>{p.model}</td><td>{p.baseline}</td></tr>)}</tbody></table></div></details>
      </article>
      <article className="panel"><h3>Daily demand estimates</h3><p className="section-help">Ranges show approximate uncertainty, not a guaranteed 95% confidence score. Old history and longer horizons increase uncertainty.</p><div className="table-wrap"><table><thead><tr><th>Date</th><th>Predicted units</th><th>Lower estimate</th><th>Upper estimate</th><th>Model</th></tr></thead><tbody>{future.map(f => <tr key={f.forecast_date}><td>{f.forecast_date}</td><td>{f.predicted_demand.toFixed(2)}</td><td>{f.lower_bound.toFixed(2)}</td><td>{f.upper_bound.toFixed(2)}</td><td>{f.model_name}</td></tr>)}</tbody></table></div>{!future.length && <p>No current predictions. This evaluation is retained from the previous run.</p>}<p className="section-help">{evaluation.limitations}</p></article>
    </>}
    {!!evaluation.skipped?.length && <article className="panel"><h3>Series needing more data</h3>{evaluation.skipped.map(s => <p key={s.series}>{s.series}: {s.reason}</p>)}</article>}
  </section>;
}

function HoldoutChart({ series }: { series: Series }) {
  const max = Math.max(1, ...series.holdout.flatMap(p => [p.actual, p.model, p.baseline]));
  const line = (key: "actual" | "model" | "baseline") => series.holdout.map((p, i) => `${50+i/Math.max(1, series.holdout.length-1)*820},${240-p[key]/max*205}`).join(" ");
  return <div className="forecast-chart"><svg viewBox="0 0 920 290" role="img" aria-label="Actual sales, model predictions and weekly baseline over the holdout period. Exact values available below.">
    {[0, .25, .5, .75, 1].map(n => <g key={n}><line x1="50" x2="870" y1={240-n*205} y2={240-n*205} stroke="#dce4e5" /><text x="40" y={244-n*205} textAnchor="end" fontSize="12" fill="#53616b">{(max*n).toFixed(0)}</text></g>)}
    <polyline points={line("actual")} fill="none" stroke="#156c59" strokeWidth="3" /><polyline points={line("model")} fill="none" stroke="#7161c4" strokeWidth="3" /><polyline points={line("baseline")} fill="none" stroke="#bf7843" strokeWidth="2" strokeDasharray="6 4" />
    <text x="50" y="266" fontSize="12">{series.test_start}</text><text x="870" y="266" textAnchor="end" fontSize="12">{series.test_end}</text>
  </svg><div className="chart-legend"><span style={{ color: "#156c59" }}>Actual sales</span><span style={{ color: "#7161c4" }}>Random Forest</span><span style={{ color: "#bf7843" }}>Weekly baseline</span></div></div>;
}

type Analytics = { observed_at: string; warehouses: Row[]; merchants: Row[]; deliveries: Row[]; financial: Record<string, number>; shipping: { active_shipments: number; delivered: number; currently_delayed: number; completion_percent: number; average_delivery_hours: number | null }; definitions: Record<string, string> };
export function AnalyticsReports({ token }: { token: string }) {
  const [data, setData] = useState<Analytics | null>(null);
  const [error, setError] = useState("");
  useEffect(() => { apiCall<Analytics>(token, "/analytics/detail").then(setData).catch(e => setError(String(e))); }, [token]);
  async function download(kind: string) { try { await downloadReport(token, "/reports/"+kind, `globalcommerce-${kind}.csv`); } catch (caught) { setError(String(caught)); } }
  const usd = (n: number) => new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" }).format(n);
  return <section className="management-page">{error && <p className="alert error" role="alert">{error}</p>}{!data && !error && <p role="status">Loading analytics…</p>}
    <article className="panel"><p className="eyebrow">Reporting centre</p><h2>Operational evidence, ready to export</h2><p className="section-help">Reports use the same database as your orders and inventory. Financial values convert each order using its saved checkout exchange rate. Exports reflect data at download time.</p><div className="report-downloads">{["inventory", "warehouses", "merchants", "orders", "deliveries", "financial", "forecast"].map(kind => <button className="ghost-button" key={kind} onClick={() => void download(kind)}>{kind[0].toUpperCase()+kind.slice(1)} CSV ↓</button>)}</div></article>
    {data && <>
      <div className="inventory-kpis"><div className="mini-metric mint"><span>Merchandise value</span><strong>{usd(data.financial.merchandise_value_usd)}</strong><small>Goods only, cancelled excluded</small></div><div className="mini-metric violet"><span>Checkout value</span><strong>{usd(data.financial.checkout_value_usd)}</strong><small>Goods + shipping + duty + tax</small></div><div className="mini-metric blue"><span>Captured payments</span><strong>{usd(data.financial.captured_payments_usd)}</strong><small>Delivered orders, simulated</small></div><div className="mini-metric coral"><span>Delivery completion</span><strong>{data.shipping.completion_percent}%</strong><small>{data.shipping.delivered} of {data.shipping.active_shipments} non-cancelled shipments</small></div></div>
      <article className="panel"><h3>Warehouse utilization</h3><p className="section-help">{data.definitions.warehouse}</p><div className="warehouse-capacity-grid">{data.warehouses.map(w => <div className="capacity-card" key={String(w.warehouse)}><strong>{w.warehouse}</strong><span>{w.utilization_percent}% used</span><progress max={100} value={Number(w.utilization_percent)} aria-label={`${w.warehouse} utilization`} /><p>{w.on_hand} on hand / {w.capacity_units} capacity</p><small>{w.reserved} reserved · {w.available} available</small></div>)}</div></article>
      <article className="panel"><h3>Merchant performance</h3><div className="table-wrap"><table><thead><tr><th>Merchant</th><th>Status</th><th>Products</th><th>Orders</th><th>Units</th><th>Merchandise USD</th></tr></thead><tbody>{data.merchants.map(m => <tr key={String(m.merchant)}><td>{m.merchant}</td><td>{m.status}</td><td>{m.products}</td><td>{m.orders}</td><td>{m.units}</td><td>{usd(Number(m.merchandise_value_usd))}</td></tr>)}</tbody></table></div></article>
      <article className="panel"><h3>Delivery performance</h3><p className="section-help">{data.definitions.delivery} {data.shipping.currently_delayed} currently delayed. Average recorded delivery time: {data.shipping.average_delivery_hours === null ? "not available until a delivery completes" : data.shipping.average_delivery_hours+" hours (simulated workflow)"}.</p><div className="table-wrap"><table><thead><tr><th>Order</th><th>Route</th><th>Status</th><th>Elapsed hours</th><th>Delay recorded</th></tr></thead><tbody>{data.deliveries.map(d => <tr key={String(d.order_number)}><td>{d.order_number}<small>{d.tracking_number}</small></td><td>{d.origin} → {d.destination}</td><td>{d.shipment_status}</td><td>{d.elapsed_hours ?? "—"}</td><td>{d.had_delay ? "Yes" : "No"}</td></tr>)}</tbody></table></div></article>
      <p className="section-help">Snapshot: {new Date(data.observed_at).toLocaleString()}. {data.definitions.financial}</p>
    </>}
  </section>;
}
