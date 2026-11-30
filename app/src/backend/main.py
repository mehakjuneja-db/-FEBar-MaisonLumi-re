"""Accord — AP Invoice Reconciliation Workbench · FastAPI backend.

Serves the built React SPA (static `dist` copied to ../static) at `/` and exposes `/api/*` JSON
routes that reuse the verified framework-agnostic `accord` package (queries / serving / audit).
Inside a Databricks App, `WorkspaceClient()` (inside accord.*) auto-authenticates as the app's
service principal — no tokens in code. Human-in-the-loop: the API never auto-approves; every
decision is an explicit analyst write to the append-only audit log.
"""
from __future__ import annotations

import datetime
import math
import os
from pathlib import Path
from typing import Any, Optional

import numpy as np
import pandas as pd
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from accord import audit, lakebase, queries as q, serving
from accord.config import CFG

# REASON_CODES is defined in accord.ui alongside Streamlit helpers — import just the constant
# without dragging in streamlit (which isn't installed in this runtime).
REASON_CODES = [
    "PRICE_VAR", "QTY_VAR", "NO_RECEIPT", "NO_PO", "DUP_INVOICE",
    "VENDOR_MISMATCH", "UOM_MISMATCH", "OTHER",
]

app = FastAPI(title="Accord — AP Invoice Reconciliation Workbench", docs_url=None, redoc_url=None)

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"


# --------------------------------------------------------------------------------------
# JSON helpers — pandas/numpy → plain JSON (NaN → null, numpy scalars → python, dates → str)
# --------------------------------------------------------------------------------------
def _jsonable(v: Any) -> Any:
    if v is None:
        return None
    if isinstance(v, float):
        return None if math.isnan(v) else v
    if isinstance(v, np.integer):
        return int(v)
    if isinstance(v, np.floating):
        f = float(v)
        return None if math.isnan(f) else f
    if isinstance(v, np.bool_):
        return bool(v)
    if isinstance(v, (pd.Timestamp, datetime.date, datetime.datetime)):
        return str(v)
    try:
        if pd.isna(v):
            return None
    except (TypeError, ValueError):
        pass
    return v


def _records(df: pd.DataFrame) -> list[dict]:
    if df is None or df.empty:
        return []
    return [{k: _jsonable(val) for k, val in row.items()} for row in df.to_dict("records")]


def _actor(request: Request) -> str:
    """Audit 'who' — the Databricks Apps proxy forwards the signed-in user's email in headers."""
    h = request.headers
    return h.get("x-forwarded-email") or h.get("x-forwarded-user") or "app"


def _err(e: Exception, status: int = 502) -> JSONResponse:
    return JSONResponse(status_code=status, content={"error": str(e)[:300]})


# --------------------------------------------------------------------------------------
# Lifecycle
# --------------------------------------------------------------------------------------
@app.on_event("startup")
def _startup() -> None:
    # Idempotent; wrapped so a cold warehouse can't block boot.
    try:
        audit.ensure_table()
    except Exception as e:  # noqa: BLE001
        print(f"[accord] audit.ensure_table() deferred: {e}")


# --------------------------------------------------------------------------------------
# Meta
# --------------------------------------------------------------------------------------
@app.get("/api/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/config")
def config() -> dict:
    lb = lakebase.ping()
    return {
        "reason_codes": REASON_CODES,
        "genie_space_url": f"{CFG.host}/genie/rooms/{CFG.genie_space_id}",
        "catalog": CFG.catalog,
        "endpoint": CFG.endpoint,
        "lakebase": lb,
        "decision_store": "lakebase" if lb.get("online") else "delta",
    }


# --------------------------------------------------------------------------------------
# Summary
# --------------------------------------------------------------------------------------
@app.get("/api/summary")
def summary() -> Any:
    try:
        kpi = q.kpis()
        disp = q.disposition_summary()
        kpi_row = kpi.iloc[0].to_dict() if not kpi.empty else {}
        return {
            "kpis": {k: _jsonable(v) for k, v in kpi_row.items()},
            "dispositions": _records(disp),
        }
    except Exception as e:  # noqa: BLE001
        return _err(e)


@app.get("/api/trend")
def trend(grain: str = "month") -> Any:
    if grain not in ("week", "month", "year"):
        grain = "month"
    try:
        return {"grain": grain, "rows": _records(q.trend(grain))}
    except Exception as e:  # noqa: BLE001
        return _err(e)


# --------------------------------------------------------------------------------------
# Filters
# --------------------------------------------------------------------------------------
@app.get("/api/vendors")
def vendors() -> Any:
    try:
        return _records(q.vendors())
    except Exception as e:  # noqa: BLE001
        return _err(e)


@app.get("/api/reasons")
def reasons() -> Any:
    try:
        df = q.reasons()
        return df["reason_code"].tolist() if not df.empty else []
    except Exception as e:  # noqa: BLE001
        return _err(e)


# --------------------------------------------------------------------------------------
# Reconciliation (core workflow)
# --------------------------------------------------------------------------------------
@app.get("/api/reconciliation")
def reconciliation(
    vendor_id: Optional[str] = None,
    reason: Optional[str] = None,
    min_risk: Optional[float] = None,
    search: Optional[str] = None,
    limit: int = 500,
) -> Any:
    try:
        # Operational path: raw HOLD lines from gold (Delta) with the "already-decided" exclusion
        # served from the Lakebase operational copy. Falls back to the Delta audit overlay if
        # Lakebase is unavailable.
        decisions = lakebase.effective_dispositions()
        if decisions is not None:
            # Fetch the full ranked HOLD set, then exclude lines already actioned in the Lakebase
            # operational store, then take the top N. (Excluding before LIMIT is essential — the
            # highest-$ lines may already be decided.)
            df = q.reconciliation_base(
                vendor_id=vendor_id or None, reason=reason or None,
                min_risk=min_risk or None, search=search or None, limit=max(limit, 20000),
            )
            if not df.empty:
                actioned = {k for k, v in decisions.items() if v in ("APPROVED", "REJECTED")}
                keep = [(str(r.invoice_id), int(r.inv_line_no)) not in actioned
                        for r in df.itertuples()]
                df = df[keep].head(limit)
            source = "lakebase"
        else:
            df = q.reconciliation(
                vendor_id=vendor_id or None, reason=reason or None,
                min_risk=min_risk or None, search=search or None, limit=limit,
            )
            source = "delta"
        total_risk = float(df["amt_at_risk"].sum()) if not df.empty else 0.0
        return {"rows": _records(df), "count": int(len(df)), "total_risk": total_risk, "source": source}
    except Exception as e:  # noqa: BLE001
        return _err(e)


# --------------------------------------------------------------------------------------
# Exceptions
# --------------------------------------------------------------------------------------
def _collapse(df: pd.DataFrame, top: Optional[int] = None) -> list[dict]:
    """Collapse HOLD/REJECTED rows per group → {grp, lines, amt_at_risk}, sorted by $ desc."""
    if df.empty:
        return []
    agg = (
        df.groupby("grp", as_index=False)
        .agg(lines=("lines", "sum"), amt_at_risk=("amt_at_risk", "sum"))
        .sort_values("amt_at_risk", ascending=False)
    )
    if top:
        agg = agg.head(top)
    return _records(agg)


@app.get("/api/exceptions")
def exceptions() -> Any:
    try:
        return {
            "by_reason": _collapse(q.exceptions_by("reason_code")),
            "by_vendor": _collapse(q.exceptions_by("vendor_name"), top=15),
        }
    except Exception as e:  # noqa: BLE001
        return _err(e)


# --------------------------------------------------------------------------------------
# Line detail (3-way compare + live AI recommendation + root cause)
# --------------------------------------------------------------------------------------
def _root_cause(row: dict) -> str:
    """Plain-language root cause from reason_code + actual field deltas (ported from the
    Streamlit line_detail view)."""
    def money(v):
        try:
            return f"${float(v):,.0f}"
        except (TypeError, ValueError):
            return "$0"

    rc = row.get("reason_code") or "OTHER"
    if rc == "PRICE_VAR":
        pv = float(row.get("price_var_pct") or 0)
        return (f"Invoiced unit price {money(row.get('inv_unit_price'))} is {pv * 100:.1f}% above the "
                f"PO price {money(row.get('po_unit_price'))} (tolerance 2%). Recommend hold for price variance.")
    if rc == "QTY_VAR":
        return (f"Billed qty {row.get('qty_billed')} does not match received qty "
                f"{row.get('qty_received')} / ordered {row.get('qty_ordered')}. Recommend hold for quantity variance.")
    if rc == "NO_RECEIPT":
        return "No goods receipt found for this invoice line — cannot confirm delivery. Hold pending receipt."
    if rc == "NO_PO":
        return "No purchase order found for this invoice line — unauthorized / off-contract spend. Hold."
    if rc == "DUP_INVOICE":
        return f"This line appears {row.get('dup_count')}× (possible duplicate invoice). Hold to prevent double payment."
    if rc == "VENDOR_MISMATCH":
        return (f"Invoice remit-to '{row.get('inv_remit_to')}' differs from vendor master "
                f"'{row.get('vendor_remit_to')}' — possible fraud / wrong payee. Hold.")
    if rc == "UOM_MISMATCH":
        return f"Invoice UOM '{row.get('inv_uom')}' differs from PO UOM '{row.get('po_uom')}'. Hold to reconcile units."
    return "Discrepancy detected against the 3-way match rules. Review before approving."


@app.get("/api/line")
def line(invoice_id: str, inv_line_no: int) -> Any:
    try:
        row = q.line(invoice_id, int(inv_line_no))
        if not row:
            return JSONResponse(status_code=404, content={"error": "No matching line found."})

        price_ok = abs(float(row.get("price_var_pct") or 0)) <= 0.02
        qty_ok = int(row.get("qty_var") or 0) == 0
        uom_ok = str(row.get("inv_uom")) == str(row.get("po_uom"))
        remit_ok = str(row.get("inv_remit_to")) == str(row.get("vendor_remit_to"))
        compare = [
            {"field": "product_no", "po": row.get("product_no"), "gr": row.get("product_no"),
             "invoice": row.get("product_no"), "match": True},
            {"field": "qty", "po": row.get("qty_ordered"), "gr": row.get("qty_received"),
             "invoice": row.get("qty_billed"), "match": qty_ok},
            {"field": "unit_price", "po": row.get("po_unit_price"), "gr": None,
             "invoice": row.get("inv_unit_price"), "match": price_ok},
            {"field": "uom", "po": row.get("po_uom"), "gr": row.get("po_uom"),
             "invoice": row.get("inv_uom"), "match": uom_ok},
            {"field": "remit_to", "po": row.get("vendor_remit_to"), "gr": None,
             "invoice": row.get("inv_remit_to"), "match": remit_ok},
            {"field": "date", "po": row.get("po_date"), "gr": row.get("receipt_date"),
             "invoice": row.get("invoice_date"), "match": None},
        ]

        # AI panel: live serving call → fall back to batch hold_probability if the endpoint errors.
        conf = float(row.get("hold_probability") or 0)
        try:
            exc_rate = q.vendor_exc_rate(row["vendor_id"])
            feats = serving.build_features(row, exc_rate)
            res = serving.score(feats)
        except Exception as se:  # noqa: BLE001
            res = {"ok": False, "error": str(se)}
        if res.get("ok"):
            ai = {"source": "live", "recommendation": "HOLD" if res["hold"] else "APPROVE",
                  "hold_probability": conf, "error": None}
        else:
            ai = {"source": "batch", "recommendation": "HOLD" if conf >= 0.35 else "APPROVE",
                  "hold_probability": conf, "error": str(res.get("error", ""))[:120]}

        return {
            "row": {k: _jsonable(v) for k, v in row.items()},
            "compare": [{k: _jsonable(v) for k, v in c.items()} for c in compare],
            "ai": ai,
            "root_cause": _root_cause(row),
        }
    except Exception as e:  # noqa: BLE001
        return _err(e)


# --------------------------------------------------------------------------------------
# Decisions (single + bulk) → audit write-back. NEVER auto-approve; always analyst-initiated.
# --------------------------------------------------------------------------------------
class DecisionLine(BaseModel):
    invoice_id: str
    inv_line_no: int
    from_disp: str = "HOLD"


class DecisionRequest(BaseModel):
    lines: list[DecisionLine]
    to_disp: str  # APPROVED | REJECTED
    reason_code: str
    note: str = ""


@app.post("/api/decisions")
def decisions(req: DecisionRequest, request: Request) -> Any:
    if req.to_disp not in ("APPROVED", "REJECTED"):
        return JSONResponse(status_code=400, content={"error": "to_disp must be APPROVED or REJECTED"})
    if not req.lines:
        return JSONResponse(status_code=400, content={"error": "No lines selected."})
    if not req.reason_code:
        return JSONResponse(status_code=400, content={"error": "reason_code is required."})
    try:
        lines = [{"invoice_id": l.invoice_id, "inv_line_no": int(l.inv_line_no),
                  "from_disp": l.from_disp} for l in req.lines]
        n = audit.record(lines, req.to_disp, req.reason_code, req.note, _actor(request))
        return {"written": n, "to_disp": req.to_disp, "actor": _actor(request)}
    except Exception as e:  # noqa: BLE001
        return _err(e)


# --------------------------------------------------------------------------------------
# Ask Accord (Genie)
# --------------------------------------------------------------------------------------
class AskRequest(BaseModel):
    question: str


@app.post("/api/ask")
def ask(req: AskRequest) -> Any:
    space_url = f"{CFG.host}/genie/rooms/{CFG.genie_space_id}"
    if not req.question.strip():
        return JSONResponse(status_code=400, content={"error": "Empty question.", "space_url": space_url})
    try:
        from databricks.sdk import WorkspaceClient
        w = WorkspaceClient()
        msg = w.genie.start_conversation_and_wait(CFG.genie_space_id, req.question)
        conv_id = getattr(msg, "conversation_id", None)
        content = getattr(msg, "content", None) or ""
        table = None
        sql_text = None
        for att in (getattr(msg, "attachments", None) or []):
            ta = getattr(att, "text", None)
            if ta and getattr(ta, "content", None):
                content = (content + "\n\n" + ta.content).strip() if content else ta.content
            qa = getattr(att, "query", None)
            if qa:
                if getattr(qa, "description", None) and not content:
                    content = qa.description
                sql_text = getattr(qa, "query", None)
                try:
                    res = w.genie.get_message_attachment_query_result(
                        CFG.genie_space_id, conv_id, msg.id, att.attachment_id)
                    sr = res.statement_response
                    cols = [c.name for c in sr.manifest.schema.columns]
                    data = sr.result.data_array or []
                    table = {"columns": cols, "rows": data}
                except Exception as qe:  # noqa: BLE001
                    sql_text = (sql_text or "") + f"\n-- result fetch unavailable: {str(qe)[:80]}"
        return {"content": content, "table": table, "sql": sql_text, "space_url": space_url, "error": None}
    except Exception as e:  # noqa: BLE001
        return {"content": None, "table": None, "sql": None, "space_url": space_url,
                "error": str(e)[:250]}


# --------------------------------------------------------------------------------------
# Audit trail
# --------------------------------------------------------------------------------------
@app.get("/api/audit")
def audit_trail(limit: int = 500) -> Any:
    try:
        # Read the operational decision log from the Lakebase synced copy (low-latency);
        # fall back to the governed Delta table if Lakebase is unavailable.
        rows = lakebase.recent_decisions(limit)
        if rows is not None:
            return [{k: _jsonable(v) for k, v in r.items()} for r in rows]
        return _records(audit.read_recent(limit))
    except Exception as e:  # noqa: BLE001
        return _err(e)


# --------------------------------------------------------------------------------------
# Static SPA (mounted last so /api/* wins). Build output lives in ../static.
# --------------------------------------------------------------------------------------
if (STATIC_DIR / "assets").exists():
    app.mount("/assets", StaticFiles(directory=str(STATIC_DIR / "assets")), name="assets")


@app.get("/")
def index() -> Any:
    idx = STATIC_DIR / "index.html"
    if idx.exists():
        return FileResponse(str(idx))
    return JSONResponse(status_code=200, content={"status": "backend up — frontend not built"})


@app.get("/{full_path:path}")
def spa(full_path: str) -> Any:
    if full_path.startswith("api/"):
        return JSONResponse(status_code=404, content={"error": "Not found"})
    candidate = STATIC_DIR / full_path
    if candidate.is_file():
        return FileResponse(str(candidate))
    idx = STATIC_DIR / "index.html"
    if idx.exists():
        return FileResponse(str(idx))
    return JSONResponse(status_code=404, content={"error": "Not found"})
