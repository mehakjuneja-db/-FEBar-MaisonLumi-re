import { useEffect, useState, useCallback } from "react";
import { Check, Ban, Sparkles, CheckCircle2, XCircle } from "lucide-react";
import { api, LineResp, fmtMoney, fmtPct } from "../api";
import { useToast } from "../components/Toast";
import { LineTarget } from "../App";

interface Props { target: LineTarget | null; reasonCodes: string[]; }

export default function LineDetail({ target, reasonCodes }: Props) {
  const toast = useToast();
  const [invoiceId, setInvoiceId] = useState(target?.invoice_id || "");
  const [lineNo, setLineNo] = useState<number>(target?.inv_line_no || 1);
  const [data, setData] = useState<LineResp | null>(null);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [reason, setReason] = useState("");
  const [note, setNote] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const fetchLine = useCallback((iv: string, ln: number) => {
    if (!iv) return;
    setLoading(true); setErr(null); setData(null);
    api.line(iv, ln).then((d) => {
      setData(d);
      setReason(d.row.reason_code || "");
    }).catch((e) => setErr(e.message)).finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    if (target?.invoice_id) {
      setInvoiceId(target.invoice_id);
      setLineNo(target.inv_line_no);
      fetchLine(target.invoice_id, target.inv_line_no);
    }
  }, [target, fetchLine]);

  const decide = async (to_disp: "APPROVED" | "REJECTED") => {
    if (!data) return;
    if (!reason) { toast("error", "Select a reason code first."); return; }
    setSubmitting(true);
    try {
      await api.decisions({
        lines: [{ invoice_id: invoiceId, inv_line_no: lineNo, from_disp: data.row.eff_disp || "HOLD" }],
        to_disp, reason_code: reason, note,
      });
      toast("success", `${to_disp === "APPROVED" ? "Approved" : "Rejected"} — audit row written.`);
      setNote("");
      fetchLine(invoiceId, lineNo);
    } catch (e: any) {
      toast("error", e.message || "Decision failed.");
    } finally { setSubmitting(false); }
  };

  const row = data?.row;

  return (
    <>
      <div className="page-head">
        <h1>Line detail</h1>
        <p>PO / GR / Invoice side-by-side with per-field match checks, a live AI recommendation, and a
          plain-language root cause. Decide a single line here, or open one from Reconciliation.</p>
      </div>

      <div className="card card-pad">
        <div className="filters">
          <div className="field grow">
            <label>Invoice ID</label>
            <input value={invoiceId} onChange={(e) => setInvoiceId(e.target.value)}
              placeholder="e.g. INV-004821" onKeyDown={(e) => e.key === "Enter" && fetchLine(invoiceId, lineNo)} />
          </div>
          <div className="field">
            <label>Line #</label>
            <input type="number" min={1} value={lineNo} onChange={(e) => setLineNo(Number(e.target.value) || 1)} style={{ minWidth: 90 }} />
          </div>
          <button className="btn btn-primary" onClick={() => fetchLine(invoiceId, lineNo)} disabled={!invoiceId}>Load line</button>
        </div>
      </div>

      {loading && <div className="loading" style={{ marginTop: 16 }}><span className="spinner" /> Loading line…</div>}
      {err && <div className="errorbox" style={{ marginTop: 16 }}>{err}</div>}
      {!loading && !data && !err && <div className="empty" style={{ marginTop: 16 }}>Enter an invoice ID, or open a line from the Reconciliation page.</div>}

      {data && row && (
        <>
          <h2 className="section-title" style={{ marginTop: 24 }}>
            {row.invoice_no} · line {row.inv_line_no} · {row.vendor_name}
          </h2>
          <div className="summary-line" style={{ marginTop: -6 }}>
            <DispPill d={row.eff_disp} /> &nbsp; reason <span className="pill neutral">{row.reason_code || "—"}</span>
            &nbsp; $ at risk <b style={{ fontSize: 15 }}>{fmtMoney(row.amt_at_risk)}</b>
            &nbsp; terms <span className="muted">{row.payment_terms || "—"}</span>
          </div>

          <div className="grid-wrap" style={{ marginTop: 8 }}>
            <table className="compare-grid">
              <thead>
                <tr><th>Field</th><th>PO</th><th>Goods receipt</th><th>Invoice</th><th>Match</th></tr>
              </thead>
              <tbody>
                {data.compare.map((c) => (
                  <tr key={c.field}>
                    <td className="field-name">{c.field}</td>
                    <td>{fmtCell(c.po)}</td>
                    <td>{fmtCell(c.gr)}</td>
                    <td>{fmtCell(c.invoice)}</td>
                    <td>
                      {c.match === null ? <span className="chip na">—</span> :
                        c.match ? <span className="chip ok"><CheckCircle2 size={13} /> match</span> :
                          <span className="chip bad"><XCircle size={13} /> mismatch</span>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="ai-panel" style={{ marginTop: 20 }}>
            <h3><Sparkles size={18} color="#8c6a38" /> AI recommendation</h3>
            <div className="ai-rec">
              <span className={`ai-badge ${data.ai.recommendation === "HOLD" ? "hold" : "approve"}`}>
                {data.ai.recommendation}
              </span>
              <div className="ai-meta">
                <div>
                  {data.ai.source === "live"
                    ? <><b>Live endpoint</b> · accord-holdrecommender</>
                    : <><b>Batch fallback</b> · endpoint unavailable</>}
                </div>
                <div>Batch hold probability: <b>{fmtPct(data.ai.hold_probability)}</b></div>
                {data.ai.source === "batch" && data.ai.error &&
                  <div className="caption">Endpoint: {data.ai.error}…</div>}
              </div>
            </div>
            <div className="ai-root"><b>Root cause:</b> {data.root_cause}</div>
          </div>

          <h2 className="section-title">Decision</h2>
          <div className="card card-pad">
            <div className="filters">
              <div className="field">
                <label>Reason code</label>
                <select value={reason} onChange={(e) => setReason(e.target.value)}>
                  <option value="">Select…</option>
                  {reasonCodes.map((r) => <option key={r} value={r}>{r}</option>)}
                </select>
              </div>
              <div className="field grow">
                <label>Note (optional)</label>
                <input value={note} onChange={(e) => setNote(e.target.value)} placeholder="Add context for the audit trail" />
              </div>
              <button className="btn btn-approve" disabled={submitting} onClick={() => decide("APPROVED")}><Check size={16} /> Approve</button>
              <button className="btn btn-reject" disabled={submitting} onClick={() => decide("REJECTED")}><Ban size={16} /> Reject</button>
            </div>
          </div>
        </>
      )}
    </>
  );
}

function DispPill({ d }: { d: string }) {
  const cls = d === "HOLD" ? "hold" : d === "REJECTED" ? "rejected" : d === "AUTO_APPROVED" ? "auto" : "approved";
  return <span className={`pill ${cls}`}>{d}</span>;
}

function fmtCell(v: any) {
  if (v === null || v === undefined || v === "") return <span className="muted">—</span>;
  if (typeof v === "number") return Number.isInteger(v) ? v.toLocaleString() : v.toFixed(2);
  return String(v);
}
