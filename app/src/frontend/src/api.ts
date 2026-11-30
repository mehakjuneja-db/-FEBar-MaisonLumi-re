// Thin fetch client for the Accord FastAPI backend. All data routes live under /api.

export interface Dispo { disposition: string; lines: number; amt_at_risk: number | null; }
export interface SummaryResp {
  kpis: { suppliers: number; invoices: number; lines: number };
  dispositions: Dispo[];
}
export interface TrendRow { period: string; disposition: string; lines: number; }
export interface Vendor { vendor_id: string; vendor_name: string; }
export interface ReconRow {
  invoice_id: string; inv_line_no: number; vendor_name: string; invoice_no: string;
  product_no: string; amt_at_risk: number; reason_code: string; price_var_pct: number | null;
  hold_probability: number; priority: number; disposition: string;
}
export interface ReconResp { rows: ReconRow[]; count: number; total_risk: number; }
export interface ExcRow { grp: string; lines: number; amt_at_risk: number; }
export interface ExcResp { by_reason: ExcRow[]; by_vendor: ExcRow[]; }
export interface CompareRow { field: string; po: any; gr: any; invoice: any; match: boolean | null; }
export interface LineResp {
  row: Record<string, any>;
  compare: CompareRow[];
  ai: { source: string; recommendation: string; hold_probability: number; error: string | null };
  root_cause: string;
}
export interface AskResp {
  content: string | null;
  table: { columns: string[]; rows: any[][] } | null;
  sql: string | null;
  space_url: string;
  error: string | null;
}
export interface AuditRow {
  decided_at: string; actor: string; invoice_id: string; inv_line_no: number;
  from_disp: string; to_disp: string; reason_code: string; note: string;
}
export interface DecisionLine { invoice_id: string; inv_line_no: number; from_disp: string; }
export interface AppConfig {
  reason_codes: string[]; genie_space_url: string; catalog: string; endpoint: string;
  decision_store?: string;
  lakebase?: { enabled: boolean; online: boolean; rows?: number; error?: string };
}

async function get<T>(path: string): Promise<T> {
  const r = await fetch(`/api${path}`);
  const body = await r.json();
  if (!r.ok || (body && body.error && r.status >= 400)) {
    throw new Error(body?.error || `Request failed (${r.status})`);
  }
  // Data routes return {error} with a 502 on warehouse failure.
  if (body && typeof body === "object" && "error" in body && body.error && !("rows" in body)) {
    throw new Error(body.error);
  }
  return body as T;
}

async function post<T>(path: string, data: unknown): Promise<T> {
  const r = await fetch(`/api${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
  const body = await r.json();
  if (!r.ok) throw new Error(body?.error || `Request failed (${r.status})`);
  return body as T;
}

export const api = {
  config: () => get<AppConfig>("/config"),
  summary: () => get<SummaryResp>("/summary"),
  trend: (grain: string) => get<{ grain: string; rows: TrendRow[] }>(`/trend?grain=${grain}`),
  vendors: () => get<Vendor[]>("/vendors"),
  reasons: () => get<string[]>("/reasons"),
  reconciliation: (p: { vendor_id?: string; reason?: string; min_risk?: number; search?: string }) => {
    const qs = new URLSearchParams();
    if (p.vendor_id) qs.set("vendor_id", p.vendor_id);
    if (p.reason) qs.set("reason", p.reason);
    if (p.min_risk) qs.set("min_risk", String(p.min_risk));
    if (p.search) qs.set("search", p.search);
    return get<ReconResp>(`/reconciliation?${qs.toString()}`);
  },
  exceptions: () => get<ExcResp>("/exceptions"),
  line: (invoice_id: string, inv_line_no: number) =>
    get<LineResp>(`/line?invoice_id=${encodeURIComponent(invoice_id)}&inv_line_no=${inv_line_no}`),
  decisions: (d: { lines: DecisionLine[]; to_disp: string; reason_code: string; note: string }) =>
    post<{ written: number; to_disp: string; actor: string }>("/decisions", d),
  ask: (question: string) => post<AskResp>("/ask", { question }),
  audit: () => get<AuditRow[]>("/audit"),
};

export const fmtMoney = (v: number | null | undefined): string => {
  const n = Number(v);
  if (!isFinite(n)) return "$0";
  return `$${Math.round(n).toLocaleString("en-US")}`;
};
export const fmtPct = (v: number | null | undefined): string => {
  const n = Number(v);
  if (!isFinite(n)) return "—";
  return `${(n * 100).toFixed(1)}%`;
};
export const fmtNum = (v: number | null | undefined): string => {
  const n = Number(v);
  if (!isFinite(n)) return "0";
  return Math.round(n).toLocaleString("en-US");
};
