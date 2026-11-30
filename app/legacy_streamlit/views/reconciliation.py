"""A3 — Reconciliation review. Filtered HOLD queue, ranked by $-at-risk × hold-probability,
with multi-select + bulk approve/reject writing audit rows. Core workflow page."""
import streamlit as st

from accord import audit, queries as q
from accord.ui import REASON_CODES, actor, money


def render():
    st.header("Reconciliation")
    st.caption("Lines on hold, ranked by $-at-risk × AI hold-probability. Select rows → bulk approve/reject.")

    vdf = q.vendors()
    vmap = {r.vendor_name: r.vendor_id for r in vdf.itertuples()} if not vdf.empty else {}
    rlist = q.reasons()["reason_code"].tolist() if not q.reasons().empty else []

    f1, f2, f3, f4 = st.columns([2, 2, 1, 2])
    v_name = f1.selectbox("Supplier", ["All"] + list(vmap.keys()))
    reason = f2.selectbox("Reason", ["All"] + rlist)
    min_risk = f3.number_input("Min $ at risk", min_value=0, value=0, step=500)
    search = f4.text_input("Search (invoice / SKU / vendor)")

    df = q.reconciliation(
        vendor_id=vmap.get(v_name) if v_name != "All" else None,
        reason=reason if reason != "All" else None,
        min_risk=min_risk or None,
        search=search or None,
    )

    st.write(f"**{len(df):,}** lines on hold · **{money(df['amt_at_risk'].sum() if not df.empty else 0)}** at risk")

    if df.empty:
        st.success("No held lines match these filters.")
        return

    view = df.copy()
    view.insert(0, "select", False)
    view["hold_probability"] = view["hold_probability"].astype(float).round(3)
    edited = st.data_editor(
        view,
        hide_index=True,
        use_container_width=True,
        column_config={
            "select": st.column_config.CheckboxColumn("✓", help="Select for bulk action"),
            "invoice_id": None,  # hidden key
            "amt_at_risk": st.column_config.NumberColumn("$ at risk", format="$%d"),
            "hold_probability": st.column_config.NumberColumn("AI hold prob", format="%.3f"),
            "priority": st.column_config.NumberColumn("Priority", format="$%d"),
        },
        disabled=[c for c in view.columns if c != "select"],
        key="recon_grid",
    )

    selected = edited[edited["select"]]
    st.write(f"Selected: **{len(selected)}** line(s)")

    a1, a2, a3 = st.columns([1, 1, 3])
    with a1:
        approve = st.button("✅ Bulk approve", use_container_width=True, disabled=selected.empty)
    with a2:
        reject = st.button("⛔ Bulk reject", use_container_width=True, disabled=selected.empty)
    with a3:
        reason_code = st.selectbox("Decision reason (required for reject)", REASON_CODES, key="bulk_reason")
        note = st.text_input("Note", key="bulk_note")

    if approve or reject:
        lines = [{"invoice_id": r.invoice_id, "inv_line_no": int(r.inv_line_no), "from_disp": "HOLD"}
                 for r in selected.itertuples()]
        to_disp = "APPROVED" if approve else "REJECTED"
        n = audit.record(lines, to_disp, reason_code, note, actor())
        st.success(f"{to_disp.title()} {n} line(s) — audit rows written.")
        st.rerun()

    st.divider()
    keys = {f"{r.invoice_id} · line {int(r.inv_line_no)} · {r.vendor_name}":
            (r.invoice_id, int(r.inv_line_no)) for r in df.itertuples()}
    pick = st.selectbox("Open line detail for:", ["—"] + list(keys.keys()))
    if pick != "—" and st.button("Open line detail →"):
        st.session_state["detail_key"] = keys[pick]
        st.session_state["nav"] = "Line detail"
        st.rerun()
