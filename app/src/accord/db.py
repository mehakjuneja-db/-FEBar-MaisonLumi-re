"""Data access via the Statement Execution API over the configured SQL warehouse.

Inside a Databricks App, `WorkspaceClient()` authenticates automatically as the app's service
principal — no tokens in code. Reads return a pandas DataFrame (best-effort numeric coercion so
tiles/ranking can do math). Parameterized queries use named markers (`:name`) to avoid injection.
"""
from __future__ import annotations

import pandas as pd
from databricks.sdk import WorkspaceClient
from databricks.sdk.service.sql import StatementParameterListItem, StatementState

from accord.config import CFG

_w = WorkspaceClient()


def _params(params: dict | None):
    if not params:
        return None
    out = []
    for k, v in params.items():
        if isinstance(v, bool):
            out.append(StatementParameterListItem(name=k, value=str(v).lower(), type="BOOLEAN"))
        elif isinstance(v, int):
            out.append(StatementParameterListItem(name=k, value=str(v), type="BIGINT"))
        elif isinstance(v, float):
            out.append(StatementParameterListItem(name=k, value=str(v), type="DOUBLE"))
        else:
            out.append(StatementParameterListItem(name=k, value=str(v), type="STRING"))
    return out


def _collect_rows(stmt):
    """Walk result chunks into a single list-of-lists."""
    rows: list = []
    res = stmt.result
    while res is not None:
        if res.data_array:
            rows.extend(res.data_array)
        nxt = res.next_chunk_index
        if nxt is None:
            break
        res = _w.statement_execution.get_statement_result_chunk_n(stmt.statement_id, nxt)
    return rows


def query(sql: str, params: dict | None = None) -> pd.DataFrame:
    stmt = _w.statement_execution.execute_statement(
        warehouse_id=CFG.warehouse_id,
        statement=sql,
        catalog=CFG.catalog,
        parameters=_params(params),
        wait_timeout="50s",
    )
    # finish any async tail
    while stmt.status and stmt.status.state in (StatementState.PENDING, StatementState.RUNNING):
        stmt = _w.statement_execution.get_statement(stmt.statement_id)
    if not stmt.status or stmt.status.state != StatementState.SUCCEEDED:
        msg = stmt.status.error.message if (stmt.status and stmt.status.error) else "unknown error"
        raise RuntimeError(f"Query failed: {msg}")

    cols = [c.name for c in stmt.manifest.schema.columns] if stmt.manifest else []
    data = _collect_rows(stmt)
    df = pd.DataFrame(data, columns=cols)
    for c in df.columns:
        coerced = pd.to_numeric(df[c], errors="coerce")
        if coerced.notna().any() and coerced.notna().sum() >= df[c].notna().sum():
            df[c] = coerced
    return df


def execute(sql: str, params: dict | None = None) -> None:
    """Run a write statement (INSERT/CREATE) and wait for completion."""
    stmt = _w.statement_execution.execute_statement(
        warehouse_id=CFG.warehouse_id,
        statement=sql,
        catalog=CFG.catalog,
        parameters=_params(params),
        wait_timeout="50s",
    )
    while stmt.status and stmt.status.state in (StatementState.PENDING, StatementState.RUNNING):
        stmt = _w.statement_execution.get_statement(stmt.statement_id)
    if not stmt.status or stmt.status.state != StatementState.SUCCEEDED:
        msg = stmt.status.error.message if (stmt.status and stmt.status.error) else "unknown error"
        raise RuntimeError(f"Write failed: {msg}")
