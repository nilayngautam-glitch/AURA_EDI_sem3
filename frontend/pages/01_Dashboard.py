"""AURA Command Center — Dynamic Dashboard View (MVC)."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import streamlit as st

from frontend.components.charts import (
    build_churn_donut_chart,
    build_revenue_at_risk_chart,
    build_trend_line_chart,
)
from frontend.components.header import render_header
from frontend.components.kpi_cards import render_kpi_card
from frontend.components.loading_states import render_empty_state, render_error_banner
from frontend.components.modals import render_mcia_approval_panel
from frontend.components.risk_badges import risk_badge_html
from frontend.components.sidebar import render_sidebar
from frontend.config.settings import classify_risk
from frontend.controllers.dashboard_controller import DashboardController
from frontend.services.api_client import APIClient
from frontend.services.dashboard_service import DashboardService
from frontend.state import session, state_keys
from frontend.utils.formatters import format_currency, format_int, format_percent, format_relative_time


def _load_theme_css() -> None:
    css_path = Path(__file__).resolve().parents[1] / "assets" / "styles" / "theme.css"
    theme_css = css_path.read_text(encoding="utf-8") if css_path.exists() else ""

    dashboard_css = """
        /* 1. Kill the top blank space above render_header() & side gaps */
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
            padding-top: 0.5rem !important;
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
        .st-key-aura_top_header {
            border-bottom: 1px solid #2C3242 !important;
            padding-top: 0px !important;
            padding-bottom: 12px !important;
            margin-bottom: 14px !important;
        }
        .st-key-aura_top_header div[data-baseweb="input"] > div {
            min-height: 38px !important;
        }
        .st-key-aura_top_header div.stButton > button {
            min-height: 38px !important;
        }

        /* 2. Make EVERY font bold across the dashboard */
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
        [data-testid="stMain"] [data-testid="stCaptionContainer"] p {
            font-size: 13.5px !important;
            font-weight: 600 !important;
            color: #9CA3AF !important;
        }

        /* 3. Force exact card background (#161C28 matching reference) on all st.container(border=True) */
        [class*="st-key-dash_card_"],
        [class*="st-key-dash_card_"] > [data-testid="stVerticalBlock"],
        [data-testid="stVerticalBlockBorderWrapper"],
        [data-testid="stVerticalBlockBorderWrapper"] > div,
        div[data-testid="stVerticalBlock"] > div[style*="border"] {
            background-color: #161C28 !important;
            border-color: #262E3F !important;
            border-radius: 12px !important;
        }
        [class*="st-key-dash_card_"] {
            border: 1px solid #262E3F !important;
            padding: 20px !important;
            transition: border-color 180ms ease-out, box-shadow 180ms ease-out !important;
        }
        [class*="st-key-dash_card_"]:hover {
            border-color: rgba(59, 130, 246, 0.42) !important;
            box-shadow: 0 8px 26px rgba(0, 0, 0, 0.28) !important;
        }
        [class*="st-key-dash_card_"] > [data-testid="stVerticalBlock"] {
            border: none !important;
            padding: 0 !important;
        }

        /* KPI, Legend, Agent, Activity & Health Hover Effects */
        .aura-kpi-card {
            background: #161C28;
            border: 1px solid #262E3F;
            border-radius: 12px;
            padding: 18px 16px;
            height: 140px;
            display: flex;
            flex-direction: column;
            justify-content: space-between;
            transition: transform 180ms ease-out, border-color 180ms ease-out, box-shadow 180ms ease-out, background-color 180ms ease-out;
        }
        .aura-kpi-card:hover {
            transform: translateY(-2px);
            background: #1A2130;
            border-color: rgba(59, 130, 246, 0.55);
            box-shadow: 0 10px 24px rgba(15, 23, 42, 0.45);
        }
        .aura-kpi-icon {
            transition: transform 180ms ease-out, filter 180ms ease-out;
        }
        .aura-kpi-card:hover .aura-kpi-icon {
            transform: scale(1.06);
            filter: brightness(1.15);
        }
        .aura-donut-legend-row {
            display: flex;
            align-items: center;
            justify-content: space-between;
            padding: 8px 8px;
            border-radius: 8px;
            transition: background-color 150ms ease-out, transform 150ms ease-out;
        }
        .aura-donut-legend-row:hover {
            background-color: rgba(37, 99, 235, 0.10);
            transform: translateX(2px);
        }
        .aura-agent-card {
            background: #111622;
            border: 1px solid #262E3F;
            border-radius: 10px;
            padding: 16px;
            margin-bottom: 10px;
            transition: transform 180ms ease-out, border-color 180ms ease-out, background-color 180ms ease-out, box-shadow 180ms ease-out;
        }
        .aura-agent-card:hover {
            transform: translateY(-2px);
            background: #182032;
            border-color: rgba(139, 92, 246, 0.55);
            box-shadow: 0 8px 22px rgba(15, 23, 42, 0.40);
        }
        .aura-activity-row,
        .aura-health-row {
            display: flex;
            align-items: flex-start;
            gap: 12px;
            padding: 10px 8px;
            border-bottom: 1px solid rgba(44, 50, 66, 0.55);
            border-radius: 8px;
            transition: background-color 150ms ease-out, transform 150ms ease-out;
        }
        .aura-health-row {
            align-items: center;
            justify-content: space-between;
            padding: 9px 8px;
        }
        .aura-activity-row:hover,
        .aura-health-row:hover {
            background-color: rgba(37, 99, 235, 0.08);
            transform: translateX(2px);
        }
        .aura-activity-icon,
        .aura-health-icon {
            transition: transform 160ms ease-out, filter 160ms ease-out;
        }
        .aura-activity-row:hover .aura-activity-icon,
        .aura-health-row:hover .aura-health-icon {
            transform: scale(1.08);
            filter: brightness(1.15);
        }

        /* Attention Queue Filter, Sort Toggles & Row Hover */
        .st-key-dash_risk_filter_select div[data-baseweb="select"] > div {
            background-color: #111622 !important;
            border: 1px solid #262E3F !important;
            border-radius: 8px !important;
            min-height: 36px !important;
            font-size: 13px !important;
            transition: border-color 150ms ease-out !important;
        }
        .st-key-dash_risk_filter_select div[data-baseweb="select"] > div:hover {
            border-color: #3B82F6 !important;
        }
        .st-key-dash_sort_cust_btn div.stButton > button,
        .st-key-dash_sort_prob_btn div.stButton > button {
            background: transparent !important;
            background-color: transparent !important;
            border: none !important;
            box-shadow: none !important;
            padding: 0 !important;
            min-height: 24px !important;
            height: auto !important;
            width: auto !important;
            justify-content: flex-start !important;
            transition: color 150ms ease-out !important;
        }
        .st-key-dash_sort_cust_btn div.stButton > button p,
        .st-key-dash_sort_prob_btn div.stButton > button p {
            font-size: 11px !important;
            font-weight: 700 !important;
            letter-spacing: 0.45px !important;
            text-transform: uppercase !important;
            white-space: nowrap !important;
        }
        .st-key-dash_sort_cust_btn div.stButton > button[kind="primary"],
        .st-key-dash_sort_prob_btn div.stButton > button[kind="primary"],
        .st-key-dash_sort_cust_btn div.stButton > button[kind="primary"] p,
        .st-key-dash_sort_prob_btn div.stButton > button[kind="primary"] p {
            color: #38BDF8 !important;
        }
        .st-key-dash_sort_cust_btn div.stButton > button[kind="secondary"],
        .st-key-dash_sort_prob_btn div.stButton > button[kind="secondary"],
        .st-key-dash_sort_cust_btn div.stButton > button[kind="secondary"] p,
        .st-key-dash_sort_prob_btn div.stButton > button[kind="secondary"] p {
            color: #94A3B8 !important;
        }
        .st-key-dash_sort_cust_btn div.stButton > button:hover,
        .st-key-dash_sort_prob_btn div.stButton > button:hover,
        .st-key-dash_sort_cust_btn div.stButton > button:hover p,
        .st-key-dash_sort_prob_btn div.stButton > button:hover p {
            color: #60A5FA !important;
            text-decoration: underline !important;
            background: transparent !important;
        }
        .st-key-dash_queue_header_row {
            border-bottom: 1px solid rgba(44, 50, 66, 0.85) !important;
            padding: 4px 8px 8px 8px !important;
            margin-bottom: 2px !important;
        }
        [class*="st-key-dash_queue_row_"] {
            border-bottom: 1px solid rgba(44, 50, 66, 0.55) !important;
            padding: 9px 8px !important;
            border-radius: 8px !important;
            transition: background-color 150ms ease-out !important;
        }
        [class*="st-key-dash_queue_row_"]:hover {
            background-color: rgba(37, 99, 235, 0.10) !important;
        }

        /* Clickable 7D / 30D / 90D Pill Switcher */
        .st-key-dash_trend_range_pills {
            background-color: #111622 !important;
            border: 1px solid #262E3F !important;
            border-radius: 8px !important;
            padding: 3px !important;
        }
        .st-key-dash_trend_range_pills [data-testid="stHorizontalBlock"] {
            gap: 2px !important;
        }
        [class*="st-key-dash_trend_btn_"] button {
            min-height: 28px !important;
            height: 28px !important;
            padding: 0 8px !important;
            border-radius: 6px !important;
            font-size: 11.5px !important;
            font-weight: 700 !important;
            transition: all 150ms ease-out !important;
        }
        [class*="st-key-dash_trend_btn_"] button[kind="primary"] {
            background-color: #2563EB !important;
            border: 1px solid #3B82F6 !important;
            color: #FFFFFF !important;
        }
        [class*="st-key-dash_trend_btn_"] button[kind="secondary"] {
            background-color: transparent !important;
            border: 1px solid transparent !important;
            color: #8D90A0 !important;
        }
        [class*="st-key-dash_trend_btn_"] button[kind="secondary"]:hover {
            color: #FFFFFF !important;
            background-color: rgba(37, 99, 235, 0.16) !important;
        }

        /* 4. Calendar icon inside Last 30 Days selectbox */
        .st-key-dash_date_range_select div[data-baseweb="select"] > div {
            background-color: #171B27 !important;
            border: 1px solid #2C3242 !important;
            border-radius: 8px !important;
            padding-left: 36px !important;
            min-height: 40px !important;
            font-weight: 600 !important;
            font-size: 13.5px !important;
            color: #DEE2F2 !important;
            background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='16' height='16' viewBox='0 0 24 24' fill='none' stroke='%238D90A0' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Crect x='3' y='4' width='18' height='18' rx='2'/%3E%3Cline x1='16' y1='2' x2='16' y2='6'/%3E%3Cline x1='8' y1='2' x2='8' y2='6'/%3E%3Cline x1='3' y1='10' x2='21' y2='10'/%3E%3C/svg%3E") !important;
            background-repeat: no-repeat !important;
            background-position: 12px center !important;
            background-size: 16px 16px !important;
            transition: border-color 150ms ease-out !important;
        }
        .st-key-dash_date_range_select div[data-baseweb="select"] > div:hover {
            border-color: #3B82F6 !important;
        }

        /* 5. Refresh button */
        .st-key-dash_refresh_btn button {
            background-color: #171B27 !important;
            border: 1px solid #2C3242 !important;
            border-radius: 8px !important;
            min-height: 40px !important;
            height: 40px !important;
            color: #DEE2F2 !important;
            font-size: 17px !important;
            font-weight: 700 !important;
            transition: border-color 150ms ease-out, background-color 150ms ease-out !important;
        }
        .st-key-dash_refresh_btn button:hover {
            border-color: #3B82F6 !important;
            background-color: #1B2130 !important;
        }

        /* 6. Primary SCAN NETWORK button with Radar Logo */
        .st-key-dash_scan_btn button {
            background-color: #2563EB !important;
            color: #FFFFFF !important;
            border: none !important;
            border-radius: 8px !important;
            min-height: 40px !important;
            font-weight: 700 !important;
            font-size: 13.5px !important;
            letter-spacing: 0.4px !important;
        }
        .st-key-dash_scan_btn button [data-testid="stMarkdownContainer"] p {
            display: flex !important;
            align-items: center !important;
            justify-content: center !important;
            gap: 8px !important;
            margin: 0 !important;
            font-weight: 700 !important;
            color: #FFFFFF !important;
        }
        .st-key-dash_scan_btn button [data-testid="stMarkdownContainer"] p::before {
            content: "" !important;
            display: inline-block !important;
            width: 17px !important;
            height: 17px !important;
            background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='17' height='17' viewBox='0 0 24 24' fill='none' stroke='%23FFFFFF' stroke-width='2.2' stroke-linecap='round' stroke-linejoin='round'%3E%3Ccircle cx='12' cy='12' r='10'/%3E%3Ccircle cx='12' cy='12' r='6'/%3E%3Ccircle cx='12' cy='12' r='2'/%3E%3Cline x1='12' y1='2' x2='12' y2='4'/%3E%3C/svg%3E") !important;
            background-repeat: no-repeat !important;
            background-size: 17px 17px !important;
        }
        .st-key-dash_scan_btn button:hover {
            background-color: #3B82F6 !important;
            transform: translateY(-1px) !important;
            box-shadow: 0 6px 20px rgba(37, 99, 235, 0.40) !important;
        }
        .st-key-dash_scan_btn button,
        [class*="st-key-q_mcia_"] button,
        .st-key-dash_goto_agents button,
        .st-key-dash_view_all_cust button,
        [class*="st-key-q_view_"] button {
            transition: all 160ms ease-out !important;
        }
        [class*="st-key-q_mcia_"] button:hover {
            background: rgba(139, 92, 246, 0.42) !important;
            border-color: #A78BFA !important;
            color: #FFFFFF !important;
            transform: translateY(-1px) !important;
        }

        /* 7. Clean blue hyperlink buttons (overrides theme.css div.stButton > button) */
        .st-key-dash_view_all_cust div.stButton,
        .st-key-dash_goto_agents div.stButton {
            display: flex !important;
            justify-content: flex-end !important;
        }
        .st-key-dash_goto_agents div.stButton > button,
        .st-key-dash_view_all_cust div.stButton > button,
        [class*="st-key-q_view_"] div.stButton > button {
            background: transparent !important;
            background-color: transparent !important;
            border: none !important;
            box-shadow: none !important;
            color: #38BDF8 !important;
            font-weight: 700 !important;
            font-size: 13.5px !important;
            padding: 2px 4px !important;
            min-height: 26px !important;
            height: auto !important;
            width: auto !important;
        }
        .st-key-dash_goto_agents div.stButton > button p,
        .st-key-dash_view_all_cust div.stButton > button p,
        [class*="st-key-q_view_"] div.stButton > button p {
            color: #38BDF8 !important;
            white-space: nowrap !important;
        }
        .st-key-dash_goto_agents div.stButton > button:hover,
        .st-key-dash_view_all_cust div.stButton > button:hover,
        [class*="st-key-q_view_"] div.stButton > button:hover,
        .st-key-dash_goto_agents div.stButton > button:hover p,
        .st-key-dash_view_all_cust div.stButton > button:hover p,
        [class*="st-key-q_view_"] div.stButton > button:hover p {
            color: #60A5FA !important;
            text-decoration: underline !important;
            background: transparent !important;
        }

        /* 8. Purple MCIA Retention Action pill button */
        [class*="st-key-q_mcia_"] div.stButton > button {
            background: rgba(125, 76, 231, 0.28) !important;
            color: #D0BCFF !important;
            border: 1px solid rgba(139, 92, 246, 0.45) !important;
            border-radius: 8px !important;
            font-size: 12px !important;
            font-weight: 700 !important;
            padding: 4px 10px !important;
            min-height: 30px !important;
        }
        [class*="st-key-q_mcia_"] div.stButton > button:hover {
            background: rgba(139, 92, 246, 0.45) !important;
            border-color: #A78BFA !important;
            color: #FFFFFF !important;
            transform: translateY(-1px) !important;
        }
        """
    st.markdown(f"<style>\n{theme_css}\n{dashboard_css}\n</style>", unsafe_allow_html=True)


def render_dashboard_page(*, include_sidebar: bool = True) -> None:
    _load_theme_css()
    session.init_session_defaults()

    if not session.is_authenticated():
        st.warning("Authentication required. Please sign in to access the Command Center.")
        st.stop()

    if include_sidebar:
        render_sidebar()

    token = session.get_access_token()
    controller = DashboardController(DashboardService(APIClient(token=token)))

    search_query = st.session_state.get(state_keys.DASHBOARD_SEARCH_QUERY, "")
    risk_filter = st.session_state.get(state_keys.DASHBOARD_RISK_FILTER, "all")
    sort_by = st.session_state.get(state_keys.DASHBOARD_SORT_BY, "prob")
    sort_desc = st.session_state.get(state_keys.DASHBOARD_SORT_DESC, True)

    with st.spinner("Loading Command Center telemetry..."):
        vm = controller.load_dashboard(
            search=search_query,
            risk_filter=risk_filter,
            sort_by=sort_by,
            sort_desc=sort_desc,
        )

    if vm.unauthorized:
        session.clear_auth_session()
        st.warning("Your session has expired. Please sign in again.")
        st.rerun()

    api_healthy = vm.health is not None and vm.health.status == "ok"
    pending_notifs = vm.overview.pending_recommendations if vm.overview is not None else None
    render_header(breadcrumb="Dashboard", api_healthy=api_healthy, pending_notifications=pending_notifs)

    if vm.error_message:
        if render_error_banner(f"Unable to load dashboard data: {vm.error_message}", retry_key="dash_retry_btn"):
            st.rerun()
        return

    if vm.consistency_warning:
        st.warning(f"Data consistency notice: {vm.consistency_warning}")

    overview = vm.overview
    if overview is None:
        render_empty_state("No Overview Data", "The backend returned an empty dashboard overview.")
        return

    # --- Welcome Section ---
    col_title, col_controls = st.columns([3.0, 1.7], vertical_alignment="center")
    with col_title:
        st.markdown(
            """
            <div>
                <h1 style="margin:0;font-size:28px;font-weight:800;color:#FFFFFF;line-height:1.2;">Command Center</h1>
                <p style="margin:6px 0 0 0;font-size:14.5px;font-weight:500;color:#94A3B8;">
                    Monitor customer health, identify churn risks, and orchestrate intelligent retention.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with col_controls:
        c_range, c_refresh, c_scan = st.columns([1.45, 0.42, 1.45], gap="small", vertical_alignment="center")
        with c_range:
            range_map = {"7d": "Last 7 Days", "30d": "Last 30 Days", "90d": "Last 90 Days"}
            rev_map = {v: k for k, v in range_map.items()}
            current_range = st.session_state.get(state_keys.DASHBOARD_DATE_RANGE, "30d")
            if st.session_state.get("dash_date_range_select") != range_map[current_range]:
                st.session_state["dash_date_range_select"] = range_map[current_range]

            def _on_range_select() -> None:
                picked = st.session_state.get("dash_date_range_select", "Last 30 Days")
                st.session_state[state_keys.DASHBOARD_DATE_RANGE] = rev_map.get(picked, "30d")

            st.selectbox(
                "Date Range",
                list(range_map.values()),
                label_visibility="collapsed",
                key="dash_date_range_select",
                on_change=_on_range_select,
            )
            date_range = st.session_state.get(state_keys.DASHBOARD_DATE_RANGE, "30d")
        with c_refresh:
            if st.button("↻", key="dash_refresh_btn", help="Refresh telemetry", use_container_width=True):
                st.rerun()
        with c_scan:
            scan_disabled = st.session_state.get(state_keys.SCAN_IN_PROGRESS, False)
            if st.button("SCAN NETWORK", key="dash_scan_btn", type="primary", disabled=scan_disabled, use_container_width=True):
                st.session_state[state_keys.SCAN_IN_PROGRESS] = True
                with st.spinner("Running 5-agent scan on unanalyzed accounts..."):
                    ok, msg = controller.run_scan_network(limit=10)
                st.session_state[state_keys.SCAN_IN_PROGRESS] = False
                if ok:
                    st.success(msg)
                    st.rerun()
                else:
                    st.error(msg)

    st.markdown("<div style='height: 12px;'></div>", unsafe_allow_html=True)

    # --- 6 KPI Cards ---
    dist = overview.prediction_risk_distribution
    total_customers = overview.total_customers
    analyzed = overview.analyzed_customers
    healthy_pct = (dist.LOW / analyzed * 100.0) if analyzed > 0 else None

    def _kpi_box(title: str, val: str, sub: str, sub_color: str, dot_color: str | None, icon_bg: str, icon_fg: str, svg: str) -> None:
        dot = f"<span style='width:8px;height:8px;border-radius:9999px;background:{dot_color};display:inline-block;flex-shrink:0;'></span>" if dot_color else ""
        st.markdown(
            f"""
            <div class="aura-kpi-card">
                <div style="display:flex;align-items:flex-start;justify-content:space-between;gap:6px;">
                    <div style="min-width:0;">
                        <div style="font-size:12px;font-weight:700;letter-spacing:0.5px;text-transform:uppercase;color:#9CA3AF;white-space:nowrap;">{title}</div>
                        <div style="font-size:30px;font-weight:800;color:#FFFFFF;font-variant-numeric:tabular-nums;margin-top:6px;line-height:1.15;">{val}</div>
                    </div>
                    <div class="aura-kpi-icon" style="width:36px;height:36px;border-radius:8px;background:{icon_bg};color:{icon_fg};display:flex;align-items:center;justify-content:center;flex-shrink:0;">
                        {svg}
                    </div>
                </div>
                <div style="display:flex;align-items:center;gap:6px;font-size:12.5px;font-weight:700;color:{sub_color};white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">
                    {dot}<span>{sub}</span>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    k1, k2, k3, k4, k5, k6 = st.columns(6)
    with k1:
        _kpi_box(
            "TOTAL CUSTOMERS", format_int(total_customers), f"{format_int(analyzed)} analyzed",
            "#10B981", None, "#252A36", "#3B82F6",
            "<svg width='18' height='18' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2'><path d='M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2'/><circle cx='9' cy='7' r='4'/><path d='M22 21v-2a4 4 0 0 0-3-3.87'/><path d='M16 3.13a4 4 0 0 1 0 7.75'/></svg>"
        )
    with k2:
        _kpi_box(
            "CRITICAL RISK", format_int(dist.CRITICAL),
            "Immediate action required" if dist.CRITICAL else "0 flagged ≥ 0.70",
            "#FECACA" if dist.CRITICAL else "#8D90A0", "#EF4444", "rgba(127,29,29,0.35)", "#EF4444",
            "<svg width='18' height='18' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2'><circle cx='12' cy='12' r='10'/><line x1='12' y1='8' x2='12' y2='12'/><line x1='12' y1='16' x2='12.01' y2='16'/></svg>"
        )
    with k3:
        _kpi_box(
            "HIGH RISK", format_int(dist.HIGH),
            "Elevated churn signals" if dist.HIGH else "0 flagged 0.38–0.69",
            "#FDE68A" if dist.HIGH else "#8D90A0", "#F59E0B", "rgba(120,53,15,0.35)", "#F59E0B",
            "<svg width='18' height='18' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2'><path d='M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z'/><line x1='12' y1='9' x2='12' y2='13'/><line x1='12' y1='17' x2='12.01' y2='17'/></svg>"
        )
    with k4:
        _kpi_box(
            "HEALTHY ACCOUNTS", format_int(dist.LOW),
            f"{format_percent(healthy_pct)} of analyzed" if healthy_pct is not None else "No scored accounts",
            "#A7F3D0" if healthy_pct else "#8D90A0", "#10B981", "rgba(6,78,59,0.35)", "#10B981",
            "<svg width='18' height='18' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2'><path d='M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z'/><path d='m9 12 2 2 4-4'/></svg>"
        )
    with k5:
        rev_val = format_currency(overview.revenue_at_risk) if overview.revenue_at_risk is not None else "$0"
        rev_sub = f"{format_percent(overview.revenue_exposure_pct)} of MRR" if overview.revenue_exposure_pct is not None else "0.0% of MRR"
        _kpi_box(
            "REVENUE AT RISK", rev_val, rev_sub,
            "#F59E0B" if (overview.revenue_at_risk or 0) > 0 else "#8D90A0", None, "#252A36", "#22D3EE",
            "<svg width='18' height='18' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2'><rect x='2' y='5' width='20' height='14' rx='2'/><line x1='2' y1='10' x2='22' y2='10'/></svg>"
        )
    with k6:
        ret_val = format_percent(overview.retention_rate_pct) if overview.retention_rate_pct is not None else "0.0%"
        ret_sub = f"{format_int(overview.pending_recommendations)} pending actions"
        _kpi_box(
            "RETENTION RATE", ret_val, ret_sub,
            "#10B981", None, "#252A36", "#10B981",
            "<svg width='18' height='18' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2'><path d='M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z'/></svg>"
        )

    st.markdown("<div style='height: 14px;'></div>", unsafe_allow_html=True)

    # --- Analytics Row: Donut + Trend ---
    col_donut, col_trend = st.columns([5, 7])
    with col_donut:
        with st.container(border=True, key="dash_card_donut"):
            d_head, d_tag = st.columns([3, 1])
            with d_head:
                st.markdown("#### Churn Risk Overview")
                st.caption(f"Distribution across {format_int(analyzed)} analyzed accounts (0.38 cutoff)")
            with d_tag:
                st.markdown("<div style='text-align:right;font-size:12px;font-weight:600;color:#22D3EE;padding-top:6px;'>All Tiers</div>", unsafe_allow_html=True)
            if analyzed == 0:
                render_empty_state("No Scored Accounts", "Click SCAN NETWORK to analyze accounts and populate risk distribution.")
            else:
                dc1, dc2 = st.columns([1.15, 1.0])
                with dc1:
                    st.plotly_chart(build_churn_donut_chart(dist), use_container_width=True, config={"displayModeBar": False})
                with dc2:
                    legend_rows = [
                        ("Critical (≥70%)", dist.CRITICAL, "#EF4444"),
                        ("High (38–69%)", dist.HIGH, "#F59E0B"),
                        ("Medium (20–37%)", dist.MEDIUM, "#22D3EE"),
                        ("Low (<20%)", dist.LOW, "#10B981"),
                    ]
                    rows_html = ""
                    for lbl, cnt, clr in legend_rows:
                        pct = (cnt / analyzed * 100.0) if analyzed else 0.0
                        rows_html += (
                            f"<div class='aura-donut-legend-row'>"
                            f"<div style='display:flex;align-items:center;gap:9px;'>"
                            f"<span style='width:10px;height:10px;border-radius:9999px;background:{clr};display:inline-block;flex-shrink:0;'></span>"
                            f"<span style='font-size:13px;color:#DEE2F2;'>{lbl}</span></div>"
                            f"<div style='display:flex;align-items:center;gap:10px;font-variant-numeric:tabular-nums;'>"
                            f"<span style='font-size:13px;font-weight:700;color:#FFFFFF;'>{cnt:,}</span>"
                            f"<span style='font-size:11.5px;color:#8D90A0;width:44px;text-align:right;'>{pct:.1f}%</span></div></div>"
                        )
                    st.markdown(f"<div style='padding-top:20px;'>{rows_html}</div>", unsafe_allow_html=True)

    with col_trend:
        with st.container(border=True, key="dash_card_trend"):
            t_head, t_legend, t_pills = st.columns([2.25, 1.35, 1.15], gap="small", vertical_alignment="center")
            with t_head:
                st.markdown("#### Churn Risk Trend")
                st.caption("Daily flagged accounts across risk tiers")
            with t_legend:
                st.markdown(
                    """
                    <div style="display:flex;align-items:center;justify-content:flex-end;gap:10px;font-size:11.5px;color:#C3C6D7;white-space:nowrap;">
                        <span style="display:inline-flex;align-items:center;gap:4px;"><span style="width:10px;height:2px;background:#EF4444;"></span>Critical</span>
                        <span style="display:inline-flex;align-items:center;gap:4px;"><span style="width:10px;height:2px;background:#F59E0B;"></span>High</span>
                        <span style="display:inline-flex;align-items:center;gap:4px;"><span style="width:10px;height:2px;background:#22D3EE;"></span>Medium</span>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
            with t_pills:
                with st.container(key="dash_trend_range_pills"):
                    p_cols = st.columns(3, gap="small")
                    for idx, r_key in enumerate(("7d", "30d", "90d")):
                        with p_cols[idx]:
                            if st.button(
                                r_key.upper(),
                                key=f"dash_trend_btn_{r_key}",
                                type="primary" if date_range == r_key else "secondary",
                                use_container_width=True,
                            ):
                                st.session_state[state_keys.DASHBOARD_DATE_RANGE] = r_key
                                st.rerun()
            if not overview.trend_series:
                render_empty_state(
                    "Trend Series Unavailable",
                    "Run customer analyses to record dated prediction snapshots for the trend chart.",
                )
            else:
                days, crit_s, high_s, med_s = _build_windowed_trend(overview.trend_series, date_range)
                st.plotly_chart(build_trend_line_chart(days, crit_s, high_s, med_s), use_container_width=True, config={"displayModeBar": False})

    # --- Revenue at Risk (Wide Card) ---
    with st.container(border=True, key="dash_card_revenue"):
        r_head, r_mrr, r_exp, r_ratio = st.columns([3.4, 1.6, 1.6, 1.4])
        with r_head:
            st.markdown("#### Revenue at Risk")
            st.caption("Monthly recurring revenue exposure compared against total protected MRR by segment")
        with r_mrr:
            st.markdown(
                f"<div class='aura-kpi-label'>Monthly Recurring Revenue</div><div style='font-size:18px;font-weight:700;color:#DEE2F2;'>{format_currency(overview.mrr_total)}</div>",
                unsafe_allow_html=True,
            )
        with r_exp:
            exp_pct_str = f" ({format_percent(overview.revenue_exposure_pct)})" if overview.revenue_exposure_pct is not None else ""
            st.markdown(
                f"<div class='aura-kpi-label'>Estimated Revenue Exposure</div><div style='font-size:18px;font-weight:700;color:#22D3EE;'>{format_currency(overview.revenue_at_risk)}<span style='font-size:12px;color:#8D90A0;font-weight:400;'>{exp_pct_str}</span></div>",
                unsafe_allow_html=True,
            )
        with r_ratio:
            st.markdown(
                f"<div class='aura-kpi-label'>Analyzed Coverage</div><div style='font-size:15px;font-weight:600;color:#F59E0B;'>{format_int(analyzed)} / {format_int(total_customers)}</div>",
                unsafe_allow_html=True,
            )
        if overview.revenue_by_segment:
            st.plotly_chart(build_revenue_at_risk_chart(overview.revenue_by_segment), use_container_width=True, config={"displayModeBar": False})
        else:
            render_empty_state("No Segment Revenue Data", "Import customer records to view segment MRR exposure.")

    # --- AI Agent Operations Panel ---
    with st.container(border=True, key="dash_card_agents"):
        a_head, a_link = st.columns([4, 1.2])
        with a_head:
            st.markdown(
                """
                <div style="display:flex;align-items:center;gap:10px;">
                    <span style="width:32px;height:32px;border-radius:8px;background:rgba(125,76,231,0.28);color:#D0BCFF;display:inline-flex;align-items:center;justify-content:center;">
                        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 2a7 7 0 0 1 7 7c0 2.38-1.19 4.47-3 5.74V17a2 2 0 0 1-2 2h-4a2 2 0 0 1-2-2v-2.26C6.19 13.47 5 11.38 5 9a7 7 0 0 1 7-7z"/><path d="M9 21h6"/></svg>
                    </span>
                    <div>
                        <div style="font-size:18px;font-weight:600;color:#DEE2F2;line-height:1.2;">AI Agent Operations</div>
                        <div style="font-size:13px;color:#8D90A0;">Coordinated autonomous retention pipeline</div>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        with a_link:
            if st.button("View Agent Operations →", key="dash_goto_agents", use_container_width=True):
                session.navigate_to("Agent Control Center")
                st.rerun()

        op_status_map = {item["name"]: item["status"] for item in (overview.agent_operations or [])}
        agent_descriptions = {
            "Detect": "Monitoring customer behavior.",
            "Diagnose": "Investigating churn causes.",
            "Predict": "Calculating churn probability.",
            "Strategy": "Generating retention recommendations.",
            "Execute": "Awaiting approval for interventions.",
        }
        badge_palette = {
            "Active": ("rgba(6,78,59,0.40)", "#A7F3D0", "rgba(16,185,129,0.40)", "#10B981"),
            "Processing": ("rgba(125,76,231,0.28)", "#D0BCFF", "rgba(139,92,246,0.40)", "#8B5CF6"),
            "Pending": ("rgba(120,53,15,0.40)", "#FDE68A", "rgba(245,158,11,0.40)", "#F59E0B"),
            "Idle": ("rgba(37,42,54,0.8)", "#C3C6D7", "#2C3242", "#8D90A0"),
            "Error": ("rgba(127,29,29,0.40)", "#FECACA", "rgba(239,68,68,0.40)", "#EF4444"),
        }

        agent_icons = {
            "Detect": "<svg width='16' height='16' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2'><path d='M2 12h3l3-9 4 18 3-9h7'/></svg>",
            "Diagnose": "<svg width='16' height='16' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2'><circle cx='11' cy='11' r='8'/><line x1='21' y1='21' x2='16.65' y2='16.65'/></svg>",
            "Predict": "<svg width='16' height='16' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2'><polyline points='22 7 13.5 15.5 8.5 10.5 2 17'/><polyline points='16 7 22 7 22 13'/></svg>",
            "Strategy": "<svg width='16' height='16' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2'><path d='M9 18h6'/><path d='M10 22h4'/><path d='M12 2a7 7 0 0 0-4 12.7V17h8v-2.3A7 7 0 0 0 12 2z'/></svg>",
            "Execute": "<svg width='16' height='16' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2'><circle cx='12' cy='12' r='10'/><polygon points='10 8 16 12 10 16 10 8'/></svg>",
        }

        agents = vm.agents_status.agents if vm.agents_status else []
        cols = st.columns(3)
        for idx, agent in enumerate(agents[:5]):
            with cols[idx % 3]:
                st_label = op_status_map.get(agent.name, "Active" if agent.available else "Error")
                bg, fg, br, dot = badge_palette.get(st_label, badge_palette["Idle"])
                desc = agent_descriptions.get(agent.name, f"Mode: {agent.mode}")
                icon_svg = agent_icons.get(agent.name, "◈")
                st.markdown(
                    f"""
                    <div class="aura-agent-card">
                        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
                            <div style="display:flex;align-items:center;gap:10px;">
                                <span style="width:32px;height:32px;border-radius:8px;background:rgba(125,76,231,0.28);color:#D0BCFF;display:inline-flex;align-items:center;justify-content:center;">{icon_svg}</span>
                                <strong style="color:#DEE2F2;font-size:15px;">{agent.name} Agent</strong>
                            </div>
                            <span class="aura-badge" style="background:{bg};color:{fg};border:1px solid {br};">
                                <span style="width:6px;height:6px;border-radius:9999px;background:{dot};display:inline-block;"></span>
                                {st_label}
                            </span>
                        </div>
                        <div style="font-size:13px;color:#8D90A0;margin-top:10px;">{desc}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
        with cols[2]:
            st.markdown(
                """
                <div class="aura-agent-card">
                    <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
                        <div style="display:flex;align-items:center;gap:10px;">
                            <span style="width:32px;height:32px;border-radius:8px;background:rgba(125,76,231,0.28);color:#D0BCFF;display:inline-flex;align-items:center;justify-content:center;">
                                <svg width='16' height='16' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2'><circle cx='12' cy='12' r='3'/><circle cx='19' cy='5' r='2'/><circle cx='5' cy='19' r='2'/><circle cx='5' cy='5' r='2'/><circle cx='19' cy='19' r='2'/><path d='m14.5 9.5 3-3'/><path d='m6.5 17.5 3-3'/><path d='m9.5 9.5-3-3'/><path d='m17.5 17.5-3-3'/></svg>
                            </span>
                            <strong style="color:#FFFFFF;font-size:16px;font-weight:700;">Federated Learning</strong>
                        </div>
                        <span class="aura-badge" style="background:rgba(44,50,66,0.6);color:#9CA3AF;border:1px solid #2C3242;font-weight:700;">Planned / Not Implemented</span>
                    </div>
                    <div style="font-size:13.5px;font-weight:500;color:#9CA3AF;margin-top:10px;">Cross-tenant model aggregation roadmap.</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    # --- Bottom Grid: Attention Queue + Activity & System Health ---
    col_queue, col_side = st.columns([8, 4])
    recs_by_customer = {}
    for rec in vm.recommendations:
        cid = rec.get("customer_id")
        if cid and cid not in recs_by_customer:
            recs_by_customer[cid] = rec

    with col_queue:
        with st.container(border=True, key="dash_card_queue"):
            q_h, q_f, q_s = st.columns([2.6, 1.15, 1.25], gap="small", vertical_alignment="center")
            with q_h:
                st.markdown("#### Attention Queue")
                st.caption("Customers prioritized by predicted churn probability")
            with q_f:
                risk_opts = {"all": "All Risks", "Critical": "Critical", "High": "High", "Medium": "Medium", "Low": "Low"}
                rev_risk = {v: k for k, v in risk_opts.items()}
                picked_risk = st.selectbox(
                    "Risk Filter",
                    list(risk_opts.values()),
                    index=list(risk_opts.keys()).index(risk_filter),
                    label_visibility="collapsed",
                    key="dash_risk_filter_select",
                )
                new_risk = rev_risk[picked_risk]
                if new_risk != risk_filter:
                    st.session_state[state_keys.DASHBOARD_RISK_FILTER] = new_risk
                    st.rerun()
            with q_s:
                if st.button("View All Customers", key="dash_view_all_cust"):
                    session.navigate_to("Customers")
                    st.rerun()

            if not vm.customers:
                render_empty_state("No Matching Customers", "Import the demo dataset or adjust your search/risk filters.")
            else:
                q_widths = [1.50, 1.40, 0.95, 1.35, 1.55, 1.25]
                with st.container(key="dash_queue_header_row"):
                    h1, h2, h3, h4, h5, h6 = st.columns(q_widths, gap="small", vertical_alignment="center")
                    with h1:
                        cust_arrow = ("↓" if sort_desc else "↑") if sort_by == "name" else "↕"
                        if st.button(
                            f"Customer {cust_arrow}",
                            key="dash_sort_cust_btn",
                            type="primary" if sort_by == "name" else "secondary",
                        ):
                            if sort_by == "name":
                                st.session_state[state_keys.DASHBOARD_SORT_DESC] = not sort_desc
                            else:
                                st.session_state[state_keys.DASHBOARD_SORT_BY] = "name"
                                st.session_state[state_keys.DASHBOARD_SORT_DESC] = False
                            st.rerun()
                    with h2:
                        prob_arrow = ("↓" if sort_desc else "↑") if sort_by == "prob" else "↕"
                        if st.button(
                            f"Probability {prob_arrow}",
                            key="dash_sort_prob_btn",
                            type="primary" if sort_by == "prob" else "secondary",
                        ):
                            if sort_by == "prob":
                                st.session_state[state_keys.DASHBOARD_SORT_DESC] = not sort_desc
                            else:
                                st.session_state[state_keys.DASHBOARD_SORT_BY] = "prob"
                                st.session_state[state_keys.DASHBOARD_SORT_DESC] = True
                            st.rerun()
                    h3.markdown("<span class='aura-kpi-label' style='white-space:nowrap;'>RISK</span>", unsafe_allow_html=True)
                    h4.markdown("<span class='aura-kpi-label' style='white-space:nowrap;'>MAIN SIGNAL</span>", unsafe_allow_html=True)
                    h5.markdown("<span class='aura-kpi-label' style='font-size:10.5px;white-space:nowrap;'>RECOMMENDED ACTION</span>", unsafe_allow_html=True)
                    h6.markdown("<span class='aura-kpi-label' style='white-space:nowrap;'>ACTIONS</span>", unsafe_allow_html=True)

                signal_palette = {
                    "Payment failures": ("#EF4444", "#FCA5A5"),
                    "Unresolved tickets": ("#EF4444", "#FCA5A5"),
                    "Service downtime": ("#EF4444", "#FCA5A5"),
                    "Support escalations": ("#F59E0B", "#FDE68A"),
                    "Usage decline": ("#F59E0B", "#FDE68A"),
                    "Reduced activity": ("#F59E0B", "#FDE68A"),
                    "Low engagement": ("#22D3EE", "#67E8F9"),
                    "Low satisfaction": ("#22D3EE", "#67E8F9"),
                    "Healthy baseline": ("#10B981", "#6EE7B7"),
                }
                segment_av_palette = {
                    "Enterprise": "background:rgba(168,85,247,0.22);color:#E9D5FF;border:1px solid rgba(168,85,247,0.50);",
                    "Premium": "background:rgba(99,102,241,0.22);color:#C7D2FE;border:1px solid rgba(99,102,241,0.50);",
                    "Standard": "background:rgba(59,130,246,0.22);color:#BFDBFE;border:1px solid rgba(59,130,246,0.50);",
                    "Basic": "background:rgba(20,184,166,0.22);color:#99F6E4;border:1px solid rgba(20,184,166,0.50);",
                }

                for idx, cust in enumerate(vm.customers[:10]):
                    cid = cust.get("customer_id", "")
                    prob = cust.get("churn_probability")
                    rec = recs_by_customer.get(cid)
                    badge_html = (
                        risk_badge_html(probability=prob)
                        if prob is not None
                        else risk_badge_html(risk_label=cust.get("risk_level") or "NOT_ANALYZED")
                    )
                    prob_pct = round(prob * 100, 1) if prob is not None else 0.0
                    prob_str = f"{prob_pct:.0f}%" if prob is not None else "Unscored"
                    bar_color = classify_risk(float(prob)).color if prob is not None else "#334155"
                    signal = cust.get("main_signal") or "—"
                    sig_dot, sig_fg = signal_palette.get(signal, ("#8D90A0", "#CBD5E1"))
                    rec_name = rec.get("action_name") if rec else "Pending scan"
                    rec_color = "#C4B5FD" if rec else "#64748B"
                    initials = cid[-2:] if len(cid) >= 2 else "CU"
                    segment_label = str(cust.get("customer_segment") or cust.get("segment") or "Customer")

                    with st.container(key=f"dash_queue_row_{idx}"):
                        c1, c2, c3, c4, c5, c6 = st.columns(q_widths, gap="small", vertical_alignment="center")
                        with c1:
                            if prob is not None:
                                r_lvl = classify_risk(float(prob)).label
                                av_style = {
                                    "Critical": "background:rgba(239,68,68,0.22);color:#FECACA;border:1px solid rgba(239,68,68,0.55);",
                                    "High": "background:rgba(245,158,11,0.22);color:#FDE68A;border:1px solid rgba(245,158,11,0.55);",
                                    "Medium": "background:rgba(34,211,238,0.20);color:#67E8F9;border:1px solid rgba(34,211,238,0.50);",
                                    "Low": "background:rgba(16,185,129,0.22);color:#A7F3D0;border:1px solid rgba(16,185,129,0.55);",
                                }.get(r_lvl, "background:rgba(59,130,246,0.20);color:#BFDBFE;border:1px solid rgba(59,130,246,0.45);")
                            else:
                                av_style = segment_av_palette.get(
                                    segment_label,
                                    "background:rgba(99,102,241,0.20);color:#C7D2FE;border:1px solid rgba(99,102,241,0.45);",
                                )
                            st.markdown(
                                f"""
                                <div style="display:flex;align-items:center;gap:10px;">
                                    <span style="width:34px;height:34px;border-radius:8px;{av_style}display:inline-flex;align-items:center;justify-content:center;font-size:12px;font-weight:700;flex-shrink:0;">{initials}</span>
                                    <div style="min-width:0;">
                                        <div style="font-size:13.5px;font-weight:700;color:#F1F5F9;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">{segment_label}</div>
                                        <div class="aura-mono" style="font-size:11.5px;color:#8D90A0;">{cid}</div>
                                    </div>
                                </div>
                                """,
                                unsafe_allow_html=True,
                            )
                        with c2:
                            prob_text_color = "#F1F5F9" if prob is not None else "#94A3B8"
                            st.markdown(
                                f"""
                                <div style="display:flex;align-items:center;gap:7px;white-space:nowrap;">
                                    <div style="width:38px;height:6px;border-radius:9999px;background:#262E3F;overflow:hidden;flex-shrink:0;">
                                        <div style="width:{min(100, max(0, prob_pct))}%;height:100%;background:{bar_color};border-radius:9999px;"></div>
                                    </div>
                                    <span class="aura-mono" style="font-size:12.5px;font-weight:700;color:{prob_text_color};">{prob_str}</span>
                                </div>
                                """,
                                unsafe_allow_html=True,
                            )
                        with c3:
                            st.markdown(f"<div>{badge_html}</div>", unsafe_allow_html=True)
                        with c4:
                            st.markdown(
                                f"<div style='display:flex;align-items:center;gap:6px;font-size:12.5px;font-weight:600;color:{sig_fg};'>"
                                f"<span style='width:6px;height:6px;border-radius:9999px;background:{sig_dot};display:inline-block;flex-shrink:0;'></span>"
                                f"<span>{signal}</span></div>",
                                unsafe_allow_html=True,
                            )
                        with c5:
                            st.markdown(f"<div style='font-size:12.5px;font-weight:600;color:{rec_color};'>{rec_name}</div>", unsafe_allow_html=True)
                        with c6:
                            if rec and rec.get("status") == "pending_approval":
                                b1, b2 = st.columns(2, gap="small")
                                with b1:
                                    if st.button("View Details", key=f"q_view_{cid}"):
                                        session.navigate_to("Causal Explorer", customer_id=cid)
                                        st.rerun()
                                with b2:
                                    if st.button("Retention Action", key=f"q_mcia_{cid}", use_container_width=True):
                                        st.session_state[state_keys.ACTIVE_MCIA_MODAL_CUSTOMER] = cid
                                        st.rerun()
                            else:
                                if st.button("View Details", key=f"q_view_{cid}"):
                                    session.navigate_to("Causal Explorer", customer_id=cid)
                                    st.rerun()

                active_mcia_cid = st.session_state.get(state_keys.ACTIVE_MCIA_MODAL_CUSTOMER)
                if active_mcia_cid and active_mcia_cid in recs_by_customer:
                    roles = session.get_current_roles()
                    can_approve = bool(roles.intersection({"OWNER", "ADMIN", "APPROVER"}))
                    render_mcia_approval_panel(
                        recommendation=recs_by_customer[active_mcia_cid],
                        can_approve=can_approve,
                        on_approve=lambda rid, note: _handle_decision(controller, "approve", rid, note),
                        on_reject=lambda rid, note: _handle_decision(controller, "reject", rid, note),
                        on_close=lambda: _close_mcia_modal(),
                    )

    with col_side:
        with st.container(border=True, key="dash_card_activity"):
            st.markdown("#### Recent System Activity")
            if not vm.recent_audit:
                render_empty_state("No Recent Activity", "Audit events will appear here as workflows run.")
            else:
                for item in vm.recent_audit:
                    desc, icon_svg, icon_bg, icon_border, icon_fg = _audit_visual(item)
                    st.markdown(
                        f"""
                        <div class="aura-activity-row">
                            <span class="aura-activity-icon" style="width:32px;height:32px;border-radius:8px;background:{icon_bg};border:1px solid {icon_border};color:{icon_fg};display:inline-flex;align-items:center;justify-content:center;flex-shrink:0;margin-top:2px;">{icon_svg}</span>
                            <div style="min-width:0;">
                                <div style="font-size:13.5px;font-weight:600;color:#E2E8F0;line-height:1.4;">{desc}</div>
                                <div class="aura-mono" style="font-size:12px;color:#8D90A0;margin-top:3px;">{format_relative_time(item.created_at)}</div>
                            </div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

        with st.container(border=True, key="dash_card_health"):
            llm_ok = bool(vm.agents_status and vm.agents_status.llm_gateway.get("available"))
            model_ok = bool(vm.health and vm.health.model_available)
            db_info = (vm.health.database if vm.health and vm.health.database else overview.database) or {}
            dialect = str(db_info.get("dialect") or "SQLite").upper()
            dialect_label = "SQLite" if "SQLITE" in dialect else "PostgreSQL" if "POSTGRES" in dialect else dialect
            db_ok = bool(db_info.get("connected", api_healthy))

            health_rows = [
                (
                    "Backend API",
                    "Online" if api_healthy else "Disconnected",
                    "rgba(59,130,246,0.16)",
                    "rgba(59,130,246,0.35)",
                    "#60A5FA",
                    "<svg width='15' height='15' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'><rect x='2' y='2' width='20' height='8' rx='2'/><rect x='2' y='14' width='20' height='8' rx='2'/><line x1='6' y1='6' x2='6.01' y2='6'/><line x1='6' y1='18' x2='6.01' y2='18'/></svg>",
                ),
                (
                    f"Database ({dialect_label})",
                    "Connected" if db_ok else "Disconnected",
                    "rgba(34,211,238,0.16)",
                    "rgba(34,211,238,0.35)",
                    "#22D3EE",
                    "<svg width='15' height='15' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'><ellipse cx='12' cy='5' rx='9' ry='3'/><path d='M3 5v14c0 1.66 4 3 9 3s9-1.34 9-3V5'/><path d='M3 12c0 1.66 4 3 9 3s9-1.34 9-3'/></svg>",
                ),
                (
                    "ML Prediction Service",
                    "Operational" if model_ok else "Error",
                    "rgba(139,92,246,0.16)",
                    "rgba(139,92,246,0.35)",
                    "#A78BFA",
                    "<svg width='15' height='15' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'><rect x='4' y='4' width='16' height='16' rx='2'/><rect x='9' y='9' width='6' height='6'/><line x1='9' y1='1' x2='9' y2='4'/><line x1='15' y1='1' x2='15' y2='4'/><line x1='9' y1='20' x2='9' y2='23'/><line x1='15' y1='20' x2='15' y2='23'/></svg>",
                ),
                (
                    "LLM Gateway",
                    "Connected" if llm_ok else "Not Configured",
                    "rgba(168,85,247,0.16)",
                    "rgba(168,85,247,0.35)",
                    "#C084FC",
                    "<svg width='15' height='15' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'><path d='M12 2L14.5 9.5L22 12L14.5 14.5L12 22L9.5 14.5L2 12L9.5 9.5L12 2Z'/></svg>",
                ),
                (
                    "Event Simulator",
                    "Running" if api_healthy else "Disconnected",
                    "rgba(16,185,129,0.16)",
                    "rgba(16,185,129,0.35)",
                    "#34D399",
                    "<svg width='15' height='15' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'><polyline points='22 12 18 12 15 21 9 3 6 12 2 12'/></svg>",
                ),
            ]
            healthy_count = sum(1 for _, st_val, *_ in health_rows if st_val in ("Online", "Connected", "Operational", "Running"))
            summary_color = "#10B981" if healthy_count == len(health_rows) else "#F59E0B" if healthy_count > 0 else "#EF4444"
            st.markdown(
                f"""
                <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:10px;">
                    <div style="display:flex;align-items:center;gap:8px;">
                        <span style="width:28px;height:28px;border-radius:7px;background:rgba(16,185,129,0.16);border:1px solid rgba(16,185,129,0.35);color:#34D399;display:inline-flex;align-items:center;justify-content:center;">
                            <svg width='15' height='15' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'><path d='M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z'/><path d='m9 12 2 2 4-4'/></svg>
                        </span>
                        <span style="font-size:18px;font-weight:700;color:#FFFFFF;">System Health</span>
                    </div>
                    <span style="font-size:12px;font-weight:700;color:{summary_color};">{healthy_count}/{len(health_rows)} Active</span>
                </div>
                """,
                unsafe_allow_html=True,
            )
            for name, state, h_bg, h_br, h_fg, h_svg in health_rows:
                color = "#10B981" if state in ("Online", "Connected", "Operational", "Running") else "#F59E0B" if state == "Not Configured" else "#EF4444"
                st.markdown(
                    f"""
                    <div class="aura-health-row">
                        <div style="display:flex;align-items:center;gap:10px;">
                            <span class="aura-health-icon" style="width:28px;height:28px;border-radius:7px;background:{h_bg};border:1px solid {h_br};color:{h_fg};display:inline-flex;align-items:center;justify-content:center;flex-shrink:0;">{h_svg}</span>
                            <span style="font-size:13.5px;font-weight:600;color:#CBD5E1;">{name}</span>
                        </div>
                        <span style="font-size:13px;color:{color};font-weight:700;white-space:nowrap;">● {state}</span>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )


def _build_windowed_trend(
    trend_series: list[dict],
    date_range: str,
) -> tuple[list[str], list[int], list[int], list[int]]:
    days_count = {"7d": 7, "30d": 30, "90d": 90}.get(date_range, 30)
    by_day: dict = {}
    for pt in trend_series:
        raw_date = str(pt.get("date", ""))[:10]
        try:
            d_obj = datetime.strptime(raw_date, "%Y-%m-%d").date()
        except ValueError:
            continue
        by_day[d_obj] = (
            int(pt.get("CRITICAL", 0)),
            int(pt.get("HIGH", 0)),
            int(pt.get("MEDIUM", 0)),
        )

    if not by_day:
        days = [str(pt.get("date", "")) for pt in trend_series]
        return (
            days,
            [int(pt.get("CRITICAL", 0)) for pt in trend_series],
            [int(pt.get("HIGH", 0)) for pt in trend_series],
            [int(pt.get("MEDIUM", 0)) for pt in trend_series],
        )

    end_date = max(by_day)
    labels: list[str] = []
    crit_vals: list[int] = []
    high_vals: list[int] = []
    med_vals: list[int] = []
    for offset in range(days_count - 1, -1, -1):
        d = end_date - timedelta(days=offset)
        c_val, h_val, m_val = by_day.get(d, (0, 0, 0))
        labels.append(d.strftime("%b %d").replace(" 0", " "))
        crit_vals.append(c_val)
        high_vals.append(h_val)
        med_vals.append(m_val)
    return labels, crit_vals, high_vals, med_vals


def _audit_visual(item) -> tuple[str, str, str, str, str]:
    details = item.details or {}
    action = item.action
    cid = details.get("customer_id")

    if action == "customer.analysis.started":
        desc = f"Detect Agent initiated 5-agent scan for {cid}." if cid else "Detect Agent initiated 5-agent retention scan."
        svg = "<svg width='16' height='16' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'><circle cx='12' cy='12' r='2'/><path d='M16.24 7.76a6 6 0 0 1 0 8.49'/><path d='M7.76 16.24a6 6 0 0 1 0-8.49'/><path d='M19.07 4.93a10 10 0 0 1 0 14.14'/><path d='M4.93 19.07a10 10 0 0 1 0-14.14'/></svg>"
        return desc, svg, "rgba(139,92,246,0.18)", "rgba(139,92,246,0.38)", "#A78BFA"

    if action == "recommendations.proposed":
        cnt = details.get("count")
        desc = f"Strategy Agent generated {cnt} retention proposals." if cnt else "Strategy Agent generated retention recommendations."
        svg = "<svg width='16' height='16' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'><path d='M9 18h6'/><path d='M10 22h4'/><path d='M12 2a7 7 0 0 0-4 12.7V17h8v-2.3A7 7 0 0 0 12 2z'/></svg>"
        return desc, svg, "rgba(168,85,247,0.18)", "rgba(168,85,247,0.38)", "#C084FC"

    if action == "recommendation.approved":
        svg = "<svg width='16' height='16' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'><path d='M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z'/><path d='m9 12 2 2 4-4'/></svg>"
        return "Human approval received for retention intervention.", svg, "rgba(16,185,129,0.18)", "rgba(16,185,129,0.38)", "#34D399"

    if action == "recommendation.rejected":
        svg = "<svg width='16' height='16' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'><circle cx='12' cy='12' r='10'/><line x1='15' y1='9' x2='9' y2='15'/><line x1='9' y1='9' x2='15' y2='15'/></svg>"
        return "Retention recommendation rejected by reviewer.", svg, "rgba(239,68,68,0.18)", "rgba(239,68,68,0.38)", "#F87171"

    if action == "recommendation.simulated_execution":
        svg = "<svg width='16' height='16' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'><circle cx='12' cy='12' r='10'/><polygon points='10 8 16 12 10 16 10 8'/></svg>"
        return "Execute Agent completed an approved simulated task.", svg, "rgba(59,130,246,0.18)", "rgba(59,130,246,0.38)", "#60A5FA"

    if action == "intervention.outcome_recorded":
        status = details.get("outcome_status") or "updated"
        svg = "<svg width='16' height='16' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'><polyline points='22 7 13.5 15.5 8.5 10.5 2 17'/><polyline points='16 7 22 7 22 13'/></svg>"
        return f"Observed follow-up outcome recorded ({status}).", svg, "rgba(34,211,238,0.16)", "rgba(34,211,238,0.36)", "#22D3EE"

    if action in ("dataset.demo_import", "dataset.upload"):
        rows = details.get("rows") or details.get("row_count")
        desc = f"Customer dataset imported ({rows:,} records)." if rows else "Customer dataset imported into tenant workspace."
        svg = "<svg width='16' height='16' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'><ellipse cx='12' cy='5' rx='9' ry='3'/><path d='M3 5v14c0 1.66 4 3 9 3s9-1.34 9-3V5'/></svg>"
        return desc, svg, "rgba(34,211,238,0.16)", "rgba(34,211,238,0.36)", "#22D3EE"

    desc = _format_audit_description(action)
    svg = "<svg width='16' height='16' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'><polyline points='22 12 18 12 15 21 9 3 6 12 2 12'/></svg>"
    return desc, svg, "rgba(99,102,241,0.18)", "rgba(99,102,241,0.38)", "#818CF8"


def _format_audit_description(action: str) -> str:
    mapping = {
        "customer.analysis.started": "5-Agent workflow initiated for customer.",
        "recommendations.proposed": "Strategy Agent generated MCIA retention proposals.",
        "recommendation.approved": "Human approval received for retention action.",
        "recommendation.rejected": "Retention recommendation rejected by reviewer.",
        "recommendation.simulated_execution": "Execute Agent completed an approved simulated task.",
        "dataset.demo_import": "Demo customer dataset imported into tenant workspace.",
    }
    return mapping.get(action, action)


def _handle_decision(controller: DashboardController, decision: str, rec_id: str, note: str) -> None:
    if decision == "approve":
        ok, msg = controller.approve_recommendation(rec_id, note)
    else:
        ok, msg = controller.reject_recommendation(rec_id, note)
    st.session_state.pop(state_keys.ACTIVE_MCIA_MODAL_CUSTOMER, None)
    if ok:
        st.success(msg)
    else:
        st.error(msg)
    st.rerun()


def _close_mcia_modal() -> None:
    st.session_state.pop(state_keys.ACTIVE_MCIA_MODAL_CUSTOMER, None)
    st.rerun()


if __name__ == "__main__":
    render_dashboard_page()
