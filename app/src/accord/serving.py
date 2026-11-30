"""Model Serving client → `accord-holdrecommender`.

Builds the exact 12-feature payload the GBT model was trained on and returns a resilient result
so a live demo degrades gracefully (fall back to the batch score if the endpoint is cold/unavailable).
"""
from __future__ import annotations

from databricks.sdk import WorkspaceClient

from accord.config import CFG

_w = WorkspaceClient()

# must match ml/src/train_holdrecommender.py FEATURES order
FEATURES = [
    "price_var_pct", "qty_var", "qty_ordered_var", "receipt_lag_days", "days_since_po",
    "invoice_amount", "dup_count", "has_po", "has_gr", "remit_match", "uom_match", "vendor_exc_rate",
]


def build_features(row: dict, vendor_exc_rate: float) -> dict:
    """Derive the serving feature vector from a gold.invoice_match_result row.

    remit_match / uom_match / vendor_exc_rate aren't stored in gold — derive them the same way the
    training feature table does.
    """
    def _num(v, default=0.0):
        try:
            return float(v)
        except (TypeError, ValueError):
            return default

    return {
        "price_var_pct": _num(row.get("price_var_pct")),
        "qty_var": int(_num(row.get("qty_var"))),
        "qty_ordered_var": int(_num(row.get("qty_ordered_var"))),
        "receipt_lag_days": int(_num(row.get("receipt_lag_days"), -1)),
        "days_since_po": int(_num(row.get("days_since_po"), -1)),
        "invoice_amount": _num(row.get("invoice_amount")),
        "dup_count": int(_num(row.get("dup_count"), 1)),
        "has_po": 1 if row.get("has_po") in (True, "true", 1, "1") else 0,
        "has_gr": 1 if row.get("has_gr") in (True, "true", 1, "1") else 0,
        "remit_match": 1 if str(row.get("inv_remit_to")) == str(row.get("vendor_remit_to")) else 0,
        "uom_match": 1 if str(row.get("inv_uom")) == str(row.get("po_uom")) else 0,
        "vendor_exc_rate": round(float(vendor_exc_rate), 4),
    }


def score(features: dict) -> dict:
    """Call the endpoint. Returns {ok, hold, raw} or {ok:False, error}."""
    try:
        resp = _w.serving_endpoints.query(
            name=CFG.endpoint,
            dataframe_records=[{k: features[k] for k in FEATURES}],
        )
        pred = resp.predictions[0]
        return {"ok": True, "hold": int(pred) == 1, "raw": pred}
    except Exception as e:  # cold start / transient — caller falls back to batch score
        return {"ok": False, "error": str(e)}
