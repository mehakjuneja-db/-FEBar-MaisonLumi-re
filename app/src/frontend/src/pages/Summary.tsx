import { useEffect, useMemo, useState } from "react";
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer,
} from "recharts";
import { api, Dispo, SummaryResp, TrendRow, fmtMoney, fmtNum, fmtPct } from "../api";

const DISPO_COLOR: Record<string, string> = {
  AUTO_APPROVED: "#2e7d5b",
  APPROVED: "#5a9e7e",
  HOLD: "#c08a2e",
  REJECTED: "#b23a48",
};

function dispVal(d: Dispo[], name: string, col: "lines" | "amt_at_risk"): number {
  const r = d.find((x) => x.disposition === name);
  return r ? Number(r[col] || 0) : 0;
}

export default function Summary() {
  const [data, setData] = useState<SummaryResp | null>(null);
  const [trend, setTrend] = useState<TrendRow[]>([]);
  const [grain, setGrain] = useState("month");
  const [err, setErr] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    api.summary().then(setData).catch((e) => setErr(e.message)).finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    api.trend(grain).then((r) => setTrend(r.rows)).catch(() => setTrend([]));
  }, [grain]);

  const chartData = useMemo(() => {
    const byPeriod: Record<string, any> = {};
    const dispos = new Set<string>();
    for (const r of trend) {
      byPeriod[r.period] = byPeriod[r.period] || { period: r.period };
      byPeriod[r.period][r.disposition] = (byPeriod[r.period][r.disposition] || 0) + Number(r.lines);
      dispos.add(r.disposition);
    }
    return { rows: Object.values(byPeriod), keys: Array.from(dispos) };
  }, [trend]);

  if (loading) return <Head><div className="loading"><span className="spinner" /> Loading summary…</div></Head>;
  if (err) return <Head><div className="errorbox">Could not load summary: {err}</div></Head>;
  if (!data) return null;

  const k = data.kpis;
  const d = data.dispositions;

  // line counts + $-at-risk per disposition, with shares for the percentage stats
  const autoLines = dispVal(d, "AUTO_APPROVED", "lines") + dispVal(d, "APPROVED", "lines");
  const holdLines = dispVal(d, "HOLD", "lines");
  const rejLines = dispVal(d, "REJECTED", "lines");
  const totalLines = autoLines + holdLines + rejLines || Number(k.lines) || 1;

  const autoRisk = dispVal(d, "AUTO_APPROVED", "amt_at_risk") + dispVal(d, "APPROVED", "amt_at_risk");
  const holdRisk = dispVal(d, "HOLD", "amt_at_risk");
  const rejRisk = dispVal(d, "REJECTED", "amt_at_risk");
  const totalRisk = autoRisk + holdRisk + rejRisk || 1;

  const riskShare = (v: number) => (totalRisk > 1 ? " · " + fmtPct(v / totalRisk) + " of at-risk $" : "");

  return (
    <Head>
      <section className="tiles">
        <Tile label="Suppliers" value={fmtNum(k.suppliers)} cls="gold" />
        <Tile label="Invoices received" value={fmtNum(k.invoices)} cls="gold" />
        <Tile label="Invoice lines" value={fmtNum(k.lines)} cls="gold" />
      </section>

      <h2 className="section-title">Dispositions</h2>
      <section className="tiles">
        <Tile label="Auto-approved (touchless)" value={fmtNum(autoLines)}
          pct={fmtPct(autoLines / totalLines) + " of lines"}
          sub={fmtMoney(autoRisk) + " at risk"} cls="green" />
        <Tile label="On hold" value={fmtNum(holdLines)}
          pct={fmtPct(holdLines / totalLines) + " of lines"}
          sub={fmtMoney(holdRisk) + " at risk" + riskShare(holdRisk)} cls="amber" />
        <Tile label="Rejected" value={fmtNum(rejLines)}
          pct={fmtPct(rejLines / totalLines) + " of lines"}
          sub={fmtMoney(rejRisk) + " at risk" + riskShare(rejRisk)} cls="red" />
      </section>

      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginTop: 28 }}>
        <h2 className="section-title" style={{ margin: 0 }}>Dispositions trend</h2>
        <div className="toggle-group">
          {["week", "month", "year"].map((g) => (
            <button key={g} className={grain === g ? "active" : ""} onClick={() => setGrain(g)}>
              {g[0].toUpperCase() + g.slice(1)}
            </button>
          ))}
        </div>
      </div>

      <div className="card card-pad" style={{ marginTop: 12 }}>
        {chartData.rows.length === 0 ? (
          <div className="empty">No dated invoices to chart.</div>
        ) : (
          <ResponsiveContainer width="100%" height={340}>
            <BarChart data={chartData.rows} margin={{ top: 8, right: 12, left: 0, bottom: 8 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#eee4d3" vertical={false} />
              <XAxis dataKey="period" tick={{ fontSize: 12, fill: "#76728a" }} />
              <YAxis tick={{ fontSize: 12, fill: "#76728a" }} />
              <Tooltip formatter={(v: any) => fmtNum(v) + " lines"} />
              <Legend />
              {chartData.keys.map((kk) => (
                <Bar key={kk} dataKey={kk} stackId="a" fill={DISPO_COLOR[kk] || "#b0894f"} radius={[2, 2, 0, 0]} />
              ))}
            </BarChart>
          </ResponsiveContainer>
        )}
      </div>
    </Head>
  );
}

function Head({ children }: { children: any }) {
  return (
    <>
      <div className="page-head">
        <h1>Summary</h1>
        <p>AP 3-way match health across the book. Disposition counts and dollars reflect analyst
          decisions via the governed audit overlay.</p>
      </div>
      {children}
    </>
  );
}

function Tile({ label, value, pct, sub, cls }: { label: string; value: string; pct?: string; sub?: string; cls: string }) {
  return (
    <div className={`tile ${cls}`}>
      <div className="accent-bar" />
      <div className="label">{label}</div>
      <div className="value">{value}</div>
      {pct && <div className="pct">{pct}</div>}
      {sub && <div className="sub">{sub}</div>}
    </div>
  );
}
