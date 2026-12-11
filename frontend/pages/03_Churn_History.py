"""AURA Churn History & Retention Activity Ledger (MVC View)."""
import csv
import io
import json
import math
from html import escape
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from frontend.components.header import render_header
from frontend.components.loading_states import render_empty_state, render_error_banner
from frontend.components.sidebar import render_sidebar
from frontend.controllers.churn_controller import ChurnController
from frontend.models.churn_models import LedgerEntry
from frontend.services.api_client import APIClient
from frontend.services.churn_service import ChurnService
from frontend.state import session
from frontend.utils.formatters import format_int, format_percent, format_relative_time


def _load_theme_css() -> None:
    css_path = Path(__file__).resolve().parents[1] / "assets" / "styles" / "theme.css"
    theme_css = css_path.read_text(encoding="utf-8") if css_path.exists() else ""

    churn_css = """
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

        /* 5. Hover / Toggle Effects on KPI Cards, Event Cards & Buttons */
        .ch-kpi-card {
            transition: transform 180ms cubic-bezier(0.2, 0, 0, 1), border-color 180ms ease, box-shadow 180ms ease !important;
        }
        .ch-kpi-card:hover {
            transform: translateY(-2px) !important;
            border-color: #3B82F6 !important;
            box-shadow: 0 8px 22px rgba(37, 99, 235, 0.16) !important;
        }
        .ch-event-card {
            transition: transform 160ms ease, border-color 160ms ease, background-color 160ms ease !important;
        }
        .ch-event-card:hover {
            border-color: #22D3EE !important;
            background-color: #1D2333 !important;
            transform: translateX(2px) !important;
        }

        /* 6. Top Action Buttons (Download CSV, Export JSON, Refresh, Record Outcome) */
        [data-testid="stDownloadButton"] button,
        .st-key-ch_refresh_btn button {
            background-color: #1B1F2B !important;
            color: #DEE2F2 !important;
            border: 1px solid #2C3242 !important;
            border-radius: 8px !important;
            min-height: 40px !important;
            font-size: 13px !important;
            transition: all 150ms ease !important;
        }
        [data-testid="stDownloadButton"] button:hover:not(:disabled),
        .st-key-ch_refresh_btn button:hover {
            border-color: #22D3EE !important;
            color: #FFFFFF !important;
            background-color: #222838 !important;
            transform: translateY(-1px) !important;
        }
        .st-key-ch_open_outcome_btn button,
        [data-testid="stFormSubmitButton"] button {
            background: linear-gradient(135deg, #2563EB 0%, #1D4ED8 100%) !important;
            color: #FFFFFF !important;
            border: 1px solid rgba(34, 211, 238, 0.45) !important;
            border-radius: 8px !important;
            min-height: 40px !important;
            font-size: 13.5px !important;
            transition: all 150ms ease !important;
        }
        .st-key-ch_open_outcome_btn button:hover,
        [data-testid="stFormSubmitButton"] button:hover {
            background: linear-gradient(135deg, #3B82F6 0%, #2563EB 100%) !important;
            box-shadow: 0 6px 20px rgba(37, 99, 235, 0.35) !important;
            transform: translateY(-1px) !important;
        }

        /* 7. Filter Bar Inputs & Dropdowns */
        .st-key-ch_search_input input {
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
        .st-key-ch_cat_input div[data-baseweb="select"] > div,
        .st-key-ch_hor_input div[data-baseweb="select"] > div,
        .st-key-ch_out_input div[data-baseweb="select"] > div,
        .st-key-ch_actor_disabled_select div[data-baseweb="select"] > div,
        .st-key-ch_page_size_select div[data-baseweb="select"] > div {
            background-color: #171B27 !important;
            border: 1px solid #2C3242 !important;
            border-radius: 8px !important;
            min-height: 38px !important;
            color: #DEE2F2 !important;
        }

        /* 8. Stream Card Action Buttons & Pagination Buttons */
        [class*="st-key-ch_inspect_"] button {
            background-color: #1B1F2B !important;
            color: #DEE2F2 !important;
            border: 1px solid #2C3242 !important;
            border-radius: 6px !important;
            font-size: 12px !important;
            min-height: 32px !important;
            transition: all 150ms ease !important;
        }
        [class*="st-key-ch_inspect_"] button:hover {
            border-color: #22D3EE !important;
            color: #22D3EE !important;
            background-color: rgba(34, 211, 238, 0.10) !important;
        }
        [class*="st-key-ch_rec_out_"] button {
            background: rgba(37, 99, 235, 0.25) !important;
            color: #B4C5FF !important;
            border: 1px solid rgba(59, 130, 246, 0.45) !important;
            border-radius: 6px !important;
            font-size: 12px !important;
            min-height: 32px !important;
            transition: all 150ms ease !important;
        }
        [class*="st-key-ch_rec_out_"] button:hover {
            background: #2563EB !important;
            color: #FFFFFF !important;
        }
        .st-key-ch_prev_page button,
        .st-key-ch_next_page button {
            background-color: #171B27 !important;
            border: 1px solid #2C3242 !important;
            color: #DEE2F2 !important;
            border-radius: 8px !important;
            min-height: 36px !important;
        }
        .st-key-ch_prev_page button:disabled,
        .st-key-ch_next_page button:disabled {
            opacity: 0.35 !important;
        }
    """
    st.markdown(f"<style>\n{theme_css}\n{churn_css}\n</style>", unsafe_allow_html=True)


def _status_badge_style(status: str) -> tuple[str, str, str]:
    st_up = (status or "").upper()
    if st_up in ("EXECUTED", "COMPLETED", "SUCCESS", "RETAINED", "APPROVED"):
        return "rgba(6,78,59,0.40)", "#A7F3D0", "rgba(16,185,129,0.45)"
    if st_up in ("REJECTED", "FAILED", "EXECUTION_FAILED", "CHURNED"):
        return "rgba(127,29,29,0.40)", "#FECACA", "rgba(239,68,68,0.45)"
    if st_up in ("PENDING_APPROVAL", "PENDING", "RUNNING"):
        return "rgba(120,53,15,0.40)", "#FDE68A", "rgba(245,158,11,0.45)"
    return "rgba(37,99,235,0.22)", "#B4C5FF", "rgba(59,130,246,0.40)"


def _category_accent(category: str) -> str:
    return {
        "Action Dispatch": "#10B981",
        "Human Approval": "#22D3EE",
        "Rejection": "#EF4444",
        "Workflow Run": "#8B5CF6",
        "Outcome Observed": "#10B981",
    }.get(category, "#3B82F6")


def _entries_to_csv(entries: list[LedgerEntry]) -> str:
    buf = io.StringIO()
    writer = csv.DictWriter(
        buf,
        fieldnames=[
            "entry_id",
            "source_type",
            "category",
            "title",
            "status",
            "customer_id",
            "workflow_id",
            "recommendation_id",
            "execution_id",
            "timestamp",
            "summary",
        ],
    )
    writer.writeheader()
    for e in entries:
        writer.writerow(
            {
                "entry_id": e.entry_id,
                "source_type": e.source_type,
                "category": e.category,
                "title": e.title,
                "status": e.status,
                "customer_id": e.customer_id or "",
                "workflow_id": e.workflow_id or "",
                "recommendation_id": e.recommendation_id or "",
                "execution_id": e.execution_id or "",
                "timestamp": e.timestamp,
                "summary": e.summary,
            }
        )
    return buf.getvalue()


def _entries_to_json(entries: list[LedgerEntry]) -> str:
    return json.dumps([e.model_dump() for e in entries], indent=2, default=str)


def _render_outcome_donut(recorded_outcomes: dict[str, int]) -> None:
    counts = {
        "Retained": int(recorded_outcomes.get("retained", 0)),
        "Churned": int(recorded_outcomes.get("churned", 0)),
        "Unknown": int(recorded_outcomes.get("unknown", 0)),
        "No Response": int(recorded_outcomes.get("no_response", 0)),
    }
    total = sum(counts.values())
    if total <= 0:
        render_empty_state(
            "No observed outcomes yet",
            "Outcome Verification Summary populates automatically once follow-ups are recorded.",
        )
        return

    labels = list(counts.keys())
    values = list(counts.values())
    colors = ["#10B981", "#EF4444", "#F59E0B", "#3B82F6"]

    fig = go.Figure(
        data=[
            go.Pie(
                labels=labels,
                values=values,
                hole=0.68,
                marker={"colors": colors, "line": {"color": "#1B1F2B", "width": 2}},
                textinfo="none",
                hovertemplate="%{label}: %{value:,} (%{percent})<extra></extra>",
            )
        ]
    )
    fig.update_layout(
        margin={"l": 0, "r": 0, "t": 0, "b": 0},
        height=190,
        showlegend=False,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        annotations=[
            {
                "text": f"<b>{total:,}</b><br><span style='font-size:10px;color:#8D90A0'>RECORDED</span>",
                "x": 0.5,
                "y": 0.5,
                "font": {"size": 18, "color": "#DEE2F2"},
                "showarrow": False,
            }
        ],
    )

    c_chart, c_leg = st.columns([1.0, 1.15])
    with c_chart:
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
    with c_leg:
        for label, color in zip(labels, colors):
            val = counts[label]
            pct = (val / total) * 100.0
            st.markdown(
                f"""
                <div style="display:flex;justify-content:space-between;align-items:center;padding:5px 0;border-bottom:1px solid rgba(44,50,66,0.5);">
                    <span style="display:inline-flex;align-items:center;gap:7px;font-size:12px;color:#DEE2F2;">
                        <span style="width:9px;height:9px;border-radius:9999px;background:{color};display:inline-block;"></span>
                        {escape(label)}
                    </span>
                    <span style="font-family:'JetBrains Mono',monospace;font-size:12px;color:#C3C6D7;">{pct:.1f}% ({val:,})</span>
                </div>
                """,
                unsafe_allow_html=True,
            )


def render_churn_history_page(*, include_sidebar: bool = True) -> None:
    _load_theme_css()
    session.init_session_defaults()

    if not session.is_authenticated():
        st.warning("Authentication required. Please sign in to access Churn History.")
        st.stop()

    if include_sidebar:
        render_sidebar()

    token = session.get_access_token()
    controller = ChurnController(ChurnService(APIClient(token=token)))
    roles = session.get_current_roles()

    st.session_state.setdefault("ch_search", "")
    st.session_state.setdefault("ch_category", "All Events")
    st.session_state.setdefault("ch_horizon", "All Time")
    st.session_state.setdefault("ch_outcome", "All Outcomes")
    st.session_state.setdefault("ch_page_num", 1)
    st.session_state.setdefault("ch_page_size", 10)
    st.session_state.setdefault("ch_selected_entry_id", None)
    st.session_state.setdefault("ch_show_outcome_panel", False)
    st.session_state.setdefault("ch_outcome_exec_id", None)

    with st.spinner("Loading tenant audit & retention ledger..."):
        vm = controller.load_history_view(fetch_limit=200)

    if vm.unauthorized:
        st.warning("Your session has expired. Please sign in again.")
        session.clear_auth_session()
        st.rerun()

    rec_dist = vm.overview.recommendation_status_distribution if vm.overview else {}
    pending_count = rec_dist.get("pending_approval") if vm.overview else None
    render_header(
        breadcrumb="Churn History",
        api_healthy=vm.health_ok,
        pending_notifications=pending_count,
    )

    if vm.error_message:
        if render_error_banner(vm.error_message, retry_key="ch_retry_banner"):
            st.rerun()

    # Apply client-side filtering across fetched real records
    filtered_entries = controller.filter_entries(
        vm.entries,
        search=st.session_state["ch_search"],
        category=st.session_state["ch_category"],
        outcome_filter=st.session_state["ch_outcome"],
        horizon=st.session_state["ch_horizon"],
    )

    # --- Top Heading & Export / Record Outcome Controls ---
    h_left, h_right = st.columns([2.2, 2.2], vertical_alignment="bottom")
    with h_left:
        st.markdown(
            """
            <div>
                <div style="font-size:11.5px;font-weight:700;letter-spacing:0.8px;color:#22D3EE;text-transform:uppercase;">AUDIT &amp; GOVERNANCE</div>
                <h1 style="margin:2px 0 4px 0;font-size:28px;font-weight:800;color:#FFFFFF;">Churn History &amp; Retention Activity Ledger</h1>
                <p style="margin:0;font-size:14px;font-weight:600;color:#94A3B8;">Immutable audit trail of ML predictions, multi-agent runs, human approvals, simulated action dispatches, and real-world outcomes.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with h_right:
        b1, b2, b3, b4 = st.columns([1.25, 1.25, 0.55, 1.45], gap="small")
        with b1:
            st.download_button(
                "Download Audit CSV",
                data=_entries_to_csv(filtered_entries),
                file_name="aura_churn_history_ledger.csv",
                mime="text/csv",
                use_container_width=True,
                disabled=not bool(filtered_entries),
                key="ch_export_csv_btn",
            )
        with b2:
            st.download_button(
                "Export JSON Stream",
                data=_entries_to_json(filtered_entries),
                file_name="aura_churn_history_ledger.json",
                mime="application/json",
                use_container_width=True,
                disabled=not bool(filtered_entries),
                key="ch_export_json_btn",
            )
        with b3:
            if st.button("↻", help="Refresh activity ledger", use_container_width=True, key="ch_refresh_btn"):
                st.rerun()
        with b4:
            if st.button("＋ Record Observed Outcome", type="primary", use_container_width=True, key="ch_open_outcome_btn"):
                st.session_state["ch_show_outcome_panel"] = True

    st.markdown("<div style='height: 10px;'></div>", unsafe_allow_html=True)

    # --- 4 KPI Summary Cards (Calculated Strictly from Backend Responses) ---
    overview = vm.overview
    approved_or_executed = int(rec_dist.get("approved", 0)) + int(rec_dist.get("executed", 0))
    rejected_count = int(rec_dist.get("rejected", 0))
    pending_approval = int(rec_dist.get("pending_approval", 0))
    decided_total = approved_or_executed + rejected_count

    recorded_outcomes = overview.recorded_outcomes if overview else {}
    total_outcomes = sum(int(v) for v in recorded_outcomes.values())
    retained_outcomes = int(recorded_outcomes.get("retained", 0))
    retention_rate_val = (retained_outcomes / total_outcomes * 100.0) if total_outcomes > 0 else None

    def _ch_kpi(title: str, val: str, val_color: str, sub: str, icon_bg: str, icon_fg: str, svg: str) -> None:
        st.markdown(
            f"""
            <div class="ch-kpi-card" style="background:#1B1F2B;border:1px solid #2C3242;border-radius:12px;padding:20px;height:140px;display:flex;flex-direction:column;justify-content:space-between;">
                <div style="display:flex;align-items:flex-start;justify-content:space-between;gap:8px;">
                    <div style="min-width:0;">
                        <div style="font-size:12px;font-weight:700;letter-spacing:0.5px;text-transform:uppercase;color:#9CA3AF;white-space:nowrap;">{title}</div>
                        <div style="font-size:32px;font-weight:800;color:{val_color};font-variant-numeric:tabular-nums;margin-top:6px;line-height:1.15;">{val}</div>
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
        _ch_kpi(
            "TOTAL RECORDED EVENTS",
            format_int(vm.audit_page.total),
            "#FFFFFF",
            f"{len(vm.entries)} unified rows loaded",
            "#252A36",
            "#3B82F6",
            "<svg width='18' height='18' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2'><path d='M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z'/><polyline points='14 2 14 8 20 8'/><line x1='16' y1='13' x2='8' y2='13'/><line x1='16' y1='17' x2='8' y2='17'/></svg>",
        )
    with k2:
        exec_total = overview.simulated_executions if overview else vm.interventions_page.total
        _ch_kpi(
            "INTERVENTIONS DISPATCHED",
            format_int(exec_total),
            "#D0BCFF",
            "Simulated retention actions executed",
            "rgba(125,76,231,0.28)",
            "#D0BCFF",
            "<svg width='18' height='18' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2'><line x1='22' y1='2' x2='11' y2='13'/><polygon points='22 2 15 22 11 13 2 9 22 2'/></svg>",
        )
    with k3:
        _ch_kpi(
            "HUMAN APPROVALS ISSUED",
            format_int(decided_total),
            "#22D3EE",
            f"{approved_or_executed} approved/exec · {rejected_count} rejected · {pending_approval} pending",
            "#252A36",
            "#22D3EE",
            "<svg width='18' height='18' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2'><path d='M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z'/><path d='m9 12 2 2 4-4'/></svg>",
        )
    with k4:
        _ch_kpi(
            "VERIFIED RETENTION RATE",
            format_percent(retention_rate_val) if retention_rate_val is not None else "No data",
            "#A7F3D0" if retention_rate_val else "#FFFFFF",
            f"{retained_outcomes} retained / {total_outcomes} outcomes",
            "rgba(6,78,59,0.35)",
            "#10B981",
            "<svg width='18' height='18' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2'><circle cx='12' cy='12' r='10'/><path d='m9 12 2 2 4-4'/></svg>",
        )

    st.markdown("<div style='height: 10px;'></div>", unsafe_allow_html=True)

    # --- Filter & Search Control Bar ---
    with st.container(border=True):
        f1, f2, f3, f4, f5 = st.columns([2.1, 1.15, 0.95, 1.15, 1.2])
        with f1:
            search_in = st.text_input(
                "Search ledger",
                value=st.session_state["ch_search"],
                placeholder="Search Customer ID, Action, Run ID, or Event ID...",
                label_visibility="collapsed",
                key="ch_search_input",
            )
        with f2:
            cat_opts = [
                "All Events",
                "Action Dispatch",
                "Human Approval",
                "Rejection",
                "Workflow Run",
                "Outcome Observed",
                "Audit & System",
            ]
            cat_in = st.selectbox(
                "Category",
                cat_opts,
                index=cat_opts.index(st.session_state["ch_category"]) if st.session_state["ch_category"] in cat_opts else 0,
                label_visibility="collapsed",
                key="ch_cat_input",
            )
        with f3:
            hor_opts = ["All Time", "Today", "7D", "30D", "90D"]
            hor_in = st.selectbox(
                "Horizon",
                hor_opts,
                index=hor_opts.index(st.session_state["ch_horizon"]) if st.session_state["ch_horizon"] in hor_opts else 0,
                label_visibility="collapsed",
                key="ch_hor_input",
            )
        with f4:
            out_opts = [
                "All Outcomes",
                "Executed / Success",
                "Approved",
                "Pending Approval",
                "Rejected",
                "Retained",
                "Churned",
                "Unknown",
                "No Response",
                "Failed",
            ]
            out_in = st.selectbox(
                "Outcome",
                out_opts,
                index=out_opts.index(st.session_state["ch_outcome"]) if st.session_state["ch_outcome"] in out_opts else 0,
                label_visibility="collapsed",
                key="ch_out_input",
            )
        with f5:
            st.selectbox(
                "Actor",
                ["All Actors (API omits actor)"],
                disabled=True,
                label_visibility="collapsed",
                key="ch_actor_disabled_select",
                help="GET /api/audit does not return user_id or actor names on list endpoints.",
            )

        if (
            search_in != st.session_state["ch_search"]
            or cat_in != st.session_state["ch_category"]
            or hor_in != st.session_state["ch_horizon"]
            or out_in != st.session_state["ch_outcome"]
        ):
            st.session_state["ch_search"] = search_in
            st.session_state["ch_category"] = cat_in
            st.session_state["ch_horizon"] = hor_in
            st.session_state["ch_outcome"] = out_in
            st.session_state["ch_page_num"] = 1
            st.rerun()

    st.markdown("<div style='height: 10px;'></div>", unsafe_allow_html=True)

    # --- Two-Column Split Layout: Left Interactive Feed + Right Analytics & Inspector ---
    col_feed, col_right = st.columns([1.62, 1.0], gap="medium")

    with col_feed:
        with st.container(border=True):
            sh1, sh2 = st.columns([2.2, 1.0])
            with sh1:
                st.markdown("#### System Event Stream")
                st.caption("Ordered newest-first across workflow runs, recommendations, approvals, dispatches, outcomes & audit logs.")
            with sh2:
                st.markdown(
                    """
                    <div style="display:flex;justify-content:flex-end;padding-top:6px;">
                        <span style="display:inline-flex;align-items:center;gap:6px;padding:4px 10px;border-radius:9999px;background:rgba(37,99,235,0.18);border:1px solid rgba(59,130,246,0.40);font-size:11px;font-weight:600;color:#B4C5FF;">
                            HTTP Snapshot · Manual Refresh
                        </span>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

            total_matching = len(filtered_entries)
            page_size = int(st.session_state["ch_page_size"])
            total_pages = max(1, math.ceil(total_matching / page_size))
            page_num = min(max(1, int(st.session_state["ch_page_num"])), total_pages)
            st.session_state["ch_page_num"] = page_num
            start_idx = (page_num - 1) * page_size
            page_entries = filtered_entries[start_idx : start_idx + page_size]

            if not page_entries:
                render_empty_state(
                    "No matching ledger events",
                    "Try clearing search/filter criteria or run a customer analysis first.",
                )
            else:
                if st.session_state["ch_selected_entry_id"] not in {e.entry_id for e in filtered_entries}:
                    st.session_state["ch_selected_entry_id"] = page_entries[0].entry_id

                category_icon_map = {
                    "Action Dispatch": ("rgba(6,78,59,0.35)", "#10B981", "rgba(16,185,129,0.40)", "<svg width='16' height='16' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2'><line x1='22' y1='2' x2='11' y2='13'/><polygon points='22 2 15 22 11 13 2 9 22 2'/></svg>"),
                    "Human Approval": ("rgba(37,99,235,0.25)", "#22D3EE", "rgba(34,211,238,0.40)", "<svg width='16' height='16' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2'><path d='M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z'/><path d='m9 12 2 2 4-4'/></svg>"),
                    "Rejection": ("rgba(127,29,29,0.35)", "#FECACA", "rgba(239,68,68,0.40)", "<svg width='16' height='16' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2'><circle cx='12' cy='12' r='10'/><line x1='15' y1='9' x2='9' y2='15'/><line x1='9' y1='9' x2='15' y2='15'/></svg>"),
                    "Workflow Run": ("rgba(125,76,231,0.28)", "#D0BCFF", "rgba(139,92,246,0.40)", "<svg width='16' height='16' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2'><rect x='4' y='8' width='16' height='12' rx='2'/><path d='M12 8V4H8'/></svg>"),
                    "Outcome Observed": ("rgba(6,78,59,0.35)", "#10B981", "rgba(16,185,129,0.40)", "<svg width='16' height='16' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2'><circle cx='12' cy='12' r='10'/><path d='m9 12 2 2 4-4'/></svg>"),
                }

                for entry in page_entries:
                    is_selected = st.session_state["ch_selected_entry_id"] == entry.entry_id
                    border_col = "rgba(34,211,238,0.55)" if is_selected else "#2C3242"
                    accent = _category_accent(entry.category)
                    bg, fg, b_col = _status_badge_style(entry.status)
                    ic_bg, ic_fg, ic_br, ic_svg = category_icon_map.get(
                        entry.category,
                        ("rgba(37,99,235,0.22)", "#B4C5FF", "rgba(59,130,246,0.40)", "<svg width='16' height='16' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2'><circle cx='12' cy='12' r='10'/></svg>"),
                    )
                    rel_time = format_relative_time(entry.timestamp)
                    cust_str = escape(entry.customer_id) if entry.customer_id else "Tenant-wide / N/A"
                    wf_str = f" · Run {escape(entry.workflow_id[:8])}" if entry.workflow_id else ""

                    st.markdown(
                        f"""
                        <div class="ch-event-card" style="border:1px solid {border_col};border-left:3px solid {accent};border-radius:10px;background:#171B27;padding:14px 16px;margin-bottom:6px;">
                            <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:10px;">
                                <div style="display:flex;align-items:center;gap:10px;">
                                    <span style="width:34px;height:34px;border-radius:8px;background:{ic_bg};color:{ic_fg};border:1px solid {ic_br};display:inline-flex;align-items:center;justify-content:center;flex-shrink:0;">{ic_svg}</span>
                                    <div>
                                        <div style="font-size:14.5px;font-weight:800;color:#FFFFFF;">{escape(entry.title)}</div>
                                        <div style="font-family:'JetBrains Mono',monospace;font-size:11.5px;font-weight:600;color:#8D90A0;margin-top:2px;">
                                            {escape(entry.timestamp[:19].replace('T', ' '))} ({escape(rel_time)}) · Event ID: {escape(entry.entry_id[:18])}
                                        </div>
                                    </div>
                                </div>
                                <span style="display:inline-flex;align-items:center;padding:3px 10px;border-radius:9999px;background:{bg};color:{fg};border:1px solid {b_col};font-size:10.5px;font-weight:800;letter-spacing:0.4px;white-space:nowrap;">
                                    {escape(entry.status)}
                                </span>
                            </div>
                            <div style="padding-left:44px;margin-top:8px;">
                                <div style="font-family:'JetBrains Mono',monospace;font-size:12px;font-weight:700;color:#22D3EE;">
                                    {cust_str}{wf_str} · {escape(entry.category)}
                                </div>
                                <div style="font-size:13px;font-weight:500;color:#C3C6D7;margin-top:4px;line-height:1.45;">
                                    {escape(entry.summary[:220])}
                                </div>
                            </div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

                    a_col1, a_col2, _ = st.columns([1.15, 1.15, 2.0])
                    with a_col1:
                        if st.button("View Execution Trace", key=f"ch_inspect_{entry.entry_id}", use_container_width=True):
                            st.session_state["ch_selected_entry_id"] = entry.entry_id
                            st.rerun()
                    with a_col2:
                        if entry.execution_id:
                            if st.button("Record Outcome", key=f"ch_rec_out_{entry.entry_id}", use_container_width=True):
                                st.session_state["ch_show_outcome_panel"] = True
                                st.session_state["ch_outcome_exec_id"] = entry.execution_id
                                st.rerun()

            # Pagination Bar
            st.markdown("<hr style='border-color:#2C3242;margin:10px 0;'>", unsafe_allow_html=True)
            p1, p2, p3, p4 = st.columns([1.6, 0.9, 0.8, 0.8])
            with p1:
                show_from = start_idx + 1 if total_matching > 0 else 0
                show_to = min(start_idx + page_size, total_matching)
                st.caption(f"Showing {show_from}-{show_to} of {total_matching} matching entries (Page {page_num}/{total_pages})")
            with p2:
                sz = st.selectbox(
                    "Per page",
                    [10, 20, 50],
                    index=[10, 20, 50].index(page_size) if page_size in (10, 20, 50) else 0,
                    label_visibility="collapsed",
                    key="ch_page_size_select",
                )
                if sz != page_size:
                    st.session_state["ch_page_size"] = sz
                    st.session_state["ch_page_num"] = 1
                    st.rerun()
            with p3:
                if st.button("Previous", disabled=page_num <= 1, use_container_width=True, key="ch_prev_page"):
                    st.session_state["ch_page_num"] = page_num - 1
                    st.rerun()
            with p4:
                if st.button("Next", disabled=page_num >= total_pages, use_container_width=True, key="ch_next_page"):
                    st.session_state["ch_page_num"] = page_num + 1
                    st.rerun()

    # --- RIGHT COLUMN: Outcome Verification + Inspector + Outcome Recording ---
    with col_right:
        with st.container(border=True):
            st.markdown(
                """
                <div>
                    <div style="font-size:11px;font-weight:700;letter-spacing:0.6px;color:#22D3EE;text-transform:uppercase;">FOLLOW-UP VERIFICATION</div>
                    <h4 style="margin:2px 0 8px 0;color:#DEE2F2;">Outcome Verification Summary</h4>
                </div>
                """,
                unsafe_allow_html=True,
            )
            _render_outcome_donut(recorded_outcomes)
            if overview and overview.retention_claim:
                st.caption(overview.retention_claim)

        st.markdown("<div style='height: 10px;'></div>", unsafe_allow_html=True)

        # Card 2: Event Deep-Dive Inspector
        selected_entry = next(
            (e for e in filtered_entries if e.entry_id == st.session_state["ch_selected_entry_id"]),
            filtered_entries[0] if filtered_entries else None,
        )
        with st.container(border=True):
            st.markdown(
                """
                <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:4px;">
                    <span style="font-size:18px;font-weight:800;color:#FFFFFF;">Event Deep-Dive Inspector</span>
                    <span style="padding:2px 8px;border-radius:6px;background:rgba(37,99,235,0.22);border:1px solid rgba(59,130,246,0.40);font-size:10px;font-weight:800;color:#B4C5FF;text-transform:uppercase;">IMMUTABLE LEDGER</span>
                </div>
                """,
                unsafe_allow_html=True,
            )
            if selected_entry is None:
                render_empty_state("No event selected", "Select an event from the stream to inspect its backend payload.")
            else:
                wf_detail, rec_detail = controller.inspect_entry_details(selected_entry)
                reviewer_id = None
                if isinstance(rec_detail, dict) and isinstance(rec_detail.get("approval"), dict):
                    reviewer_id = rec_detail["approval"].get("reviewer_id")

                actor_display = reviewer_id if reviewer_id else "Unavailable (omitted by /api/audit)"
                hash_display = "Unavailable (not generated by backend)"

                st.markdown(
                    f"""
                    <div style="font-family:'JetBrains Mono',monospace;font-size:12px;font-weight:700;color:#22D3EE;margin-bottom:10px;">
                        {escape(selected_entry.entry_id)}
                    </div>
                    <div style="font-size:12.5px;border-top:1px solid #2C3242;padding-top:6px;margin-bottom:10px;">
                        <div style="display:flex;justify-content:space-between;padding:6px 0;border-bottom:1px solid rgba(44,50,66,0.5);">
                            <span style="color:#8D90A0;">Event Hash</span>
                            <span style="color:#C3C6D7;font-family:'JetBrains Mono',monospace;">{escape(hash_display)}</span>
                        </div>
                        <div style="display:flex;justify-content:space-between;padding:6px 0;border-bottom:1px solid rgba(44,50,66,0.5);">
                            <span style="color:#8D90A0;">Actor / Reviewer</span>
                            <span style="color:#C3C6D7;font-family:'JetBrains Mono',monospace;">{escape(str(actor_display))}</span>
                        </div>
                        <div style="display:flex;justify-content:space-between;padding:6px 0;border-bottom:1px solid rgba(44,50,66,0.5);">
                            <span style="color:#8D90A0;">Target Customer</span>
                            <span style="color:#FFFFFF;font-family:'JetBrains Mono',monospace;">{escape(selected_entry.customer_id or 'N/A')}</span>
                        </div>
                        <div style="display:flex;justify-content:space-between;padding:6px 0;">
                            <span style="color:#8D90A0;">Associated Workflow</span>
                            <span style="color:#22D3EE;font-family:'JetBrains Mono',monospace;">{escape(selected_entry.workflow_id or 'None')}</span>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

                if isinstance(wf_detail, dict) and wf_detail.get("agent_executions"):
                    st.markdown("**5-Agent Workflow Trace**")
                    trace_df = pd.DataFrame(
                        [
                            {
                                "Agent": a.get("agent"),
                                "Status": a.get("status"),
                                "Error": a.get("error") or "-",
                            }
                            for a in wf_detail["agent_executions"]
                        ]
                    )
                    st.dataframe(trace_df, use_container_width=True, hide_index=True)

                st.markdown("**Backend Payload**")
                st.code(json.dumps(selected_entry.payload, indent=2, default=str), language="json")

        st.markdown("<div style='height: 10px;'></div>", unsafe_allow_html=True)

        # Card 3: Record Observed Outcome (Real POST /api/interventions/{id}/outcome)
        with st.container(border=True):
            st.markdown("#### Record Observed Outcome")
            can_record = (not roles) or bool(roles & {"ANALYST", "APPROVER", "OWNER", "ADMIN"})
            executions = vm.interventions_page.items

            if not can_record:
                st.warning("Your role does not permit recording intervention outcomes (requires ANALYST, APPROVER, OWNER, or ADMIN).")
            elif not executions:
                render_empty_state(
                    "No simulated executions yet",
                    "Approve a recommendation first to create an execution record before recording outcomes.",
                )
            else:
                exec_options = [item.execution_id for item in executions]
                default_exec_idx = 0
                preselected = st.session_state.get("ch_outcome_exec_id")
                if preselected in exec_options:
                    default_exec_idx = exec_options.index(preselected)

                exec_map = {item.execution_id: item for item in executions}
                selected_exec_id = st.selectbox(
                    "Executed Intervention",
                    exec_options,
                    index=default_exec_idx,
                    format_func=lambda eid: (
                        f"{exec_map[eid].action_name or 'Action'} · "
                        f"{exec_map[eid].customer_id or 'Unknown'} · {eid[:8]}"
                    ),
                    key="ch_outcome_target_select",
                )

                with st.form("ch_record_outcome_form"):
                    outcome_status = st.selectbox(
                        "Observed Status",
                        ["retained", "churned", "unknown", "no_response"],
                        format_func=lambda s: {
                            "retained": "retained — Customer Retained",
                            "churned": "churned — Customer Churned",
                            "unknown": "unknown — Pending / Unknown",
                            "no_response": "no_response — No Customer Response",
                        }[s],
                    )
                    customer_response = st.text_input("Customer Response (optional)")
                    follow_up_status = st.text_input("Follow-up Status (optional)")
                    notes = st.text_area("Notes (optional)", height=80)
                    submitted = st.form_submit_button("Commit Outcome to Ledger", type="primary", use_container_width=True)

                if submitted:
                    ok, msg = controller.record_outcome(
                        intervention_id=selected_exec_id,
                        outcome_status=outcome_status,
                        customer_response=customer_response,
                        notes=notes,
                        follow_up_status=follow_up_status,
                    )
                    if ok:
                        st.success(msg)
                        st.session_state["ch_show_outcome_panel"] = False
                        st.rerun()
                    else:
                        st.error(msg)

    # --- Raw Endpoint Breakdown Expander (Structured Tables for Deep Drill-Down) ---
    st.markdown("<div style='height: 12px;'></div>", unsafe_allow_html=True)
    with st.expander("Structured Backend Endpoint Tables (Runs, Agent Executions, Recommendations, Dispatches, Audit)", expanded=False):
        t_runs, t_rec, t_exec, t_audit = st.tabs(
            ["Analysis Runs", "Recommendations", "Simulated Executions", "Raw Audit Log"]
        )
        with t_runs:
            run_rows = [
                {
                    "Run ID": r.run_id[:8],
                    "Customer": r.customer_id,
                    "Status": r.status,
                    "Created": r.created_at,
                    "Completed": r.completed_at or "-",
                }
                for r in vm.analyses_page.items
            ]
            if run_rows:
                st.dataframe(pd.DataFrame(run_rows), use_container_width=True, hide_index=True)
            else:
                st.info("No analysis runs are stored.")
        with t_rec:
            rec_rows = [
                {
                    "ID": r.id[:8],
                    "Customer": r.customer_id,
                    "Action": r.action_name,
                    "Status": r.status,
                    "Risk": r.risk_level,
                    "Prob %": round(r.churn_probability * 100.0, 1) if r.churn_probability is not None else None,
                    "Created": r.created_at,
                }
                for r in vm.recommendations_page.items
            ]
            if rec_rows:
                st.dataframe(pd.DataFrame(rec_rows), use_container_width=True, hide_index=True)
            else:
                st.info("No recommendations found.")
        with t_exec:
            exec_rows = [
                {
                    "Execution ID": e.execution_id[:8],
                    "Customer": e.customer_id,
                    "Action": e.action_name,
                    "Status": e.status,
                    "Simulated": e.simulated,
                    "Outcomes Recorded": len(e.outcomes),
                    "Executed At": e.executed_at,
                }
                for e in vm.interventions_page.items
            ]
            if exec_rows:
                st.dataframe(pd.DataFrame(exec_rows), use_container_width=True, hide_index=True)
            else:
                st.info("No simulated executions are stored.")
        with t_audit:
            audit_rows = [
                {
                    "Action": a.action,
                    "Resource Type": a.resource_type,
                    "Resource ID": (a.resource_id or "")[:12],
                    "Created": a.created_at,
                }
                for a in vm.audit_page.items
            ]
            if audit_rows:
                st.dataframe(pd.DataFrame(audit_rows), use_container_width=True, hide_index=True)
            else:
                st.info("No audit events are recorded.")


if __name__ == "__main__":
    render_churn_history_page(include_sidebar=True)
