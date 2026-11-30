"""Lakebase (Postgres) operational read layer.

The analyst decisions written to the governed Delta table `app.decisions_audit` are continuously
synced into Lakebase Postgres (`app.decisions_synced`, keyed by invoice_id+inv_line_no with
decided_at as the timeseries key → one row = the *latest* decision per line). The app reads this
low-latency operational copy from Lakebase for the reconciliation queue and the audit trail, instead
of only hitting Delta — that's the OLTP serving layer of the raw→pipeline→model→Genie→app journey.

Connection uses the Databricks Apps "Pattern 4": the `postgres` app resource injects PGHOST/PGUSER/…
and LAKEBASE_ENDPOINT; the app's service principal mints a short-lived OAuth token via the SDK.
Everything is wrapped so a cold/absent Lakebase degrades gracefully to the Delta path (callers treat
a None/empty return as "fall back to Delta").
"""
from __future__ import annotations

import os
import time
from typing import Optional

PG_SCHEMA = os.environ.get("LAKEBASE_SCHEMA", "app")
PG_TABLE = os.environ.get("LAKEBASE_DECISIONS_TABLE", "decisions_synced")

_token: dict = {"value": None, "ts": 0.0}
_TOKEN_TTL = 2400  # refresh ~every 40 min (tokens live 1h)


def enabled() -> bool:
    """True when the Lakebase app resource is wired (env injected at deploy time)."""
    return bool(os.environ.get("PGHOST") and os.environ.get("LAKEBASE_ENDPOINT"))


def _fresh_token() -> str:
    now = time.time()
    if _token["value"] and (now - _token["ts"]) < _TOKEN_TTL:
        return _token["value"]
    from databricks.sdk import WorkspaceClient
    tok = WorkspaceClient().postgres.generate_database_credential(
        endpoint=os.environ["LAKEBASE_ENDPOINT"]
    ).token
    _token.update(value=tok, ts=now)
    return tok


def _connect():
    import psycopg
    return psycopg.connect(
        host=os.environ["PGHOST"],
        port=int(os.environ.get("PGPORT", "5432")),
        dbname=os.environ.get("PGDATABASE", "databricks_postgres"),
        user=os.environ["PGUSER"],
        password=_fresh_token(),
        sslmode=os.environ.get("PGSSLMODE", "require"),
        connect_timeout=10,
    )


def effective_dispositions() -> Optional[dict]:
    """{(invoice_id, inv_line_no): to_disp} — latest analyst decision per line, from Lakebase.

    Returns None if Lakebase is unavailable so callers fall back to the Delta overlay.
    """
    if not enabled():
        return None
    try:
        with _connect() as c, c.cursor() as cur:
            cur.execute(f'SELECT invoice_id, inv_line_no, to_disp FROM "{PG_SCHEMA}"."{PG_TABLE}"')
            return {(r[0], int(r[1])): r[2] for r in cur.fetchall()}
    except Exception as e:  # noqa: BLE001
        print(f"[accord] lakebase effective_dispositions fallback: {e}")
        return None


def recent_decisions(limit: int = 500) -> Optional[list[dict]]:
    """Recent decisions for the Audit trail, read from the Lakebase operational copy."""
    if not enabled():
        return None
    try:
        with _connect() as c, c.cursor() as cur:
            cur.execute(
                f'SELECT decided_at, actor, invoice_id, inv_line_no, from_disp, to_disp, '
                f'reason_code, note FROM "{PG_SCHEMA}"."{PG_TABLE}" '
                f'ORDER BY decided_at DESC LIMIT %s',
                (int(limit),),
            )
            cols = [d[0] for d in cur.description]
            return [dict(zip(cols, row)) for row in cur.fetchall()]
    except Exception as e:  # noqa: BLE001
        print(f"[accord] lakebase recent_decisions fallback: {e}")
        return None


def ping() -> dict:
    """Health probe for /api/config — reports whether the app is actually reading Lakebase."""
    if not enabled():
        return {"enabled": False, "online": False}
    try:
        with _connect() as c, c.cursor() as cur:
            cur.execute(f'SELECT count(*) FROM "{PG_SCHEMA}"."{PG_TABLE}"')
            return {"enabled": True, "online": True, "rows": int(cur.fetchone()[0])}
    except Exception as e:  # noqa: BLE001
        return {"enabled": True, "online": False, "error": str(e)[:120]}
