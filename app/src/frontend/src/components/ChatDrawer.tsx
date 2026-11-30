import { useEffect, useRef, useState } from "react";
import { Sparkles, X, Send, ExternalLink } from "lucide-react";
import { api, AskResp } from "../api";

// Global "Ask Accord" chat — a floating button + slide-over available on every page.
// Reuses the Genie-backed /api/ask endpoint; each turn is an independent Genie conversation.
interface Msg { role: "user" | "assistant"; text?: string; resp?: AskResp; }

const EXAMPLES = [
  "How many lines are on hold and what's the total at risk?",
  "Top 5 suppliers by dollars at risk",
  "Which reason code drives the most holds?",
];

export default function ChatDrawer({ genieUrl }: { genieUrl?: string }) {
  const [open, setOpen] = useState(false);
  const [q, setQ] = useState("");
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [loading, setLoading] = useState(false);
  const bodyRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bodyRef.current?.scrollTo({ top: bodyRef.current.scrollHeight, behavior: "smooth" });
  }, [msgs, loading, open]);

  const ask = async (question?: string) => {
    const query = (question ?? q).trim();
    if (!query || loading) return;
    setMsgs((m) => [...m, { role: "user", text: query }]);
    setQ(""); setLoading(true);
    try {
      const r = await api.ask(query);
      setMsgs((m) => [...m, { role: "assistant", resp: r }]);
    } catch (e: any) {
      setMsgs((m) => [...m, {
        role: "assistant",
        resp: { content: null, table: null, sql: null, space_url: genieUrl || "#", error: e.message },
      }]);
    } finally { setLoading(false); }
  };

  if (!open) {
    return (
      <button className="chat-fab" onClick={() => setOpen(true)} aria-label="Ask Accord">
        <Sparkles size={18} /> Ask Accord
      </button>
    );
  }

  return (
    <div className="chat-drawer" role="dialog" aria-label="Ask Accord">
      <div className="chat-head">
        <div className="chat-title"><Sparkles size={16} /> Ask Accord</div>
        <button className="chat-x" onClick={() => setOpen(false)} aria-label="Close"><X size={18} /></button>
      </div>

      <div className="chat-body" ref={bodyRef}>
        {msgs.length === 0 && (
          <div className="chat-intro">
            <p>Ask about holds, dollars at risk, suppliers, or reason codes — answered over the
              governed 3-way-match tables by Genie.</p>
            <div className="chat-chips">
              {EXAMPLES.map((e) => <button key={e} onClick={() => ask(e)}>{e}</button>)}
            </div>
          </div>
        )}

        {msgs.map((m, i) => (
          <div key={i} className={`chat-msg ${m.role}`}>
            {m.role === "user" ? (
              <div className="chat-bubble user">{m.text}</div>
            ) : (
              <div className="chat-bubble assistant">
                {m.resp?.error ? (
                  <div className="chat-err">
                    <b>Genie unavailable.</b> {m.resp.error}
                    {genieUrl && (
                      <a href={genieUrl} target="_blank" rel="noreferrer">
                        <ExternalLink size={12} /> Open Genie
                      </a>
                    )}
                  </div>
                ) : (
                  <>
                    {m.resp?.content && <div className="chat-text">{m.resp.content}</div>}
                    {m.resp?.sql && <pre className="sql-block">{m.resp.sql}</pre>}
                    {m.resp?.table && m.resp.table.rows.length > 0 && (
                      <div className="grid-wrap" style={{ marginTop: 8 }}>
                        <table className="grid">
                          <thead><tr>{m.resp.table.columns.map((c) => <th key={c}>{c}</th>)}</tr></thead>
                          <tbody>
                            {m.resp.table.rows.map((r, ri) => (
                              <tr key={ri}>{r.map((cell, ci) => <td key={ci}>{String(cell ?? "—")}</td>)}</tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    )}
                    {!m.resp?.content && !m.resp?.table && <div className="muted">No answer returned.</div>}
                  </>
                )}
              </div>
            )}
          </div>
        ))}

        {loading && (
          <div className="chat-msg assistant">
            <div className="chat-bubble assistant"><span className="spinner" /> Asking…</div>
          </div>
        )}
      </div>

      <div className="chat-input">
        <input value={q} onChange={(e) => setQ(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && ask()}
          placeholder="Ask a question…" autoFocus />
        <button className="btn btn-primary" onClick={() => ask()} disabled={loading || !q.trim()}>
          <Send size={15} />
        </button>
      </div>
      <div className="chat-foot">Genie over governed tables · the standalone space is what satisfies the FE Bar gate</div>
    </div>
  );
}
