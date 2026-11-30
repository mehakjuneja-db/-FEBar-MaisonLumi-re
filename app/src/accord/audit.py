"""Decision write-back + audit trail (Delta, UC-governed).

Append-only log: every analyst action (single or bulk) writes one row. The *effective* disposition
of a line = its latest audit row's `to_disp`, else the match disposition from gold. That overlay is
centralized in `overlay_cte()` so every page agrees on current state.
"""
from __future__ import annotations

from accord.config import CFG
from accord.db import execute, query

COLS = "(invoice_id, inv_line_no, from_disp, to_disp, reason_code, note, actor, decided_at)"


def ensure_table() -> None:
    """Idempotent create; safe to call on startup."""
    execute(f"""
        CREATE TABLE IF NOT EXISTS {CFG.audit_table} (
          invoice_id  STRING,
          inv_line_no INT,
          from_disp   STRING,
          to_disp     STRING,
          reason_code STRING,
          note        STRING,
          actor       STRING,
          decided_at  TIMESTAMP
        ) COMMENT 'Accord app: append-only analyst decision/audit log.'
    """)


def record(lines: list[dict], to_disp: str, reason_code: str, note: str, actor: str) -> int:
    """lines = [{invoice_id, inv_line_no, from_disp}]. Writes one audit row each, batched."""
    if not lines:
        return 0
    written = 0
    for i in range(0, len(lines), 500):
        batch = lines[i:i + 500]
        values, params = [], {}
        for j, ln in enumerate(batch):
            values.append(
                f"(:iv{j}, :ln{j}, :fd{j}, :td, :rc, :nt, :ac, current_timestamp())"
            )
            params[f"iv{j}"] = str(ln["invoice_id"])
            params[f"ln{j}"] = int(ln["inv_line_no"])
            params[f"fd{j}"] = str(ln.get("from_disp", ""))
        params.update({"td": to_disp, "rc": reason_code, "nt": note or "", "ac": actor or "app"})
        execute(f"INSERT INTO {CFG.audit_table} {COLS} VALUES " + ", ".join(values), params)
        written += len(batch)
    return written


def overlay_cte(alias: str = "g") -> str:
    """SQL fragment: LEFT JOIN latest audit decision, exposing `eff_disp` for row `alias`."""
    return f"""
        LEFT JOIN (
          SELECT invoice_id, inv_line_no, to_disp FROM (
            SELECT invoice_id, inv_line_no, to_disp,
                   ROW_NUMBER() OVER (PARTITION BY invoice_id, inv_line_no
                                      ORDER BY decided_at DESC) rn
            FROM {CFG.audit_table}
          ) WHERE rn = 1
        ) a USING (invoice_id, inv_line_no)
    """


def read_recent(limit: int = 200):
    return query(
        f"SELECT decided_at, actor, invoice_id, inv_line_no, from_disp, to_disp, "
        f"reason_code, note FROM {CFG.audit_table} ORDER BY decided_at DESC LIMIT {int(limit)}"
    )
