import { useEffect, useState, useCallback } from "react";
import { Check, Ban, Search } from "lucide-react";
import { api, ReconRow, Vendor, fmtMoney, fmtPct, fmtNum } from "../api";
import { useToast } from "../components/Toast";
import { LineTarget } from "../App";

interface Props { openLine: (t: LineTarget) => void; reasonCodes: string[]; }

export default function Reconciliation({ openLine, reasonCodes }: Props) {
  const toast = useToast();
  const [vendors, setVendors] = useState<Vendor[]>([]);
  const [reasons, setReasons] = useState<string[]>([]);
  const [rows, setRows] = useState<ReconRow[]>([]);
  const [totalRisk, setTotalRisk] = useState(0);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  // filters
  const [vendorId, setVendorId] = useState("");
  const [reason, setReason] = useState("");
  const [minRisk, setMinRisk] = useState<number>(0);
  const [search, setSearch] = useState("");

  // selection
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [decReason, setDecReason] = useState("");
  const [note, setNote] = useState("");

  const rowKey = (r: ReconRow) => `${r.invoice_id}::${r.inv_line_no}`;

  useEffect(() => {
    api.vendors().then(setVendors).catch(() => {});
    api.reasons().then(setReasons).catch(() => {});
  }, []);

  const load = useCallback(() => {
    setLoading(true);
    setErr(null);
    api.reconciliation({ vendor_id: vendorId, reason, min_risk: minRisk, search })
      .then((r) => { setRows(r.rows); setTotalRisk(r.total_risk); setSelected(new Set()); })
      .catch((e) => setErr(e.message))
      .finally(() => setLoading(false));
  }, [vendorId, reason, minRisk, search]);

  useEffect(() => { load(); }, [vendorId, reason]); // eslint-disable-line

  const toggle = (r: ReconRow) => {
    setSelected((s) => {
      const n = new Set(s);
      const k = rowKey(r);
      n.has(k) ? n.delete(k) : n.add(k);
      return n;
    });
  };
  const allSelected = rows.length > 0 && selected.size === rows.length;
  const toggleAll = () => {
    setSelected(allSelected ? new Set() : new Set(rows.map(rowKey)));
  };

  const decide = async (to_disp: "APPROVED" | "REJECTED") => {
    if (!decReason) { toast("error", "Select a decision reason first."); return; }
    const picks = rows.filter((r) => selected.has(rowKey(r)));
    if (picks.length === 0) return;
    setSubmitting(true);
    try {
      const res = await api.decisions({
        lines: picks.map((r) => ({ invoice_id: r.invoice_id, inv_line_no: r.inv_line_no, from_disp: "HOLD" })),
        to_disp, reason_code: decReason, note,
      });
      toast("success", `${to_disp === "APPROVED" ? "Approved" : "Rejected"} ${res.written} line(s) — audit written.`);
      setNote("");
      load();
    } catch (e: any) {
      toast("error", e.message || "Decision failed.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <>
      <div className="page-head">
        <h1>Reconciliation</h1>
        <p>Lines on hold, ranked by $-at-risk × AI hold-probability. Select rows, then bulk approve or
          reject — each decision writes one row to the audit log and clears it from the queue.</p>
      </div>

      <div className="card card-pad">
        <div className="filters">
          <div className="field">
            <label>Supplier</label>
            <select value={vendorId} onChange={(e) => setVendorId(e.target.value)}>
              <option value="">All suppliers</option>
              {vendors.map((v) => <option key={v.vendor_id} value={v.vendor_id}>{v.vendor_name}</option>)}
            </select>
          </div>
          <div className="field">
            <label>Reason</label>
            <select value={reason} onChange={(e) => setReason(e.target.value)}>
              <option value="">All reasons</option>
              {reasons.map((r) => <option key={r} value={r}>{r}</option>)}
            </select>
          </div>
          <div className="field">
            <label>Min $ at risk</label>
            <input type="number" min={0} step={500} value={minRisk}
              onChange={(e) => setMinRisk(Number(e.target.value) || 0)} />
          </div>
          <div className="field grow">
            <label>Search (invoice / SKU / vendor)</label>
            <input value={search} onChange={(e) => setSearch(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && load()} placeholder="e.g. INV-004821, PROD-18, Lafayette" />
          </div>
          <button className="btn btn-ghost" onClick={load}><Search size={15} /> Apply</button>
        </div>
      </div>

      <div className="summary-line">
        <b>{fmtNum(rows.length)}</b> lines on hold · <b>{fmtMoney(totalRisk)}</b> at risk
        {search && <span className="muted"> · filtered by “{search}”</span>}
      </div>

      {selected.size > 0 && (
        <div className="bulkbar">
          <span className="count">{selected.size} selected</span>
          <select value={decReason} onChange={(e) => setDecReason(e.target.value)}>
            <option value="">Decision reason (required)…</option>
            {reasonCodes.map((r) => <option key={r} value={r}>{r}</option>)}
          </select>
          <input placeholder="Note (optional)" value={note} onChange={(e) => setNote(e.target.value)} style={{ minWidth: 220 }} />
          <div className="spacer" />
          <button className="btn btn-approve" disabled={submitting} onClick={() => decide("APPROVED")}>
            <Check size={16} /> Bulk approve
          </button>
          <button className="btn btn-reject" disabled={submitting} onClick={() => decide("REJECTED")}>
            <Ban size={16} /> Bulk reject
          </button>
        </div>
      )}

      {loading ? (
        <div className="loading"><span className="spinner" /> Loading queue…</div>
      ) : err ? (
        <div className="errorbox">Could not load the queue: {err}</div>
      ) : rows.length === 0 ? (
        <div className="empty">No held lines match these filters.</div>
      ) : (
        <div className="grid-wrap">
          <table className="grid">
            <thead>
              <tr>
                <th style={{ width: 36 }}><input type="checkbox" checked={allSelected} onChange={toggleAll} /></th>
                <th>Invoice</th>
                <th>Supplier</th>
                <th>SKU</th>
                <th>Reason</th>
                <th className="num">Price var</th>
                <th className="num">AI hold prob</th>
                <th className="num">$ at risk</th>
                <th className="num">Priority</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => {
                const sel = selected.has(rowKey(r));
                return (
                  <tr key={rowKey(r)} className={sel ? "selected" : ""}>
                    <td><input type="checkbox" checked={sel} onChange={() => toggle(r)} /></td>
                    <td>
                      <span className="row-link" onClick={() => openLine({ invoice_id: r.invoice_id, inv_line_no: r.inv_line_no })}>
                        {r.invoice_no}
                      </span>
                      <span className="muted"> · ln {r.inv_line_no}</span>
                    </td>
                    <td>{r.vendor_name}</td>
                    <td className="mono">{r.product_no}</td>
                    <td><span className="pill hold">{r.reason_code}</span></td>
                    <td className="num">{fmtPct(r.price_var_pct)}</td>
                    <td className="num">{r.hold_probability?.toFixed(3)}</td>
                    <td className="num money">{fmtMoney(r.amt_at_risk)}</td>
                    <td className="num money">{fmtMoney(r.priority)}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
