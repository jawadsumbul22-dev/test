"use client";
import { FormEvent, useCallback, useEffect, useState } from "react";

const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";
export type Row = Record<string, string | number | boolean | null>;
type Field = { name: string; label: string; type?: string; min?: number; options?: { value: string; label: string }[] };

export async function apiCall<T>(token: string, path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers);
  headers.set("Authorization", `Bearer ${token}`);
  if (options.body && !(options.body instanceof FormData)) headers.set("Content-Type", "application/json");
  const response = await fetch(API+path, { ...options, headers });
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    const detail = typeof body.detail === "string" ? body.detail : Array.isArray(body.detail) ? body.detail.map((d: { msg: string }) => d.msg).join("; ") : `Request failed (${response.status})`;
    throw new Error(detail);
  }
  return response.json();
}

export async function downloadReport(token: string, path: string, filename: string) {
  const response = await fetch(API+path, { headers: { Authorization: `Bearer ${token}` } });
  if (!response.ok) throw new Error(`Download failed (${response.status}). Please sign in or refresh.`);
  const url = URL.createObjectURL(await response.blob());
  const anchor = document.createElement("a");
  anchor.href = url; anchor.download = filename; anchor.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function Editor({ title, help, fields, rows = [], labelKey = "name", endpoint, token, onSaved, allowCreate = true, defaults = {} }: {
  title: string; help: string; fields: Field[]; rows?: Row[]; labelKey?: string; endpoint: string;
  token: string; onSaved: () => Promise<void>; allowCreate?: boolean; defaults?: Row;
}) {
  const [id, setId] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const selected = rows.find(r => r.id === id);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setError(""); setMessage("");
    const data = new FormData(event.currentTarget);
    const payload: Row = {};
    for (const field of fields) {
      if (id && ["password", "email"].includes(field.name)) continue;
      const value = String(data.get(field.name) || "");
      payload[field.name] = field.type === "number" ? Number(value) : field.type === "boolean" ? value === "true" : value;
    }
    try {
      await apiCall(token, endpoint+(id ? "/"+id : ""), { method: id ? "PATCH" : "POST", body: JSON.stringify(payload) });
      await onSaved();
      setMessage(id ? "Changes saved and recorded in the audit log." : "Record created successfully.");
    } catch (caught) { setError(caught instanceof Error ? caught.message : "Unable to save"); }
    finally { setBusy(false); }
  }
  return <article className="panel admin-editor"><p className="eyebrow">Administration</p><h3>{title}</h3><p className="section-help">{help}</p>
    <label>Choose record<select value={id} onChange={e => { setId(e.target.value); setMessage(""); setError(""); }}>
      <option value="">{allowCreate ? "+ Create new record" : "Select a record to edit"}</option>
      {rows.map(row => <option key={String(row.id)} value={String(row.id)}>{String(row[labelKey] || row.id)}</option>)}
    </select></label>
    {(allowCreate || id) && <form key={id+JSON.stringify(selected)} onSubmit={submit} className="order-form">
      <div className="admin-fields">{fields.filter(f => !(id && ["password", "email"].includes(f.name))).map(field => {
        const initial = selected?.[field.name] ?? defaults[field.name] ?? (field.type === "boolean" ? true : "");
        return <label key={field.name}>{field.label}{field.type === "boolean" ?
          <select name={field.name} defaultValue={String(initial)}><option value="true">Active</option><option value="false">Inactive</option></select> : field.options ?
          <select name={field.name} defaultValue={String(initial)} required><option value="" disabled>Select…</option>{field.options.map(option => <option value={option.value} key={option.value}>{option.label}</option>)}</select> :
          <input name={field.name} type={field.type || "text"} defaultValue={String(initial)} required min={field.min} step={field.type === "number" ? "any" : undefined} minLength={field.type === "password" ? 10 : undefined} maxLength={field.type === "password" ? 128 : 180} />}</label>;
      })}</div>
      <button className="primary-button dark" disabled={busy}>{busy ? "Saving…" : id ? "Save changes" : "Create record"}</button>
    </form>}
    {error && <p className="alert error" role="alert">{error}</p>}{message && <p className="alert success" role="status">{message}</p>}
  </article>;
}

export default function Administration({ token, onChanged }: { token: string; onChanged: () => Promise<void> }) {
  const [section, setSection] = useState("People");
  const [data, setData] = useState<Record<string, Row[]>>({});
  const [error, setError] = useState("");
  const [loaded, setLoaded] = useState(false);
  const load = useCallback(async () => {
    try {
      const paths = { merchants: "/marketplace/merchants", customers: "/customers", categories: "/catalog/categories", products: "/catalog/products", warehouses: "/inventory/warehouses", balances: "/inventory/balances", accounts: "/admin/accounts", audit: "/admin/audit?limit=50" };
      const entries = await Promise.all(Object.entries(paths).map(async ([key, path]) => [key, await apiCall<Row[]>(token, path)] as const));
      setData(Object.fromEntries(entries)); setLoaded(true); setError("");
    } catch (caught) { setError(caught instanceof Error ? caught.message : "Unable to load administration"); }
  }, [token]);
  useEffect(() => { void load(); }, [load]);
  const saved = async () => { await load(); await onChanged(); };
  const options = (key: string, label = "name") => (data[key] || []).map(row => ({ value: String(row.id), label: String(row[label]) }));
  const currency = ["USD", "GBP", "EUR", "AED", "PKR"].map(value => ({ value, label: value }));
  const common = { token, onSaved: saved };
  return <section className="management-page">
    <div className="section-tabs" role="group" aria-label="Administration areas">{["People", "Catalogue", "Warehouses", "Access & audit"].map(s => <button className={section === s ? "primary-button dark" : "ghost-button"} key={s} onClick={() => setSection(s)}>{s}</button>)}</div>
    <p className="section-help">Manage records here, then inspect the operational dashboards. Existing orders keep their original checkout prices. Deactivation preserves history.</p>
    {error && <p className="alert error" role="alert">{error}</p>}{!loaded && !error && <p role="status">Loading administration…</p>}
    {loaded && section === "People" && <div className="admin-grid">
      <Editor {...common} title="Customer accounts" help="Register a buyer with a login, or edit their details and account status." endpoint="/customers" rows={data.customers} labelKey="display_name" defaults={{ country_code: "GB", preferred_currency: "GBP", is_active: true }} fields={[
        { name: "display_name", label: "Full name" }, { name: "country_code", label: "Country code (GB, AE, PK, DE)" },
        { name: "preferred_currency", label: "Preferred currency", options: currency }, { name: "email", label: "Login email", type: "email" },
        { name: "password", label: "Initial password (10+ characters)", type: "password" }, { name: "is_active", label: "Account status", type: "boolean" }]} />
      <Editor {...common} title="Register merchant" help="New sellers start as pending. Verify them below before their products can be ordered." endpoint="/marketplace/merchants" fields={[
        { name: "company_name", label: "Company name" }, { name: "country_code", label: "Country code" },
        { name: "email", label: "Seller login email", type: "email" }, { name: "password", label: "Initial password (10+ characters)", type: "password" }]} />
      <Editor {...common} title="Merchant verification" help="Record your simulated evidence review. Suspension stops new orders for this merchant." endpoint="/marketplace/merchants" allowCreate={false} rows={data.merchants} labelKey="company_name" fields={[
        { name: "status", label: "Verification status", options: ["pending", "verified", "suspended"].map(value => ({ value, label: value })) },
        { name: "verification_notes", label: "Review notes and evidence" }]} />
    </div>}
    {loaded && section === "Catalogue" && <div className="admin-grid">
      <Editor {...common} title="Products" help="Register products, update prices, change category or deactivate a listing. Receive stock separately in Inventory." endpoint="/catalog/products" rows={data.products} defaults={{ active: true, weight_kg: .5 }} fields={[
        { name: "name", label: "Product name" }, { name: "sku", label: "Unique SKU" }, { name: "merchant_id", label: "Merchant", options: options("merchants", "company_name") },
        { name: "category_id", label: "Category", options: options("categories") }, { name: "unit_price_usd", label: "Unit price (USD)", type: "number", min: .01 },
        { name: "weight_kg", label: "Weight (kg)", type: "number", min: .001 }, { name: "hs_code", label: "HS customs code" }, { name: "active", label: "Listing status", type: "boolean" }]} />
      <Editor {...common} title="Product categories" help="Create or rename categories without changing existing product links." endpoint="/catalog/categories" rows={data.categories} fields={[{ name: "name", label: "Category name" }]} />
    </div>}
    {loaded && section === "Warehouses" && <div className="admin-grid">
      <Editor {...common} title="Warehouses" help="Capacity is measured in units. The API prevents receipts and adjustments that exceed capacity." endpoint="/inventory/warehouses" rows={data.warehouses} fields={[
        { name: "code", label: "Unique warehouse code" }, { name: "name", label: "Warehouse name" }, { name: "city", label: "City" },
        { name: "country_code", label: "Country code" }, { name: "capacity_units", label: "Capacity in units", type: "number", min: 1 }]} />
      <Editor {...common} title="Stock count and reorder point" help="Use only for a verified stock count. On hand cannot fall below reserved units. Every change records the difference and reason." endpoint="/inventory/balances" allowCreate={false}
        rows={(data.balances || []).map(b => ({ ...b, name: `${data.products?.find(p => p.id === b.product_id)?.name} / ${data.warehouses?.find(w => w.id === b.warehouse_id)?.code}` }))}
        fields={[{ name: "on_hand", label: "Verified on-hand count", type: "number", min: 0 }, { name: "reorder_point", label: "Alert at or below", type: "number", min: 0 }, { name: "reason", label: "Reason (at least 5 characters)" }]} />
    </div>}
    {loaded && section === "Access & audit" && <>
      <div className="admin-grid"><Editor {...common} title="Staff access" help="Create separate staff logins for the warehouse, logistics and analyst roles." endpoint="/admin/accounts" fields={[
        { name: "full_name", label: "Full name" }, { name: "email", label: "Email", type: "email" }, { name: "password", label: "Initial password", type: "password" },
        { name: "role", label: "Role", options: ["warehouse", "logistics", "analyst", "admin"].map(value => ({ value, label: value })) }]} />
      <Editor {...common} title="Account status" help="Deactivating an account immediately blocks its existing token. You cannot deactivate yourself." endpoint="/admin/accounts" allowCreate={false} rows={data.accounts} labelKey="email" fields={[
        { name: "full_name", label: "Full name" }, { name: "is_active", label: "Access status", type: "boolean" }]} /></div>
      <article className="panel"><h3>Recent audit history</h3><p className="section-help">Latest 50 administrative and operational events. Passwords and access tokens are never recorded here.</p><div className="table-wrap"><table><thead><tr><th>Time</th><th>Action</th><th>Entity</th><th>Details</th></tr></thead><tbody>{data.audit?.map(row => <tr key={String(row.id)}><td>{new Date(String(row.created_at)).toLocaleString()}</td><td>{row.action}</td><td>{row.entity_type}</td><td>{row.details}</td></tr>)}</tbody></table></div></article>
    </>}
  </section>;
}
