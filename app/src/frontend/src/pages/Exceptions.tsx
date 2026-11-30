import { useEffect, useState } from "react";
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Cell,
} from "recharts";
import { api, ExcResp, ExcRow, fmtMoney, fmtNum } from "../api";

export default function Exceptions() {
  const [data, setData] = useState<ExcResp | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.exceptions().then(setData).catch((e) => setErr(e.message)).finally(() => setLoading(false));
  }, []);

  return (
    <>
      <div className="page-head">
        <h1>Exceptions</h1>
        <p>Held and rejected lines grouped by reason and by supplier — where the dollars at risk
          concentrate. Drill into individual lines from the Reconciliation page.</p>
      </div>

      {loading ? (
        <div className="loading"><span className="spinner" /> Loading exceptions…</div>
      ) : err ? (
        <div className="errorbox">Could not load exceptions: {err}</div>
      ) : !data ? null : (
        <div className="row wrap">
          <Panel title="By reason code" rows={data.by_reason} labelKey="reason" />
          <Panel title="By supplier (top 15)" rows={data.by_vendor} labelKey="supplier" />
        </div>
      )}
    </>
  );
}

function Panel({ title, rows, labelKey }: { title: string; rows: ExcRow[]; labelKey: string }) {
  return (
    <div className="grow" style={{ minWidth: 420 }}>
      <h2 className="section-title">{title}</h2>
      {rows.length === 0 ? (
        <div className="empty">No exceptions.</div>
      ) : (
        <>
          <div className="card card-pad" style={{ marginBottom: 14 }}>
            <ResponsiveContainer width="100%" height={Math.max(220, rows.length * 34)}>
              <BarChart data={rows} layout="vertical" margin={{ left: 8, right: 16, top: 4, bottom: 4 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#eee4d3" horizontal={false} />
                <XAxis type="number" tick={{ fontSize: 11, fill: "#76728a" }}
                  tickFormatter={(v) => `$${Math.round(v / 1000)}k`} />
                <YAxis type="category" dataKey="grp" width={150} tick={{ fontSize: 11, fill: "#3a3850" }} />
                <Tooltip formatter={(v: any) => fmtMoney(v)} />
                <Bar dataKey="amt_at_risk" radius={[0, 4, 4, 0]}>
                  {rows.map((_, i) => <Cell key={i} fill={i === 0 ? "#b23a48" : "#b0894f"} />)}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
          <div className="grid-wrap">
            <table className="grid">
              <thead>
                <tr><th>{labelKey}</th><th className="num">Lines</th><th className="num">$ at risk</th></tr>
              </thead>
              <tbody>
                {rows.map((r) => (
                  <tr key={r.grp}>
                    <td>{r.grp}</td>
                    <td className="num">{fmtNum(r.lines)}</td>
                    <td className="num money">{fmtMoney(r.amt_at_risk)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}
