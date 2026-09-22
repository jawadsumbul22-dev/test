"use client";
import { useEffect, useState } from "react";
import { apiCall } from "./Administration";
type Report = { orders: number; units: number; merchandise_value_usd: number; lines: { order_number: string; product: string; quantity: number; status: string; line_value_usd: number }[] };
export function MerchantReport({ token }: { token: string }) {
  const [data, setData] = useState<Report | null>(null);
  const [error, setError] = useState("");
  useEffect(() => { apiCall<Report>(token, "/marketplace/my-report").then(setData).catch(e => setError(e.message)); }, [token]);
  if (error) return <p className="alert" role="alert">{error}</p>;
  if (!data) return <p role="status">Loading your merchant report…</p>;
  return <section><h3>Your merchant performance</h3><p>{data.orders} orders · {data.units} units · USD {data.merchandise_value_usd.toFixed(2)} merchandise value</p><p className="section-help">Only your products are included. Cancelled orders are excluded; values are not captured payment totals.</p><div className="table-wrap"><table><thead><tr><th>Order</th><th>Product</th><th>Quantity</th><th>Status</th><th>USD value</th></tr></thead><tbody>{data.lines.map((line, i) => <tr key={line.order_number + i}><td>{line.order_number}</td><td>{line.product}</td><td>{line.quantity}</td><td>{line.status}</td><td>{line.line_value_usd.toFixed(2)}</td></tr>)}</tbody></table></div>{!data.lines.length && <p>No orders for your products yet.</p>}</section>;
}
