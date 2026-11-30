"""Small shared UI helpers."""
from __future__ import annotations

import streamlit as st

REASON_CODES = [
    "PRICE_VAR", "QTY_VAR", "NO_RECEIPT", "NO_PO", "DUP_INVOICE",
    "VENDOR_MISMATCH", "UOM_MISMATCH", "OTHER",
]


def actor() -> str:
    """Logged-in user email (Databricks Apps forwards it in request headers); else 'app'."""
    try:
        h = st.context.headers or {}
        return h.get("X-Forwarded-Email") or h.get("X-Forwarded-User") or "app"
    except Exception:
        return "app"


def money(v) -> str:
    try:
        return f"${float(v):,.0f}"
    except (TypeError, ValueError):
        return "$0"


def pct(v) -> str:
    try:
        return f"{float(v) * 100:.1f}%"
    except (TypeError, ValueError):
        return "—"
