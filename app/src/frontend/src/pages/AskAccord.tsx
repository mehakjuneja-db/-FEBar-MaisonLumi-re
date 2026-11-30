import { useState } from "react";
import { Sparkles, ExternalLink, Send } from "lucide-react";
import { api, AskResp } from "../api";

const EXAMPLES = [
  "How many lines are on hold and what's the total at risk?",
  "Top 5 suppliers by dollars at risk",
  "How many price-variance holds are there?",
];

export default function AskAccord({ genieUrl }: { genieUrl?: string }) {
  const [q, setQ] = useState("");
  const [resp, setResp] = useState<AskResp | null>(null);
  const [loading, setLoading] = useState(false);

  const url = genieUrl || resp?.space_url || "#";

  const ask = async (question?: string) => {
    const query = (question ?? q).trim();
    if (!query) return;
    setQ(query);
    setLoading(true); setResp(null);
    try {
      const r = await api.ask(query);
      setResp(r);
    } catch (e: any) {
      setResp({ content: null, table: null, sql: null, space_url: url, error: e.message });
    } finally { setLoading(false); }
  };

  return (
    <>
      <div className="page-head">
        <h1>Ask Accord</h1>
        <p>Natural-language Q&amp;A over the governed 3-way-match tables, powered by the Accord Genie
          space. Ask about holds, dollars at risk, suppliers, or reason codes.</p>
      </div>

      <div style={{ marginBottom: 12 }}>
        <a className="btn btn-ghost" href={url} target="_blank" rel="noreferrer">
          <ExternalLink size={15} /> Open full Genie space
        </a>
      </div>

      <div className="ask-examples">
        {EXAMPLES.map((e) => (
          <button key={e} className="ask-chip" onClick={() => ask(e)}>{e}</button>
        ))}
      </div>

      <div className="ask-box">
        <input value={q} onChange={(e) => setQ(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && ask()}
          placeholder="Ask a question about the 3-way match data…" />
        <button className="btn btn-primary" onClick={() => ask()} disabled={loading || !q.trim()}>
          <Send size={15} /> Ask
        </button>
      </div>

      {loading && <div className="loading"><span className="spinner" /> Asking Accord…</div>}

      {resp && !loading && (
        <div className="card card-pad">
          {resp.error ? (
            <>
              <div className="errorbox" style={{ textAlign: "left" }}>
                <b>Genie call unavailable.</b> {resp.error}
              </div>
              <p className="caption">The app service principal may lack CAN RUN on the Genie space.
                Use “Open full Genie space” above to ask directly.</p>
            </>
          ) : (
            <div className="ask-answer">
              {resp.content && <div style={{ whiteSpace: "pre-wrap" }}>{resp.content}</div>}
              {resp.sql && <pre className="sql-block">{resp.sql}</pre>}
              {resp.table && resp.table.rows.length > 0 && (
                <div className="grid-wrap" style={{ marginTop: 12 }}>
                  <table className="grid">
                    <thead>
                      <tr>{resp.table.columns.map((c) => <th key={c}>{c}</th>)}</tr>
                    </thead>
                    <tbody>
                      {resp.table.rows.map((r, i) => (
                        <tr key={i}>{r.map((cell, j) => <td key={j}>{String(cell ?? "—")}</td>)}</tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
              {!resp.content && !resp.table && <div className="muted">No answer returned.</div>}
            </div>
          )}
        </div>
      )}

      <p className="caption" style={{ marginTop: 16 }}>
        <Sparkles size={12} style={{ verticalAlign: -2 }} /> Note: this in-app embed is a convenience
        surface. The standalone Genie space — not this embed — is what satisfies the FE Bar Genie gate.
      </p>
    </>
  );
}
