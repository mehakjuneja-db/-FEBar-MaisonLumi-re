"""A2 — Summary (landing). KPI tiles + disposition tiles + dispositions trend."""
import streamlit as st

from accord import queries as q
from accord.ui import money


def render():
    st.header("Summary")
    st.caption("AP 3-way match health across the book. Dispositions reflect analyst decisions (audit overlay).")

    grain = st.radio("Trend grain", ["week", "month", "year"], index=1, horizontal=True)

    kpi = q.kpis().iloc[0]
    disp = q.disposition_summary()

    def disp_val(name, col):
        row = disp[disp["disposition"] == name]
        return 0 if row.empty else row.iloc[0][col]

    c1, c2, c3 = st.columns(3)
    c1.metric("Suppliers", f"{int(kpi['suppliers']):,}")
    c2.metric("Invoices received", f"{int(kpi['invoices']):,}")
    c3.metric("Invoice lines", f"{int(kpi['lines']):,}")

    st.subheader("Dispositions")
    d1, d2, d3 = st.columns(3)
    d1.metric("Auto-approved", f"{int(disp_val('AUTO_APPROVED', 'lines')):,}",
              money(disp_val("AUTO_APPROVED", "amt_at_risk")))
    d2.metric("On hold", f"{int(disp_val('HOLD', 'lines')):,}",
              money(disp_val("HOLD", "amt_at_risk")))
    d3.metric("Rejected", f"{int(disp_val('REJECTED', 'lines')):,}",
              money(disp_val("REJECTED", "amt_at_risk")))

    st.subheader(f"Dispositions trend (by {grain})")
    tr = q.trend(grain)
    if tr.empty:
        st.info("No dated invoices to chart.")
    else:
        pivot = tr.pivot_table(index="period", columns="disposition", values="lines",
                               aggfunc="sum", fill_value=0).sort_index()
        st.bar_chart(pivot)
