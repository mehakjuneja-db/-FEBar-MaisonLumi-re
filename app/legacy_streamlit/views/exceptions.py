"""A4 — Exceptions. What wasn't approved and why, grouped by reason and by supplier."""
import streamlit as st

from accord import queries as q
from accord.ui import money


def render():
    st.header("Exceptions")
    st.caption("Held / rejected lines grouped by reason and supplier — where the risk concentrates.")

    by_reason = q.exceptions_by("reason_code")
    by_vendor = q.exceptions_by("vendor_name")

    left, right = st.columns(2)
    with left:
        st.subheader("By reason")
        if by_reason.empty:
            st.info("No exceptions.")
        else:
            agg = by_reason.groupby("grp", as_index=False).agg(
                lines=("lines", "sum"), amt_at_risk=("amt_at_risk", "sum"))
            agg = agg.sort_values("amt_at_risk", ascending=False)
            agg["$ at risk"] = agg["amt_at_risk"].map(money)
            st.dataframe(agg[["grp", "lines", "$ at risk"]].rename(columns={"grp": "reason"}),
                         hide_index=True, use_container_width=True)
            st.bar_chart(agg.set_index("grp")["amt_at_risk"])

    with right:
        st.subheader("By supplier")
        if by_vendor.empty:
            st.info("No exceptions.")
        else:
            agg = by_vendor.groupby("grp", as_index=False).agg(
                lines=("lines", "sum"), amt_at_risk=("amt_at_risk", "sum"))
            agg = agg.sort_values("amt_at_risk", ascending=False).head(15)
            agg["$ at risk"] = agg["amt_at_risk"].map(money)
            st.dataframe(agg[["grp", "lines", "$ at risk"]].rename(columns={"grp": "supplier"}),
                         hide_index=True, use_container_width=True)
            st.bar_chart(agg.set_index("grp")["amt_at_risk"])

    st.caption("Drill into individual lines on the Reconciliation page (filter by supplier/reason).")
