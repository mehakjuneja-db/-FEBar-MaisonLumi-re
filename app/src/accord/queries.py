"""Page-level read queries. All disposition logic goes through the audit overlay so every page
reflects analyst decisions (not just the raw match output)."""
from __future__ import annotations

from accord.audit import overlay_cte
from accord.config import CFG
from accord.db import query

# effective disposition expression (analyst decision wins over match disposition)
_EFF = "COALESCE(a.to_disp, g.disposition)"


def kpis():
    return query(f"""
        SELECT count(DISTINCT g.vendor_id)  AS suppliers,
               count(DISTINCT g.invoice_id) AS invoices,
               count(*)                     AS lines
        FROM {CFG.match_result} g
    """)


def disposition_summary():
    return query(f"""
        SELECT {_EFF} AS disposition, count(*) AS lines,
               round(sum(g.amt_at_risk), 2) AS amt_at_risk
        FROM {CFG.match_result} g
        {overlay_cte()}
        GROUP BY {_EFF}
        ORDER BY lines DESC
    """)


def trend(grain: str = "month"):
    expr = {
        "week": "concat(cast(year(g.invoice_date) AS string), '-W', "
                "lpad(cast(weekofyear(g.invoice_date) AS string), 2, '0'))",
        "month": "date_format(g.invoice_date, 'yyyy-MM')",
        "year": "cast(year(g.invoice_date) AS string)",
    }.get(grain, "date_format(g.invoice_date, 'yyyy-MM')")
    return query(f"""
        SELECT {expr} AS period, {_EFF} AS disposition, count(*) AS lines
        FROM {CFG.match_result} g
        {overlay_cte()}
        WHERE g.invoice_date IS NOT NULL
        GROUP BY period, {_EFF}
        ORDER BY period
    """)


def vendors():
    return query(f"SELECT DISTINCT vendor_id, vendor_name FROM {CFG.match_result} ORDER BY vendor_name")


def reasons():
    return query(
        f"SELECT DISTINCT reason_code FROM {CFG.match_result} "
        f"WHERE reason_code IS NOT NULL ORDER BY reason_code"
    )


def reconciliation(vendor_id=None, reason=None, year=None, min_risk=None, search=None, limit=500):
    """HOLD (not-yet-actioned) lines, joined to the batch hold_probability, ranked by $-at-risk × prob."""
    where = [f"{_EFF} = 'HOLD'"]
    params: dict = {}
    if vendor_id:
        where.append("g.vendor_id = :vendor_id"); params["vendor_id"] = vendor_id
    if reason:
        where.append("g.reason_code = :reason"); params["reason"] = reason
    if year:
        where.append("year(g.invoice_date) = :yr"); params["yr"] = int(year)
    if min_risk:
        where.append("g.amt_at_risk >= :minr"); params["minr"] = float(min_risk)
    if search:
        where.append("(g.invoice_no ILIKE :q OR g.product_no ILIKE :q OR g.vendor_name ILIKE :q)")
        params["q"] = f"%{search}%"
    clause = " AND ".join(where)
    return query(f"""
        SELECT g.invoice_id, g.inv_line_no, g.vendor_name, g.invoice_no, g.product_no,
               g.amt_at_risk, g.reason_code, g.price_var_pct,
               COALESCE(s.hold_probability, 0.0) AS hold_probability,
               round(g.amt_at_risk * COALESCE(s.hold_probability, 0.0), 2) AS priority,
               {_EFF} AS disposition
        FROM {CFG.match_result} g
        {overlay_cte()}
        LEFT JOIN {CFG.invoice_scored} s USING (invoice_id, inv_line_no)
        WHERE {clause}
        ORDER BY priority DESC
        LIMIT {int(limit)}
    """, params)


def reconciliation_base(vendor_id=None, reason=None, year=None, min_risk=None, search=None, limit=500):
    """Raw HOLD lines from gold + batch score, WITHOUT the Delta audit overlay. The API route layers
    the Lakebase operational 'already-decided' exclusion on top (Lakebase is the serving source)."""
    where = ["g.disposition = 'HOLD'"]
    params: dict = {}
    if vendor_id:
        where.append("g.vendor_id = :vendor_id"); params["vendor_id"] = vendor_id
    if reason:
        where.append("g.reason_code = :reason"); params["reason"] = reason
    if year:
        where.append("year(g.invoice_date) = :yr"); params["yr"] = int(year)
    if min_risk:
        where.append("g.amt_at_risk >= :minr"); params["minr"] = float(min_risk)
    if search:
        where.append("(g.invoice_no ILIKE :q OR g.product_no ILIKE :q OR g.vendor_name ILIKE :q)")
        params["q"] = f"%{search}%"
    clause = " AND ".join(where)
    return query(f"""
        SELECT g.invoice_id, g.inv_line_no, g.vendor_name, g.invoice_no, g.product_no,
               g.amt_at_risk, g.reason_code, g.price_var_pct,
               COALESCE(s.hold_probability, 0.0) AS hold_probability,
               round(g.amt_at_risk * COALESCE(s.hold_probability, 0.0), 2) AS priority,
               g.disposition AS disposition
        FROM {CFG.match_result} g
        LEFT JOIN {CFG.invoice_scored} s USING (invoice_id, inv_line_no)
        WHERE {clause}
        ORDER BY priority DESC
        LIMIT {int(limit)}
    """, params)


def exceptions_by(dim: str):
    """dim in {'reason_code','vendor_name'} — grouped HOLD/REJECTED counts + $."""
    col = "reason_code" if dim == "reason_code" else "vendor_name"
    return query(f"""
        SELECT g.{col} AS grp, {_EFF} AS disposition, count(*) AS lines,
               round(sum(g.amt_at_risk), 2) AS amt_at_risk
        FROM {CFG.match_result} g
        {overlay_cte()}
        WHERE {_EFF} IN ('HOLD', 'REJECTED')
        GROUP BY g.{col}, {_EFF}
        ORDER BY amt_at_risk DESC
    """)


def line(invoice_id: str, inv_line_no: int):
    df = query(f"""
        SELECT g.*, {_EFF} AS eff_disp, v.payment_terms, v.email AS vendor_email,
               COALESCE(s.hold_probability, 0.0) AS hold_probability
        FROM {CFG.match_result} g
        {overlay_cte()}
        LEFT JOIN {CFG.vendor_master} v ON g.vendor_id = v.vendor_id
        LEFT JOIN {CFG.invoice_scored} s USING (invoice_id, inv_line_no)
        WHERE g.invoice_id = :iv AND g.inv_line_no = :ln
    """, {"iv": invoice_id, "ln": int(inv_line_no)})
    return df.iloc[0].to_dict() if not df.empty else None


def vendor_exc_rate(vendor_id: str) -> float:
    df = query(f"""
        SELECT avg(CASE WHEN disposition = 'HOLD' THEN 1.0 ELSE 0.0 END) AS rate
        FROM {CFG.match_result} WHERE vendor_id = :v
    """, {"v": vendor_id})
    try:
        return float(df.iloc[0]["rate"]) if not df.empty else 0.0
    except (TypeError, ValueError):
        return 0.0
