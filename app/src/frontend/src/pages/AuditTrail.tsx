import { useEffect, useState } from "react";
import { api, AuditRow, fmtNum } from "../api";

export default function AuditTrail() {
  const [rows, setRows] = useState<AuditRow[]>([]);
  const [err, setErr] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.audit().then(setRows).catch((e) => setErr(e.message)).finally(() => setLoading(false));
  }, []);

  const pill = (d: string) => {
    const cls = d === "HOLD" ? "hold" : d === "REJECTED" ? "rejected" : d === "AUTO_APPROVED" ? "auto" : "approved";
    return <span className={`pill ${cls}`}>{d}</span>;
  };

  return (
    <>
      <div className="page-head">
        <h1>Audit trail</h1>
        <p>Append-only record of every analyst decision — who, when, from → to, reason, and note.
          Effective dispositions everywhere in the app derive from this governed log.</p>
      </div>

      {loading ? (
        <div className="loading"><span className="spinner" /> Loading audit log…</div>
      ) : err ? (
        <div className="errorbox">Could not load audit log: {err}</div>
      ) : rows.length === 0 ? (
        <div className="empty">No decisions recorded yet. Approve or reject lines on Reconciliation or Line detail.</div>
      ) : (
        <>
          <div className="summary-line"><b>{fmtNum(rows.length)}</b> most-recent decisions</div>
          <div className="grid-wrap">
            <table className="grid">
              <thead>
                <tr>
                  <th>Decided at</th><th>Actor</th><th>Invoice</th><th className="num">Line</th>
                  <th>From</th><th>To</th><th>Reason</th><th>Note</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((r, i) => (
                  <tr key={i}>
                    <td className="mono">{r.decided_at}</td>
                    <td>{r.actor}</td>
                    <td className="mono">{r.invoice_id}</td>
                    <td className="num">{r.inv_line_no}</td>
                    <td>{pill(r.from_disp)}</td>
                    <td>{pill(r.to_disp)}</td>
                    <td><span className="pill neutral">{r.reason_code}</span></td>
                    <td className="muted">{r.note || "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </>
  );
}
