"""A5 — Line detail. PO/GR/Invoice side-by-side with per-field match chips + AI panel
(live serving recommendation + batch confidence + plain-language root cause) + single decide."""
import pandas as pd
import streamlit as st

from accord import audit, queries as q, serving
from accord.ui import REASON_CODES, actor, money, pct


def _chip(ok: bool) -> str:
    return "✅" if ok else "❌"


def _root_cause(row: dict) -> str:
    rc = row.get("reason_code") or "OTHER"
    if rc == "PRICE_VAR":
        pv = float(row.get("price_var_pct") or 0)
        return (f"Invoiced unit price {money(row.get('inv_unit_price'))} is {pv*100:.1f}% above the "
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


def render():
    st.header("Line detail")

    key = st.session_state.get("detail_key")
    iv_default = key[0] if key else ""
    ln_default = key[1] if key else 1

    c1, c2, c3 = st.columns([2, 1, 1])
    invoice_id = c1.text_input("Invoice ID", value=iv_default, placeholder="e.g. INV-004821")
    inv_line_no = c2.number_input("Line #", min_value=1, value=int(ln_default), step=1)
    c3.write("")
    if not invoice_id:
        st.info("Enter an invoice ID (or open a line from the Reconciliation page).")
        return

    row = q.line(invoice_id, int(inv_line_no))
    if not row:
        st.warning("No matching line found.")
        return

    st.subheader(f"{row['invoice_no']} · line {row['inv_line_no']} · {row['vendor_name']}")
    st.caption(f"Effective disposition: **{row['eff_disp']}**  ·  reason: **{row.get('reason_code') or '—'}**  "
               f"·  $ at risk: **{money(row.get('amt_at_risk'))}**  ·  terms: {row.get('payment_terms') or '—'}")

    # 3-way side-by-side
    price_ok = abs(float(row.get("price_var_pct") or 0)) <= 0.02
    qty_ok = int(row.get("qty_var") or 0) == 0
    uom_ok = str(row.get("inv_uom")) == str(row.get("po_uom"))
    remit_ok = str(row.get("inv_remit_to")) == str(row.get("vendor_remit_to"))
    compare = pd.DataFrame([
        ["product_no", row.get("product_no"), row.get("product_no"), row.get("product_no"), _chip(True)],
        ["qty", row.get("qty_ordered"), row.get("qty_received"), row.get("qty_billed"), _chip(qty_ok)],
        ["unit_price", row.get("po_unit_price"), "—", row.get("inv_unit_price"), _chip(price_ok)],
        ["uom", row.get("po_uom"), row.get("po_uom"), row.get("inv_uom"), _chip(uom_ok)],
        ["remit_to", row.get("vendor_remit_to"), "—", row.get("inv_remit_to"), _chip(remit_ok)],
        ["date", row.get("po_date"), row.get("receipt_date"), row.get("invoice_date"), ""],
    ], columns=["field", "PO", "GR", "Invoice", "match"])
    st.dataframe(compare, hide_index=True, use_container_width=True)

    # AI panel
    with st.container(border=True):
        st.markdown("#### 🤖 AI recommendation")
        exc_rate = q.vendor_exc_rate(row["vendor_id"])
        feats = serving.build_features(row, exc_rate)
        res = serving.score(feats)
        conf = float(row.get("hold_probability") or 0)
        if res["ok"]:
            rec = "HOLD" if res["hold"] else "APPROVE"
            st.markdown(f"**Live endpoint:** `{rec}`  ·  **batch confidence (hold prob):** {pct(conf)}")
        else:
            rec = "HOLD" if conf >= 0.35 else "APPROVE"
            st.markdown(f"**Recommendation (batch fallback):** `{rec}`  ·  hold prob {pct(conf)}")
            st.caption(f"Endpoint unavailable ({res['error'][:80]}…) — using batch score.")
        st.markdown(f"**Root cause:** {_root_cause(row)}")

    # Single decision
    st.markdown("#### Decision")
    d1, d2, d3 = st.columns([1, 1, 2])
    reason_code = d3.selectbox("Reason", REASON_CODES, key="detail_reason")
    note = d3.text_input("Note", key="detail_note")
    if d1.button("✅ Approve", use_container_width=True):
        audit.record([{"invoice_id": invoice_id, "inv_line_no": int(inv_line_no), "from_disp": row["eff_disp"]}],
                     "APPROVED", reason_code, note, actor())
        st.success("Approved — audit row written."); st.rerun()
    if d2.button("⛔ Reject", use_container_width=True):
        audit.record([{"invoice_id": invoice_id, "inv_line_no": int(inv_line_no), "from_disp": row["eff_disp"]}],
                     "REJECTED", reason_code, note, actor())
        st.success("Rejected — audit row written."); st.rerun()
