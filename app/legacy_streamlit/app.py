"""Accord — AP Invoice Reconciliation Workbench.

A Databricks App (Streamlit) over the governed 3-way-match gold table: see the backlog, filter to
what matters, understand *why* a line is held, and bulk approve/reject — with an AI recommendation
and an audit trail behind every decision. Human-in-the-loop: AI recommends, the analyst decides.
"""
import streamlit as st

from accord import audit
from views import (ask_accord, audit_log, exceptions, line_detail, reconciliation, summary)

st.set_page_config(page_title="Accord — AP Workbench", page_icon="🧾", layout="wide")

PAGES = {
    "Summary": summary.render,
    "Reconciliation": reconciliation.render,
    "Exceptions": exceptions.render,
    "Line detail": line_detail.render,
    "Ask Accord": ask_accord.render,
    "Audit trail": audit_log.render,
}


@st.cache_resource
def _bootstrap():
    """Create the audit table once per app process (idempotent)."""
    try:
        audit.ensure_table()
        return True
    except Exception as e:  # don't hard-fail the app if grants lag; pages degrade individually
        return str(e)


def main():
    st.sidebar.title("🧾 Accord")
    st.sidebar.caption("AP 3-Way Match · Maison Lumière")

    boot = _bootstrap()
    if boot is not True:
        st.sidebar.warning("Audit store not ready — decisions may fail until grants land.")

    options = list(PAGES.keys())
    default = st.session_state.get("nav", "Summary")
    choice = st.sidebar.radio("Navigate", options, index=options.index(default))
    st.session_state["nav"] = choice

    st.sidebar.divider()
    st.sidebar.caption("Human-in-the-loop: AI recommends & explains; the analyst decides.")

    PAGES[choice]()


if __name__ == "__main__":
    main()
