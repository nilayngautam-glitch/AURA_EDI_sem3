"""AURA Retention Action Center — Multi-Criteria Optimization (MCIA) View (MVC)."""
from html import escape
from pathlib import Path

import plotly.graph_objects as go
import streamlit as st

from frontend.components.header import render_header
from frontend.components.loading_states import render_empty_state, render_error_banner
from frontend.components.sidebar import render_sidebar
from frontend.controllers.retention_controller import RetentionController
from frontend.models.retention_models import EnrichedProposal, MCIAWeights
from frontend.services.api_client import APIClient
from frontend.services.retention_service import RetentionService
from frontend.state import session, state_keys
from frontend.utils.formatters import format_currency, format_relative_time


def _load_theme_css() -> None:
    css_path = Path(__file__).resolve().parents[1] / "assets" / "styles" / "theme.css"
    theme_css = css_path.read_text(encoding="utf-8") if css_path.exists() else ""

    mcia_css = """
        /* 1. Kill top/side padding gaps */
        header[data-testid="stHeader"],
        [data-testid="stToolbar"],
        [data-testid="stDecoration"] {
            display: none !important;
            height: 0px !important;
        }
        [data-testid="stElementContainer"]:has(style:only-child),
        [data-testid="stElementContainer"]:has([data-testid="stMarkdownContainer"] > style:only-child),
        [data-testid="stElementContainer"]:empty {
            display: none !important;
            margin: 0 !important;
            padding: 0 !important;
            height: 0 !important;
        }
        html, body, .stApp,
        [data-testid="stAppViewContainer"],
        [data-testid="stAppViewBlockContainer"],
        [data-testid="stMain"],
        [data-testid="stMainBlockContainer"],
        .block-container {
            padding-top: 0.35rem !important;
            margin-top: 0px !important;
            background-color: #0E131E !important;
        }
        [data-testid="stMainBlockContainer"],
        .block-container {
            padding-bottom: 1.5rem !important;
            padding-left: 1.5rem !important;
            padding-right: 1.5rem !important;
            max-width: 100% !important;
        }
        [data-testid="stMainBlockContainer"] > div:first-child {
            padding-top: 0px !important;
            margin-top: 0px !important;
        }

        /* 2. Top Header Bar: clean bottom separator, no card box */
        .st-key-aura_top_header,
        .st-key-aura_top_header * {
            box-shadow: none !important;
        }
        .st-key-aura_top_header [data-testid="stVerticalBlockBorderWrapper"],
        .st-key-aura_top_header [data-testid="stLayoutWrapper"] > div[data-testid="stVerticalBlock"],
        .st-key-aura_top_header div[class*="st-emotion-cache"][style*="border"] {
            background-color: transparent !important;
            border: none !important;
            border-radius: 0px !important;
            padding: 0px !important;
        }
        .st-key-aura_top_header {
            background-color: transparent !important;
            border: none !important;
            border-bottom: 1px solid #2C3242 !important;
            border-radius: 0px !important;
            padding: 2px 0 12px 0 !important;
            margin-bottom: 16px !important;
        }

        /* 3. Bold Typography */
        [data-testid="stMain"] *,
        [data-testid="stMain"] p,
        [data-testid="stMain"] span,
        [data-testid="stMain"] div,
        [data-testid="stMain"] label,
        [data-testid="stMain"] input,
        [data-testid="stMain"] button {
            font-weight: 700 !important;
        }
        [data-testid="stMain"] h1 {
            font-size: 28px !important;
            font-weight: 800 !important;
            color: #FFFFFF !important;
        }
        [data-testid="stMain"] h4 {
            font-size: 20px !important;
            font-weight: 800 !important;
            color: #FFFFFF !important;
            margin-bottom: 2px !important;
        }

        /* 4. Elevated Card Surfaces (#1B1F2B) + Hover Glow */
        [data-testid="stVerticalBlockBorderWrapper"],
        [data-testid="stLayoutWrapper"] > div[data-testid="stVerticalBlock"],
        [data-testid="stMain"] div[data-testid="stVerticalBlock"][style*="border"],
        [data-testid="stMain"] div[class*="st-emotion-cache"][style*="border: 1px solid"] {
            background-color: #1B1F2B !important;
            border: 1px solid #2C3242 !important;
            border-radius: 12px !important;
            padding: 20px !important;
            transition: border-color 180ms ease, box-shadow 180ms ease !important;
        }
        [data-testid="stVerticalBlockBorderWrapper"]:hover,
        [data-testid="stLayoutWrapper"] > div[data-testid="stVerticalBlock"]:hover {
            border-color: rgba(34, 211, 238, 0.45) !important;
            box-shadow: 0 8px 24px rgba(0, 0, 0, 0.28) !important;
        }

        /* 5. Hover Effects on KPI Cards, Proposal Cards, Weights Banner & Footer */
        .mcia-kpi-card {
            transition: transform 180ms cubic-bezier(0.2, 0, 0, 1), border-color 180ms ease, box-shadow 180ms ease !important;
        }
        .mcia-kpi-card:hover {
            transform: translateY(-2px) !important;
            border-color: #22D3EE !important;
            box-shadow: 0 8px 22px rgba(34, 211, 238, 0.16) !important;
        }
        .mcia-prop-card {
            transition: transform 160ms ease, border-color 160ms ease, background-color 160ms ease, box-shadow 160ms ease !important;
        }
        .mcia-prop-card:hover {
            border-color: #22D3EE !important;
            background-color: #1B2130 !important;
            transform: translateY(-1px) !important;
        }
        .mcia-weights-bar,
        .mcia-footer-bar {
            transition: border-color 160ms ease, background-color 160ms ease !important;
        }
        .mcia-weights-bar:hover,
        .mcia-footer-bar:hover {
            border-color: #3B82F6 !important;
            background-color: #1F2433 !important;
        }

        /* 6. Header Action Buttons (Calibrate & Batch Approve) */
        .st-key-mcia_calibrate_btn button {
            background-color: #1B1F2B !important;
            color: #DEE2F2 !important;
            border: 1px solid #2C3242 !important;
            border-radius: 8px !important;
            min-height: 40px !important;
            font-size: 13.5px !important;
            transition: all 150ms ease !important;
        }
        .st-key-mcia_calibrate_btn button:hover {
            border-color: #22D3EE !important;
            color: #22D3EE !important;
            transform: translateY(-1px) !important;
        }
        .st-key-mcia_batch_approve_btn button {
            background: linear-gradient(135deg, #2563EB 0%, #1D4ED8 100%) !important;
            color: #FFFFFF !important;
            border: 1px solid rgba(34, 211, 238, 0.45) !important;
            border-radius: 8px !important;
            min-height: 40px !important;
            font-size: 13.5px !important;
            transition: all 150ms ease !important;
        }
        .st-key-mcia_batch_approve_btn button:hover:not(:disabled) {
            background: linear-gradient(135deg, #3B82F6 0%, #2563EB 100%) !important;
            box-shadow: 0 6px 20px rgba(37, 99, 235, 0.35) !important;
            transform: translateY(-1px) !important;
        }

        /* 7. Pill Queue Tabs (All Pending / Critical / Approved / Rejected) */
        [class*="st-key-mcia_tab_"] button {
            border-radius: 9999px !important;
            min-height: 36px !important;
            font-size: 12.5px !important;
            transition: all 150ms ease !important;
        }
        [class*="st-key-mcia_tab_"] button[kind="secondary"] {
            background-color: #171B27 !important;
            border: 1px solid #2C3242 !important;
            color: #C3C6D7 !important;
        }
        [class*="st-key-mcia_tab_"] button[kind="secondary"]:hover {
            border-color: #3B82F6 !important;
            color: #FFFFFF !important;
            transform: translateY(-1px) !important;
        }
        [class*="st-key-mcia_tab_"] button[kind="primary"] {
            background-color: #2563EB !important;
            border: 1px solid #3B82F6 !important;
            color: #FFFFFF !important;
        }

        /* 8. Filter Inputs & Cyan Sort Dropdown */
        .st-key-mcia_search_input input {
            background-color: #171B27 !important;
            border: 1px solid #2C3242 !important;
            border-radius: 8px !important;
            min-height: 38px !important;
            color: #DEE2F2 !important;
            padding-left: 34px !important;
            background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='15' height='15' viewBox='0 0 24 24' fill='none' stroke='%238D90A0' stroke-width='2.2' stroke-linecap='round' stroke-linejoin='round'%3E%3Ccircle cx='11' cy='11' r='8'/%3E%3Cline x1='21' y1='21' x2='16.65' y2='16.65'/%3E%3C/svg%3E") !important;
            background-repeat: no-repeat !important;
            background-position: 11px center !important;
        }
        .st-key-mcia_sort_select div[data-baseweb="select"] * {
            color: #22D3EE !important;
        }
        .st-key-mcia_sort_select div[data-baseweb="select"] > div,
        .st-key-mcia_min_score_select div[data-baseweb="select"] > div {
            background-color: #171B27 !important;
            border: 1px solid #2C3242 !important;
            border-radius: 8px !important;
            min-height: 38px !important;
            color: #DEE2F2 !important;
        }

        /* 9. Proposal Card Buttons: Blue Approve, Red Reject, Dark Inspect Radar */
        [class*="st-key-mcia_app_"] button {
            background-color: #2563EB !important;
            color: #FFFFFF !important;
            border: none !important;
            border-radius: 8px !important;
            min-height: 36px !important;
            font-size: 12.5px !important;
            transition: all 150ms ease !important;
        }
        [class*="st-key-mcia_app_"] button:hover:not(:disabled) {
            background-color: #3B82F6 !important;
            transform: translateY(-1px) !important;
        }
        [class*="st-key-mcia_rej_"] button {
            background-color: rgba(127, 29, 29, 0.35) !important;
            color: #FECACA !important;
            border: 1px solid rgba(239, 68, 68, 0.45) !important;
            border-radius: 8px !important;
            min-height: 36px !important;
            font-size: 12.5px !important;
            transition: all 150ms ease !important;
        }
        [class*="st-key-mcia_rej_"] button:hover:not(:disabled) {
            background-color: rgba(127, 29, 29, 0.55) !important;
            border-color: #EF4444 !important;
            transform: translateY(-1px) !important;
        }
        [class*="st-key-mcia_ins_"] button {
            background-color: #1B1F2B !important;
            color: #22D3EE !important;
            border: 1px solid #2C3242 !important;
            border-radius: 8px !important;
            min-height: 36px !important;
            font-size: 12.5px !important;
            transition: all 150ms ease !important;
        }
        [class*="st-key-mcia_ins_"] button:hover {
            border-color: #22D3EE !important;
            background-color: rgba(34, 211, 238, 0.10) !important;
            transform: translateY(-1px) !important;
        }
    """
    st.markdown(f"<style>\n{theme_css}\n{mcia_css}\n</style>", unsafe_allow_html=True)


def _initials(name: str) -> str:
    parts = [p for p in (name or "").strip().split() if p]
    if len(parts) >= 2:
        return (parts[0][0] + parts[-1][0]).upper()
    if parts:
        return parts[0][:2].upper()
    return "AU"


def _urgency_badge_style(risk_level: str) -> tuple[str, str, str]:
    level = (risk_level or "NOT_ANALYZED").upper()
    if level == "CRITICAL":
        return "rgba(127, 29, 29, 0.40)", "#FECACA", "rgba(239, 68, 68, 0.45)"
    if level == "HIGH":
        return "rgba(120, 53, 15, 0.40)", "#FDE68A", "rgba(245, 158, 11, 0.45)"
    if level == "MEDIUM":
        return "rgba(37, 99, 235, 0.25)", "#B4C5FF", "rgba(59, 130, 246, 0.45)"
    if level == "LOW":
        return "rgba(6, 78, 59, 0.35)", "#A7F3D0", "rgba(16, 185, 129, 0.45)"
    return "rgba(44, 50, 66, 0.50)", "#C3C6D7", "rgba(141, 144, 160, 0.40)"


def _status_badge_html(status: str) -> str:
    st_map = {
        "pending_approval": ("PENDING APPROVAL", "rgba(120,53,15,0.35)", "#FDE68A", "rgba(245,158,11,0.45)"),
        "approved": ("APPROVED", "rgba(6,78,59,0.40)", "#A7F3D0", "rgba(16,185,129,0.45)"),
        "executed": ("EXECUTED (SIMULATED)", "rgba(6,78,59,0.40)", "#A7F3D0", "rgba(16,185,129,0.45)"),
        "rejected": ("REJECTED", "rgba(127,29,29,0.40)", "#FECACA", "rgba(239,68,68,0.45)"),
        "execution_failed": ("EXECUTION FAILED", "rgba(127,29,29,0.40)", "#FECACA", "rgba(239,68,68,0.45)"),
    }
    label, bg, fg, bd = st_map.get(status, (status.upper(), "rgba(44,50,66,0.5)", "#C3C6D7", "#2C3242"))
    return (
        f'<span style="padding:3px 9px;border-radius:9999px;background:{bg};color:{fg};'
        f'border:1px solid {bd};font-size:10px;font-weight:700;letter-spacing:0.4px;white-space:nowrap;">'
        f"{escape(label)}</span>"
    )


def _build_mcia_radar_figure(proposal: EnrichedProposal) -> go.Figure:
    categories = ["Money", "Time", "Relationship", "Feasibility"]
    values = [
        proposal.money_pct,
        proposal.time_pct,
        proposal.relation_pct,
        proposal.feasibility_pct,
    ]
    baseline = [65, 65, 65, 65]

    fig = go.Figure()
    fig.add_trace(
        go.Scatterpolar(
            r=baseline + [baseline[0]],
            theta=categories + [categories[0]],
            fill="toself",
            fillcolor="rgba(139, 92, 246, 0.12)",
            line={"color": "#8B5CF6", "width": 2, "dash": "dash"},
            name="Baseline (0.650)",
            hovertemplate="%{theta}: %{r}%<extra>Baseline</extra>",
        )
    )
    fig.add_trace(
        go.Scatterpolar(
            r=values + [values[0]],
            theta=categories + [categories[0]],
            fill="toself",
            fillcolor="rgba(34, 211, 238, 0.25)",
            line={"color": "#22D3EE", "width": 2.5},
            name=f"Proposed ({proposal.mcia_score:.3f})",
            hovertemplate="%{theta}: %{r}%<extra>Proposed Action</extra>",
        )
    )
    fig.update_layout(
        polar={
            "bgcolor": "#1B1F2B",
            "radialaxis": {
                "visible": True,
                "range": [0, 100],
                "tickvals": [25, 50, 75, 100],
                "ticktext": ["25%", "50%", "75%", "100%"],
                "tickfont": {"color": "#8D90A0", "size": 10},
                "gridcolor": "#2C3242",
                "linecolor": "#2C3242",
            },
            "angularaxis": {
                "tickfont": {"color": "#DEE2F2", "size": 12, "family": "Inter, sans-serif"},
                "gridcolor": "#2C3242",
                "linecolor": "#2C3242",
            },
        },
        paper_bgcolor="#1B1F2B",
        plot_bgcolor="#1B1F2B",
        showlegend=True,
        legend={
            "orientation": "h",
            "yanchor": "bottom",
            "y": -0.18,
            "xanchor": "center",
            "x": 0.5,
            "font": {"color": "#DEE2F2", "size": 11},
        },
        margin={"l": 56, "r": 56, "t": 28, "b": 44},
        height=310,
    )
    return fig


@st.dialog("Calibrate MCIA Weights")
def _open_calibrate_weights_dialog(controller: RetentionController, weights: MCIAWeights, can_edit: bool) -> None:
    st.caption(
        "Configure tenant-level M/T/R/F utility weights. Weights are automatically normalized to sum to 100%."
    )
    if not can_edit:
        st.warning("Updating tenant MCIA weights requires OWNER or ADMIN role.")

    norm = weights.normalized()
    w_money = st.slider("Money (Cost Protection)", 0, 100, int(round(norm["money"] * 100)), key="cal_w_money")
    w_time = st.slider("Time (Execution Speed)", 0, 100, int(round(norm["time"] * 100)), key="cal_w_time")
    w_rel = st.slider("Relationship (NPS Lift)", 0, 100, int(round(norm["relation"] * 100)), key="cal_w_rel")
    w_feas = st.slider("Feasibility (Execution Ease)", 0, 100, int(round(norm["feasibility"] * 100)), key="cal_w_feas")

    raw_sum = w_money + w_time + w_rel + w_feas
    if raw_sum <= 0:
        st.error("At least one weight must be greater than 0.")
    else:
        st.info(
            f"Normalized preview: Money **{w_money / raw_sum * 100:.1f}%** · "
            f"Time **{w_time / raw_sum * 100:.1f}%** · "
            f"Relationship **{w_rel / raw_sum * 100:.1f}%** · "
            f"Feasibility **{w_feas / raw_sum * 100:.1f}%** (Sum = 100%)"
        )

    if st.button("Confirm Weights", type="primary", use_container_width=True, disabled=(not can_edit or raw_sum <= 0)):
        ok, msg = controller.update_weights(float(w_money), float(w_time), float(w_rel), float(w_feas))
        if ok:
            st.success(msg)
            st.rerun()
        else:
            st.error(msg)


def _render_proposal_card(
    proposal: EnrichedProposal,
    *,
    rank: int,
    is_selected: bool,
    can_approve: bool,
    controller: RetentionController,
) -> bool:
    """Render a single proposal card. Returns True if checked for batch approval."""
    border_color = "#22D3EE" if is_selected else "#2C3242"
    bg_color = "#171B27"
    urg_bg, urg_fg, urg_bd = _urgency_badge_style(proposal.risk_level)

    mrr_txt = f"${proposal.monthly_charges:,.0f}/mo" if proposal.monthly_charges is not None else "MRR N/A"
    prob_txt = f"{proposal.churn_probability * 100:.0f}%" if proposal.churn_probability is not None else "Unscored"
    cost_txt = (
        f"Estimated Cost: ${proposal.estimated_cost:,.2f} ({proposal.cost_currency})"
        if proposal.estimated_cost is not None
        else "Policy Cost: Unconfigured"
    )
    rank_label = f"Rank #{rank} Recommended" if rank <= 2 else f"Rank #{rank}"
    rank_color = "#22D3EE" if rank == 1 else ("#FDE68A" if rank == 2 else "#B4C5FF")

    st.markdown(
        f"""
        <div class="mcia-prop-card" style="border:1px solid {border_color};border-radius:12px;background:{bg_color};padding:18px;margin-bottom:8px;">
            <div style="display:flex;justify-content:space-between;align-items:flex-start;flex-wrap:wrap;gap:8px;">
                <div>
                    <div style="font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:0.5px;color:{rank_color};">{escape(rank_label)}</div>
                    <div style="font-size:16px;font-weight:600;color:#DEE2F2;margin-top:2px;">{escape(proposal.action_name)}</div>
                </div>
                <div style="display:flex;flex-wrap:wrap;gap:6px;align-items:center;">
                    <span style="padding:3px 10px;border-radius:9999px;background:rgba(37,99,235,0.25);color:#22D3EE;border:1px solid rgba(34,211,238,0.40);font-family:'JetBrains Mono',monospace;font-size:11px;font-weight:600;">
                        MCIA SCORE: {proposal.mcia_score:.3f}
                    </span>
                    <span style="padding:3px 10px;border-radius:9999px;background:{urg_bg};color:{urg_fg};border:1px solid {urg_bd};font-size:11px;font-weight:700;text-transform:uppercase;">
                        {escape(proposal.risk_level)} URGENCY
                    </span>
                    {_status_badge_html(proposal.status)}
                </div>
            </div>
            <div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:8px;margin-top:10px;font-family:'JetBrains Mono',monospace;font-size:12px;">
                <span style="color:#22D3EE;">{escape(proposal.customer_id)} · {escape(proposal.segment)} · {escape(mrr_txt)} · Risk: {escape(prob_txt)}</span>
                <span style="color:#A7F3D0;">{escape(cost_txt)}</span>
            </div>
            <p style="margin:10px 0 12px 0;font-size:13px;color:#C3C6D7;line-height:1.45;">
                <strong style="color:#DEE2F2;">Strategy Agent Rationale:</strong> {escape(proposal.rationale)}
                <span style="color:#8D90A0;font-size:11px;"> ({escape(proposal.rationale_provenance)})</span>
            </p>
            <div style="display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;padding:12px;border-radius:8px;background:#1B1F2B;border:1px solid rgba(44,50,66,0.7);">
                <div>
                    <div style="display:flex;justify-content:space-between;font-size:11px;font-weight:600;color:#DEE2F2;margin-bottom:4px;">
                        <span>Money (Cost Rating)</span><span style="font-family:'JetBrains Mono',monospace;color:#22D3EE;">{proposal.money_pct}%</span>
                    </div>
                    <div style="height:6px;border-radius:9999px;background:#303541;overflow:hidden;">
                        <div style="height:100%;width:{proposal.money_pct}%;background:#22D3EE;border-radius:9999px;"></div>
                    </div>
                </div>
                <div>
                    <div style="display:flex;justify-content:space-between;font-size:11px;font-weight:600;color:#DEE2F2;margin-bottom:4px;">
                        <span>Time (Execution Effort)</span><span style="font-family:'JetBrains Mono',monospace;color:#FDE68A;">{proposal.time_pct}%</span>
                    </div>
                    <div style="height:6px;border-radius:9999px;background:#303541;overflow:hidden;">
                        <div style="height:100%;width:{proposal.time_pct}%;background:#F59E0B;border-radius:9999px;"></div>
                    </div>
                </div>
                <div>
                    <div style="display:flex;justify-content:space-between;font-size:11px;font-weight:600;color:#DEE2F2;margin-bottom:4px;">
                        <span>Relationship (Brand Loyalty)</span><span style="font-family:'JetBrains Mono',monospace;color:#A7F3D0;">{proposal.relation_pct}%</span>
                    </div>
                    <div style="height:6px;border-radius:9999px;background:#303541;overflow:hidden;">
                        <div style="height:100%;width:{proposal.relation_pct}%;background:#10B981;border-radius:9999px;"></div>
                    </div>
                </div>
                <div>
                    <div style="display:flex;justify-content:space-between;font-size:11px;font-weight:600;color:#DEE2F2;margin-bottom:4px;">
                        <span>Feasibility (Execution Ease)</span><span style="font-family:'JetBrains Mono',monospace;color:#D0BCFF;">{proposal.feasibility_pct}%</span>
                    </div>
                    <div style="height:6px;border-radius:9999px;background:#303541;overflow:hidden;">
                        <div style="height:100%;width:{proposal.feasibility_pct}%;background:#8B5CF6;border-radius:9999px;"></div>
                    </div>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    checked = False
    if proposal.status == "pending_approval":
        checked = st.checkbox(
            "I have verified customer eligibility and authorized outreach.",
            value=st.session_state.get(f"mcia_chk_{proposal.id}", rank <= 2),
            key=f"mcia_chk_{proposal.id}",
        )
        c_app, c_rej, c_ins = st.columns([1.4, 1.2, 1.0])
        with c_app:
            if st.button(
                "✓ Approve & Resume LangGraph",
                key=f"mcia_app_{proposal.id}",
                type="primary",
                disabled=not (can_approve and checked),
                use_container_width=True,
            ):
                with st.spinner("Resuming LangGraph checkpointer..."):
                    ok, msg = controller.approve_proposal(proposal.id)
                if ok:
                    st.success(msg)
                    st.rerun()
                else:
                    st.error(msg)
        with c_rej:
            if st.button(
                "✕ Reject Recommendation",
                key=f"mcia_rej_{proposal.id}",
                disabled=not can_approve,
                use_container_width=True,
            ):
                with st.spinner("Recording rejection..."):
                    ok, msg = controller.reject_proposal(proposal.id)
                if ok:
                    st.info(msg)
                    st.rerun()
                else:
                    st.error(msg)
        with c_ins:
            if st.button(
                "◎ Inspect Radar" if not is_selected else "● Inspecting",
                key=f"mcia_ins_{proposal.id}",
                use_container_width=True,
            ):
                st.session_state["mcia_selected_proposal_id"] = proposal.id
                st.rerun()
    else:
        c_ins, c_out = st.columns([1.0, 2.2])
        with c_ins:
            if st.button(
                "◎ Inspect Radar" if not is_selected else "● Inspecting",
                key=f"mcia_ins_{proposal.id}",
                use_container_width=True,
            ):
                st.session_state["mcia_selected_proposal_id"] = proposal.id
                st.rerun()
        with c_out:
            if proposal.outcomes:
                latest = proposal.outcomes[0]
                st.caption(
                    f"Latest outcome: **{latest.get('status', 'unknown')}** "
                    f"({format_relative_time(latest.get('feedback_at'))})"
                )
            elif proposal.status in ("approved", "executed"):
                with st.expander("Record Follow-up Outcome", expanded=False):
                    outcome_val = st.selectbox(
                        "Outcome Status",
                        ["retained", "churned", "unknown", "no_response"],
                        key=f"out_status_{proposal.id}",
                    )
                    outcome_note = st.text_input("Notes", key=f"out_notes_{proposal.id}")
                    if st.button("Save Outcome", key=f"out_save_{proposal.id}", type="primary"):
                        ok, msg = controller.record_outcome(
                            proposal.id,
                            outcome_status=outcome_val,
                            notes=outcome_note or None,
                        )
                        if ok:
                            st.success(msg)
                            st.rerun()
                        else:
                            st.error(msg)

    st.markdown("<div style='height:10px;'></div>", unsafe_allow_html=True)
    return checked


def render_retention_actions_page(*, include_sidebar: bool = True) -> None:
    _load_theme_css()
    session.init_session_defaults()

    if not session.is_authenticated():
        st.warning("Authentication required. Please sign in to access Retention Actions.")
        st.stop()

    if include_sidebar:
        render_sidebar()

    token = session.get_access_token()
    controller = RetentionController(RetentionService(APIClient(token=token)))
    roles = session.get_current_roles()
    can_approve = (not roles) or bool(roles & {"APPROVER", "OWNER", "ADMIN"})
    can_edit_weights = (not roles) or bool(roles & {"OWNER", "ADMIN"})

    with st.spinner("Loading MCIA retention proposals and tenant governance metrics..."):
        vm = controller.load_retention_view()

    if vm.unauthorized:
        st.warning("Your session has expired. Please sign in again.")
        session.clear_auth_session()
        st.rerun()

    render_header(
        breadcrumb="Retention Actions",
        api_healthy=vm.health_ok,
        pending_notifications=vm.pending_notifications,
    )

    if vm.error_message:
        if render_error_banner(vm.error_message, retry_key="mcia_retry_banner"):
            st.rerun()

    st.session_state.setdefault("mcia_queue_tab", "all_pending")

    # --- Page Header & Action Buttons ---
    hdr_left, hdr_right = st.columns([2.2, 1.3])
    with hdr_left:
        st.markdown(
            """
            <div>
                <div style="font-size:11px;font-weight:700;letter-spacing:0.8px;color:#22D3EE;text-transform:uppercase;">DECISION SUPPORT &amp; HUMAN APPROVAL</div>
                <h1 style="margin:2px 0 4px 0;font-size:24px;font-weight:600;color:#DEE2F2;">Retention Action Center — Multi-Criteria Optimization (MCIA)</h1>
                <p style="margin:0;font-size:13px;color:#C3C6D7;">Review, evaluate, and approve candidate retention actions ranked by weighted Money, Time, Relationship, and Feasibility utility scores.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

    pending_checked_ids = [
        p.id
        for p in vm.proposals
        if p.status == "pending_approval" and st.session_state.get(f"mcia_chk_{p.id}", False)
    ]

    with hdr_right:
        st.markdown("<div style='height:14px;'></div>", unsafe_allow_html=True)
        b_cal, b_batch = st.columns(2)
        with b_cal:
            if st.button("⚙ Calibrate MCIA Weights", key="mcia_calibrate_btn", use_container_width=True):
                _open_calibrate_weights_dialog(controller, vm.weights, can_edit_weights)
        with b_batch:
            batch_clicked = st.button(
                f"✓ Batch Approve ({len(pending_checked_ids)})",
                key="mcia_batch_approve_btn",
                type="primary",
                disabled=not (can_approve and pending_checked_ids),
                use_container_width=True,
            )

    if batch_clicked and pending_checked_ids:
        with st.spinner(f"Approving {len(pending_checked_ids)} selected proposals..."):
            ok_cnt, fail_cnt, errs = controller.batch_approve(pending_checked_ids)
        if ok_cnt:
            st.success(f"Approved and resumed LangGraph for {ok_cnt} proposal(s).")
        if fail_cnt:
            st.error(f"{fail_cnt} proposal(s) failed: {'; '.join(errs)}")
        st.rerun()

    # --- Active Tenant Weights Banner ---
    norm_w = vm.weights.normalized()
    st.markdown(
        f"""
        <div class="mcia-weights-bar" style="margin:12px 0 16px 0;border:1px solid #2C3242;border-radius:10px;background:#1B1F2B;padding:10px 16px;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;">
            <span style="font-family:'JetBrains Mono',monospace;font-size:12px;color:#C3C6D7;">
                Active Tenant Weights:
                Money (Cost Protection): <strong style="color:#22D3EE;">{norm_w['money'] * 100:.0f}%</strong> |
                Time (Execution Speed): <strong style="color:#F59E0B;">{norm_w['time'] * 100:.0f}%</strong> |
                Relationship (NPS Lift): <strong style="color:#A7F3D0;">{norm_w['relation'] * 100:.0f}%</strong> |
                Feasibility (Ease): <strong style="color:#D0BCFF;">{norm_w['feasibility'] * 100:.0f}%</strong> · Sum = 100%
            </span>
            <span style="display:inline-flex;align-items:center;gap:6px;padding:3px 10px;border-radius:9999px;background:rgba(6,78,59,0.4);color:#A7F3D0;border:1px solid rgba(16,185,129,0.4);font-size:11px;font-weight:600;">
                <span style="width:6px;height:6px;border-radius:9999px;background:#10B981;display:inline-block;"></span> Valid
            </span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # --- 4 Top KPI Summary Cards ---
    def _mcia_kpi(title: str, val: str, val_color: str, sub: str, icon_bg: str, icon_fg: str, svg: str) -> None:
        st.markdown(
            f"""
            <div class="mcia-kpi-card" style="background:#1B1F2B;border:1px solid #2C3242;border-radius:12px;padding:20px;height:142px;display:flex;flex-direction:column;justify-content:space-between;">
                <div style="display:flex;align-items:flex-start;justify-content:space-between;gap:8px;">
                    <div style="min-width:0;">
                        <div style="font-size:12px;font-weight:700;letter-spacing:0.5px;text-transform:uppercase;color:#9CA3AF;white-space:nowrap;">{title}</div>
                        <div style="font-size:30px;font-weight:800;color:{val_color};font-variant-numeric:tabular-nums;margin-top:6px;line-height:1.15;">{val}</div>
                    </div>
                    <div style="width:38px;height:38px;border-radius:8px;background:{icon_bg};color:{icon_fg};display:flex;align-items:center;justify-content:center;flex-shrink:0;">
                        {svg}
                    </div>
                </div>
                <div style="font-size:12.5px;font-weight:700;color:#9CA3AF;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">
                    {sub}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        _mcia_kpi(
            "ACTIONS PENDING REVIEW",
            f"{vm.pending_count} Actions",
            "#FDE68A" if vm.pending_count else "#FFFFFF",
            "Awaiting human-in-the-loop authorization",
            "rgba(120,53,15,0.35)",
            "#F59E0B",
            "<svg width='18' height='18' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2'><circle cx='12' cy='12' r='10'/><polyline points='12 6 12 12 16 14'/></svg>",
        )
    with k2:
        _mcia_kpi(
            "PROTECTED MRR AT STAKE",
            format_currency(vm.protected_mrr_at_stake),
            "#FECACA" if (vm.protected_mrr_at_stake or 0) > 0 else "#FFFFFF",
            "Monthly recurring revenue in pending queue",
            "rgba(127,29,29,0.35)",
            "#EF4444",
            "<svg width='18' height='18' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2'><path d='M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z'/></svg>",
        )
    with k3:
        avg_txt = f"{vm.avg_mcia_score:.2f} / 1.0" if vm.avg_mcia_score is not None else "Unavailable"
        _mcia_kpi(
            "AVERAGE MCIA UTILITY SCORE",
            avg_txt,
            "#22D3EE",
            "Relative action utility across queue",
            "#252A36",
            "#22D3EE",
            "<svg width='18' height='18' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2'><circle cx='12' cy='12' r='10'/><circle cx='12' cy='12' r='6'/><circle cx='12' cy='12' r='2'/></svg>",
        )
    with k4:
        budget_txt = format_currency(vm.required_budget) if vm.required_budget is not None else "Unconfigured"
        _mcia_kpi(
            "REQUIRED BUDGET ALLOCATION",
            budget_txt,
            "#D0BCFF",
            "Direct simulated intervention cost",
            "rgba(125,76,231,0.28)",
            "#D0BCFF",
            "<svg width='18' height='18' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2'><rect x='2' y='5' width='20' height='14' rx='2'/><line x1='2' y1='10' x2='22' y2='10'/></svg>",
        )

    st.markdown("<div style='height:12px;'></div>", unsafe_allow_html=True)

    # --- Queue Filter Tabs & Search Controls ---
    t1, t2, t3, t4 = st.columns(4)
    active_tab = st.session_state["mcia_queue_tab"]
    tab_defs = [
        ("all_pending", f"All Pending ({vm.pending_count})", t1),
        ("critical", f"Critical / High ({vm.critical_pending_count})", t2),
        ("approved", f"Approved & Scheduled ({vm.approved_count})", t3),
        ("rejected", f"Dismissed / Rejected ({vm.rejected_count})", t4),
    ]
    for tab_key, tab_label, col in tab_defs:
        with col:
            if st.button(
                tab_label,
                key=f"mcia_tab_{tab_key}",
                type="primary" if active_tab == tab_key else "secondary",
                use_container_width=True,
            ):
                st.session_state["mcia_queue_tab"] = tab_key
                st.rerun()

    f_search, f_sort, f_min = st.columns([2.2, 1.1, 1.0])
    with f_search:
        search_txt = st.text_input(
            "Filter proposals",
            value=st.session_state.get(state_keys.DASHBOARD_SEARCH_QUERY, ""),
            placeholder="Filter by account ID, action name, segment, or rationale...",
            label_visibility="collapsed",
            key="mcia_search_input",
        )
    with f_sort:
        sort_choice = st.selectbox(
            "Sort proposals",
            [
                ("score_desc", "Highest MCIA Score First"),
                ("risk_desc", "Highest Churn Risk First"),
                ("cost_asc", "Lowest Direct Cost First"),
                ("newest", "Newest First"),
            ],
            format_func=lambda opt: opt[1],
            label_visibility="collapsed",
            key="mcia_sort_select",
        )
    with f_min:
        min_choice = st.selectbox(
            "Minimum MCIA Score",
            [
                (None, "All Utility Scores"),
                (0.0, "≥ 0.00 Utility"),
                (0.20, "≥ 0.20 Utility"),
                (0.40, "≥ 0.40 Utility"),
                (0.60, "≥ 0.60 Utility"),
            ],
            format_func=lambda opt: opt[1],
            label_visibility="collapsed",
            key="mcia_min_score_select",
        )

    filtered_proposals = controller.filter_and_sort_proposals(
        vm.proposals,
        tab=st.session_state["mcia_queue_tab"],
        search=search_txt,
        sort_by=sort_choice[0],
        min_score=min_choice[0],
    )

    if not vm.proposals:
        render_empty_state(
            "No retention recommendations in queue",
            "Run the 5-agent LangGraph workflow from Customers or Causal Explorer to generate MCIA-ranked proposals.",
        )
        return

    # --- Selected Proposal for Radar ---
    selected_id = st.session_state.get("mcia_selected_proposal_id")
    selected_proposal = next((p for p in filtered_proposals if p.id == selected_id), None)
    if selected_proposal is None:
        selected_proposal = filtered_proposals[0] if filtered_proposals else vm.proposals[0]
        st.session_state["mcia_selected_proposal_id"] = selected_proposal.id

    # --- Two-Column Split Layout: Left 60% Proposals Queue + Right 40% Radar & Governance ---
    left_col, right_col = st.columns([1.45, 1.0], gap="large")

    with left_col:
        with st.container(border=True):
            st.markdown(
                """
                <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;border-bottom:1px solid #2C3242;padding-bottom:10px;margin-bottom:12px;">
                    <div>
                        <div style="font-size:18px;font-weight:600;color:#DEE2F2;">Prioritized Action Proposals</div>
                        <div style="font-size:12px;color:#8D90A0;">Select "Inspect Radar" on any proposal to visualize its trade-off profile</div>
                    </div>
                    <span style="display:inline-flex;align-items:center;gap:6px;padding:4px 10px;border-radius:9999px;background:rgba(120,53,15,0.3);border:1px solid rgba(245,158,11,0.4);font-size:11px;font-weight:600;color:#FDE68A;">
                        Awaiting Human Decision
                    </span>
                </div>
                """,
                unsafe_allow_html=True,
            )
            if not filtered_proposals:
                st.info("No proposals match the active tab, search, or minimum utility filter.")
            else:
                for idx, proposal in enumerate(filtered_proposals, start=1):
                    _render_proposal_card(
                        proposal,
                        rank=idx,
                        is_selected=(proposal.id == selected_proposal.id),
                        can_approve=can_approve,
                        controller=controller,
                    )

    with right_col:
        # Card 1: Multi-Criteria Trade-Off Radar
        with st.container(border=True):
            st.markdown(
                f"""
                <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
                    <span style="font-family:'JetBrains Mono',monospace;font-size:12px;color:#22D3EE;">
                        {escape(selected_proposal.customer_id)} ({escape(selected_proposal.segment)})
                    </span>
                    <span style="padding:2px 8px;border-radius:6px;background:rgba(37,99,235,0.25);border:1px solid rgba(59,130,246,0.40);font-size:10px;font-weight:700;color:#B4C5FF;">
                        SELECTED PROPOSAL
                    </span>
                </div>
                <div style="font-size:18px;font-weight:600;color:#DEE2F2;margin-top:4px;">Multi-Criteria Trade-Off Radar</div>
                """,
                unsafe_allow_html=True,
            )
            st.plotly_chart(_build_mcia_radar_figure(selected_proposal), use_container_width=True)
            st.markdown(
                f"""
                <div style="font-family:'JetBrains Mono',monospace;font-size:11px;color:#8D90A0;text-align:center;border-top:1px solid rgba(44,50,66,0.7);padding-top:8px;">
                    Composite utility: {norm_w['relation']:.2f}(R) + {norm_w['feasibility']:.2f}(F) − {norm_w['money']:.2f}(M) − {norm_w['time']:.2f}(T)
                </div>
                """,
                unsafe_allow_html=True,
            )

        # Card 2: Resource Allocation & Outreach Capacity
        budget_cap = 15000.0
        budget_pct = min(100, int(round((vm.allocated_budget / budget_cap) * 100))) if budget_cap > 0 else 0
        cap_pct = min(100, int(round((vm.contact_capacity_pct / 20.0) * 100))) if vm.contact_capacity_pct > 0 else 0

        with st.container(border=True):
            st.markdown(
                f"""
                <div>
                    <div style="font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:0.5px;color:#22D3EE;">CONSTRAINT ENFORCEMENT</div>
                    <div style="font-size:18px;font-weight:600;color:#DEE2F2;margin:2px 0 12px 0;">Resource Allocation &amp; Outreach Capacity</div>
                </div>
                <div style="margin-bottom:12px;">
                    <div style="display:flex;justify-content:space-between;font-size:13px;margin-bottom:4px;">
                        <span style="color:#DEE2F2;">Approved Budget Allocated</span>
                        <span style="font-family:'JetBrains Mono',monospace;color:#A7F3D0;">${vm.allocated_budget:,.0f} / ${budget_cap:,.0f} ({budget_pct}%)</span>
                    </div>
                    <div style="height:8px;border-radius:9999px;background:#303541;overflow:hidden;">
                        <div style="height:100%;width:{budget_pct}%;background:#10B981;border-radius:9999px;"></div>
                    </div>
                    <div style="font-size:11px;color:#8D90A0;margin-top:3px;">Simulated intervention spend across approved actions</div>
                </div>
                <div style="margin-bottom:12px;">
                    <div style="display:flex;justify-content:space-between;font-size:13px;margin-bottom:4px;">
                        <span style="color:#DEE2F2;">Customer Outreach Coverage</span>
                        <span style="font-family:'JetBrains Mono',monospace;color:#22D3EE;">{vm.contact_capacity_pct:.1f}% of {vm.total_customers:,} accounts</span>
                    </div>
                    <div style="height:8px;border-radius:9999px;background:#303541;overflow:hidden;">
                        <div style="height:100%;width:{cap_pct}%;background:#22D3EE;border-radius:9999px;"></div>
                    </div>
                    <div style="font-size:11px;color:#8D90A0;margin-top:3px;">Active outreach queue vs 20.0% target threshold</div>
                </div>
                <div style="padding:10px 12px;border-radius:8px;background:rgba(37,99,235,0.14);border:1px solid rgba(59,130,246,0.30);font-size:12px;color:#C3C6D7;">
                    Approved actions automatically resume the LangGraph SQLite checkpointer and log to the immutable audit ledger.
                </div>
                """,
                unsafe_allow_html=True,
            )

        # Card 3: Role-Based Approver Authentication
        user = session.get_current_user()
        full_name = user.get("full_name") or user.get("email") or "Authenticated User"
        role_text = ", ".join(sorted(roles)) if roles else "Authorized User"
        auth_badge = "✓ Verified" if can_approve else "Read Only"
        auth_bg = "rgba(6,78,59,0.4)" if can_approve else "rgba(120,53,15,0.35)"
        auth_fg = "#A7F3D0" if can_approve else "#FDE68A"
        auth_bd = "rgba(16,185,129,0.4)" if can_approve else "rgba(245,158,11,0.4)"

        with st.container(border=True):
            st.markdown(
                f"""
                <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;">
                    <div style="display:flex;align-items:center;gap:12px;min-width:0;">
                        <span style="width:40px;height:40px;border-radius:9999px;background:#2563EB;color:#EEEFFF;display:inline-flex;align-items:center;justify-content:center;font-weight:700;font-size:13px;flex-shrink:0;">
                            {escape(_initials(full_name))}
                        </span>
                        <div style="min-width:0;">
                            <div style="font-size:15px;font-weight:600;color:#DEE2F2;">{escape(full_name)}</div>
                            <div style="font-size:12px;color:#8D90A0;">{escape(role_text)}</div>
                        </div>
                    </div>
                    <span style="padding:4px 10px;border-radius:9999px;background:{auth_bg};color:{auth_fg};border:1px solid {auth_bd};font-size:11px;font-weight:600;white-space:nowrap;">
                        {escape(auth_badge)}
                    </span>
                </div>
                """,
                unsafe_allow_html=True,
            )

    # --- Footer Status Bar ---
    st.markdown(
        """
        <div class="mcia-footer-bar" style="margin-top:14px;border:1px solid #2C3242;border-radius:8px;background:#1B1F2B;padding:10px 14px;display:flex;justify-content:space-between;flex-wrap:wrap;gap:8px;font-family:'JetBrains Mono',monospace;font-size:12px;color:#8D90A0;">
            <span>AURA MCIA Engine v1.0 · Connected to LangGraph SQLite Checkpointer · Idempotent simulation dispatch active.</span>
            <span style="color:#A7F3D0;">Human-in-the-loop gate enforced</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    render_retention_actions_page(include_sidebar=True)
