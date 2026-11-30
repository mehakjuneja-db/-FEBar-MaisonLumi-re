"""A6 (part) — "Ask Accord": the G1 Genie space surfaced in-app via the Conversation API.

Note: this in-app embed is a convenience surface; the standalone G1 Genie space is what satisfies
the FE Bar Genie hard gate, not this embed.
"""
import pandas as pd
import streamlit as st
from databricks.sdk import WorkspaceClient

from accord.config import CFG

_w = WorkspaceClient()


def _render_result(space_id, conv_id, msg):
    """Best-effort fetch of a query attachment's rows (SDK surface varies by version)."""
    for att in (getattr(msg, "attachments", None) or []):
        qa = getattr(att, "query", None)
        if qa:
            if getattr(qa, "description", None):
                st.write(qa.description)
            if getattr(qa, "query", None):
                st.code(qa.query, language="sql")
            try:
                res = _w.genie.get_message_attachment_query_result(
                    space_id, conv_id, msg.id, att.attachment_id)
                sr = res.statement_response
                cols = [c.name for c in sr.manifest.schema.columns]
                st.dataframe(pd.DataFrame(sr.result.data_array, columns=cols),
                             hide_index=True, use_container_width=True)
            except Exception as e:
                st.caption(f"(Result fetch unavailable: {str(e)[:80]})")
        ta = getattr(att, "text", None)
        if ta and getattr(ta, "content", None):
            st.markdown(ta.content)


def render():
    st.header("Ask Accord")
    st.caption("Natural-language Q&A over the governed match tables, powered by the Accord Genie space.")

    st.link_button("Open full Genie space ↗",
                   f"{CFG.host}/genie/rooms/{CFG.genie_space_id}")

    examples = [
        "How many lines are on hold and what's the total at risk?",
        "Top 5 suppliers by dollars at risk",
        "How many price-variance holds are there?",
    ]
    st.caption("Try: " + "  ·  ".join(f"_{e}_" for e in examples))

    question = st.text_input("Ask a question about the 3-way match data")
    if st.button("Ask", disabled=not question):
        with st.spinner("Asking Accord…"):
            try:
                msg = _w.genie.start_conversation_and_wait(CFG.genie_space_id, question)
                conv_id = getattr(msg, "conversation_id", None)
                if getattr(msg, "content", None):
                    st.markdown(msg.content)
                _render_result(CFG.genie_space_id, conv_id, msg)
            except Exception as e:
                st.error(f"Genie call failed: {str(e)[:200]}")
                st.info("Use the 'Open full Genie space' button above to ask directly.")
