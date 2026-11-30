"""A6 (part) — Audit trail. Every analyst transition (who / when / from→to / reason / note) —
the compliance story."""
import streamlit as st

from accord import audit


def render():
    st.header("Audit trail")
    st.caption("Append-only record of every analyst decision. Effective dispositions everywhere derive from this log.")

    df = audit.read_recent(500)
    if df.empty:
        st.info("No decisions recorded yet. Approve or reject lines on Reconciliation / Line detail.")
        return

    st.write(f"**{len(df):,}** most-recent decisions")
    st.dataframe(df, hide_index=True, use_container_width=True)
