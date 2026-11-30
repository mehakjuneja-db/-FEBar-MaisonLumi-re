import { useEffect, useState } from "react";
import {
  LayoutDashboard, ClipboardCheck, AlertTriangle, FileSearch, Sparkles, History,
} from "lucide-react";
import { ToastProvider } from "./components/Toast";
import ChatDrawer from "./components/ChatDrawer";
import { api, AppConfig } from "./api";
import Summary from "./pages/Summary";
import Reconciliation from "./pages/Reconciliation";
import Exceptions from "./pages/Exceptions";
import LineDetail from "./pages/LineDetail";
import AskAccord from "./pages/AskAccord";
import AuditTrail from "./pages/AuditTrail";

export type PageKey =
  | "summary" | "reconciliation" | "exceptions" | "line" | "ask" | "audit";

export interface LineTarget { invoice_id: string; inv_line_no: number; }

const NAV: { key: PageKey; label: string; icon: any }[] = [
  { key: "summary", label: "Summary", icon: LayoutDashboard },
  { key: "reconciliation", label: "Reconciliation", icon: ClipboardCheck },
  { key: "exceptions", label: "Exceptions", icon: AlertTriangle },
  { key: "line", label: "Line detail", icon: FileSearch },
  { key: "ask", label: "Ask Accord", icon: Sparkles },
  { key: "audit", label: "Audit trail", icon: History },
];

export default function App() {
  const [page, setPage] = useState<PageKey>("summary");
  const [lineTarget, setLineTarget] = useState<LineTarget | null>(null);
  const [cfg, setCfg] = useState<AppConfig | null>(null);

  useEffect(() => {
    api.config().then(setCfg).catch(() => {});
  }, []);

  const openLine = (t: LineTarget) => {
    setLineTarget(t);
    setPage("line");
  };

  return (
    <ToastProvider>
      <div className="app">
        <aside className="sidebar">
          <div>
            <div className="brand">
              <span className="brand-mark">Accord<span className="dot">.</span></span>
            </div>
            <div className="brand-sub">AP 3-Way Match · Maison Lumière</div>
          </div>
          <nav className="nav">
            {NAV.map(({ key, label, icon: Icon }) => (
              <button
                key={key}
                className={page === key ? "active" : ""}
                onClick={() => setPage(key)}
              >
                <Icon size={17} />
                {label}
              </button>
            ))}
          </nav>
          <div className="sidebar-foot">
            {cfg?.lakebase?.online && (
              <div className="lakebase-badge" title={`Lakebase Postgres · ${cfg.lakebase.rows ?? "?"} decisions synced`}>
                <span className="dot-live" /> Operational store: Lakebase
              </div>
            )}
            Human-in-the-loop: AI recommends &amp; explains; the analyst decides. Every decision is
            written to a governed, append-only audit log and served from the Lakebase operational layer.
          </div>
        </aside>

        <main className="content">
          {page === "summary" && <Summary />}
          {page === "reconciliation" && <Reconciliation openLine={openLine} reasonCodes={cfg?.reason_codes || []} />}
          {page === "exceptions" && <Exceptions />}
          {page === "line" && <LineDetail target={lineTarget} reasonCodes={cfg?.reason_codes || []} />}
          {page === "ask" && <AskAccord genieUrl={cfg?.genie_space_url} />}
          {page === "audit" && <AuditTrail />}
        </main>

        <ChatDrawer genieUrl={cfg?.genie_space_url} />
      </div>
    </ToastProvider>
  );
}
