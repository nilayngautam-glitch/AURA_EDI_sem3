"""Modal/drawer components for Causal Explorer preview and MCIA approval."""
import streamlit as st
from frontend.components.risk_badges import risk_badge_html


def render_mcia_approval_panel(
    *,
    recommendation: dict,
    can_approve: bool,
    on_approve,
    on_reject,
    on_close,
) -> None:
    rec_id = recommendation.get("id", "")
    action_name = recommendation.get("action_name", "Retention Action")
    rationale = recommendation.get("rationale", "No rationale provided.")
    status = recommendation.get("status", "unknown")
    customer_id = recommendation.get("customer_id", "")
    mcia = recommendation.get("mcia") or {}
    mcia_score = mcia.get("mcia_score")

    with st.container(border=True):
        st.markdown(f"### MCIA Retention Action — `{customer_id}`")
        st.markdown(f"**Proposed Intervention:** {action_name}")
        if mcia_score is not None:
            st.markdown(f"**MCIA Utility Score:** `{mcia_score:.3f}`")
        st.markdown(f"**Status:** `{status}`")
        st.markdown(f"**Rationale:** {rationale}")

        if status != "pending_approval":
            st.info("This recommendation is not pending approval.")
        elif not can_approve:
            st.warning("Your role does not have permission to approve or reject recommendations (requires Owner, Admin, or Approver).")
        else:
            note = st.text_input("Approval / Rejection Note", value="Reviewed in Command Center", key=f"mcia_note_{rec_id}")
            c1, c2, c3 = st.columns([1, 1, 2])
            with c1:
                if st.button("Approve & Execute", key=f"mcia_approve_{rec_id}", type="primary", use_container_width=True):
                    on_approve(rec_id, note)
            with c2:
                if st.button("Reject", key=f"mcia_reject_{rec_id}", use_container_width=True):
                    on_reject(rec_id, note)
            with c3:
                if st.button("Close", key=f"mcia_close_{rec_id}"):
                    on_close()
