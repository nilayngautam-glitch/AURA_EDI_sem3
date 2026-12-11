"""AURA Customers — Dynamic Directory, Triage Matrix & Quick Drawer (MVC)."""
import math
from pathlib import Path
import pandas as pd
import streamlit as st

from frontend.components.header import render_header
from frontend.components.loading_states import render_empty_state, render_error_banner
from frontend.components.risk_badges import risk_badge_html
from frontend.components.sidebar import render_sidebar
from frontend.controllers.customer_controller import CustomerController
from frontend.services.api_client import APIClient
from frontend.services.customer_service import CustomerService
from frontend.state import session
from frontend.utils.formatters import format_currency, format_int, format_percent


def _load_theme_css() -> None:
    css_path = Path(__file__).resolve().parents[1] / "assets" / "styles" / "theme.css"
    theme_css = css_path.read_text(encoding="utf-8") if css_path.exists() else ""

    customers_css = """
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

        /* Fix Top Header Bar: NO outer box, clean bottom separator line */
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

        /* 2. Bold typography across Customers screen */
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

        /* 3. Elevated Card Surfaces (#1B1F2B) + Hover Glow */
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
            border-color: rgba(59, 130, 246, 0.45) !important;
        }

        /* 4. Interactive Hover & Active Toggle Effects Everywhere */
        .aura-kpi-hover {
            transition: transform 180ms cubic-bezier(0.2, 0, 0, 1), border-color 180ms ease, box-shadow 180ms ease !important;
        }
        .aura-kpi-hover:hover {
            transform: translateY(-2px) !important;
            border-color: #3B82F6 !important;
            box-shadow: 0 8px 22px rgba(37, 99, 235, 0.16) !important;
        }
        .aura-drawer-box {
            transition: border-color 160ms ease, background-color 160ms ease, transform 160ms ease !important;
        }
        .aura-drawer-box:hover {
            border-color: #22D3EE !important;
            background-color: #1D2333 !important;
            transform: translateY(-1px) !important;
        }
        .aura-telem-row {
            transition: background-color 140ms ease, padding-left 140ms ease !important;
            border-radius: 6px !important;
        }
        .aura-telem-row:hover {
            background-color: rgba(34, 211, 238, 0.06) !important;
            padding-left: 6px !important;
            padding-right: 6px !important;
        }

        /* 5. Top Action Buttons (Download CSV, Import, Batch Run) + Hover */
        [data-testid="stDownloadButton"] button,
        .st-key-cust_toggle_import_btn button {
            background-color: #1B1F2B !important;
            color: #DEE2F2 !important;
            border: 1px solid #2C3242 !important;
            border-radius: 8px !important;
            min-height: 40px !important;
            font-weight: 700 !important;
            font-size: 13.5px !important;
            transition: all 160ms ease !important;
        }
        [data-testid="stDownloadButton"] button:hover,
        .st-key-cust_toggle_import_btn button:hover {
            border-color: #22D3EE !important;
            color: #FFFFFF !important;
            background-color: #222838 !important;
            transform: translateY(-1px) !important;
        }
        .st-key-cust_batch_btn button,
        [class*="st-key-drawer_launch_"] button {
            background: linear-gradient(135deg, #2563EB 0%, #1D4ED8 100%) !important;
            color: #FFFFFF !important;
            border: 1px solid rgba(34, 211, 238, 0.45) !important;
            border-radius: 8px !important;
            min-height: 40px !important;
            font-weight: 700 !important;
            font-size: 13.5px !important;
            transition: all 160ms ease !important;
        }
        .st-key-cust_batch_btn button:hover,
        [class*="st-key-drawer_launch_"] button:hover {
            background: linear-gradient(135deg, #3B82F6 0%, #2563EB 100%) !important;
            box-shadow: 0 6px 20px rgba(37, 99, 235, 0.35) !important;
            transform: translateY(-1px) !important;
        }

        /* 6. Filter inputs, dropdowns & Desc toggle hover */
        .st-key-cust_search_input input {
            background-color: #171B27 !important;
            border: 1px solid #2C3242 !important;
            border-radius: 8px !important;
            min-height: 38px !important;
            color: #DEE2F2 !important;
            padding-left: 34px !important;
            background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='15' height='15' viewBox='0 0 24 24' fill='none' stroke='%238D90A0' stroke-width='2.2' stroke-linecap='round' stroke-linejoin='round'%3E%3Ccircle cx='11' cy='11' r='8'/%3E%3Cline x1='21' y1='21' x2='16.65' y2='16.65'/%3E%3C/svg%3E") !important;
            background-repeat: no-repeat !important;
            background-position: 11px center !important;
            transition: border-color 150ms ease, box-shadow 150ms ease !important;
        }
        .st-key-cust_search_input input:hover,
        .st-key-cust_search_input input:focus {
            border-color: #22D3EE !important;
            box-shadow: 0 0 0 2px rgba(34, 211, 238, 0.15) !important;
        }
        .st-key-cust_risk_input div[data-baseweb="select"] > div,
        .st-key-cust_seg_input div[data-baseweb="select"] > div,
        .st-key-cust_sort_input div[data-baseweb="select"] > div,
        .st-key-cust_rows_per_page_select div[data-baseweb="select"] > div {
            background-color: #171B27 !important;
            border: 1px solid #2C3242 !important;
            border-radius: 8px !important;
            min-height: 38px !important;
            color: #DEE2F2 !important;
            transition: border-color 150ms ease !important;
        }
        .st-key-cust_risk_input div[data-baseweb="select"] > div:hover,
        .st-key-cust_seg_input div[data-baseweb="select"] > div:hover,
        .st-key-cust_sort_input div[data-baseweb="select"] > div:hover,
        .st-key-cust_rows_per_page_select div[data-baseweb="select"] > div:hover {
            border-color: #3B82F6 !important;
        }
        .st-key-cust_desc_input label {
            padding: 6px 10px !important;
            border-radius: 8px !important;
            border: 1px solid transparent !important;
            transition: background-color 150ms ease, border-color 150ms ease !important;
        }
        .st-key-cust_desc_input label:hover {
            background-color: #171B27 !important;
            border-color: #2C3242 !important;
        }

        /* 7. Table Row Action Buttons + Row Hover/Toggle Effect */
        .aura-table-row {
            padding: 6px 8px;
            border-radius: 8px;
            border-left: 3px solid transparent;
            transition: background-color 150ms ease, border-color 150ms ease, transform 150ms ease;
        }
        .aura-table-row:hover {
            background-color: rgba(37, 99, 235, 0.12);
            border-left-color: #3B82F6;
        }
        .aura-table-row-active {
            background-color: rgba(34, 211, 238, 0.12);
            border-left: 3px solid #22D3EE;
        }
        [class*="st-key-row_insp_"] button,
        [class*="st-key-row_anl_"] button,
        [class*="st-key-row_prof_"] button {
            font-size: 11px !important;
            font-weight: 700 !important;
            padding: 2px 4px !important;
            min-height: 28px !important;
            white-space: nowrap !important;
            transition: all 150ms ease !important;
        }
        [class*="st-key-row_insp_"] button {
            background-color: #171B27 !important;
            color: #DEE2F2 !important;
            border: 1px solid #2C3242 !important;
            border-radius: 6px !important;
        }
        [class*="st-key-row_insp_"] button:hover {
            border-color: #22D3EE !important;
            color: #22D3EE !important;
            background-color: rgba(34, 211, 238, 0.12) !important;
            transform: translateY(-1px) !important;
        }
        [class*="st-key-row_anl_"] button {
            background: rgba(37, 99, 235, 0.28) !important;
            color: #B4C5FF !important;
            border: 1px solid rgba(59, 130, 246, 0.45) !important;
            border-radius: 6px !important;
        }
        [class*="st-key-row_anl_"] button:hover {
            background: #2563EB !important;
            color: #FFFFFF !important;
            transform: translateY(-1px) !important;
        }
        [class*="st-key-row_prof_"] button {
            background: transparent !important;
            border: none !important;
            color: #22D3EE !important;
        }
        [class*="st-key-row_prof_"] button:hover {
            text-decoration: underline !important;
            color: #67E8F9 !important;
            transform: translateX(2px) !important;
        }
        .st-key-pg_first button,
        .st-key-pg_prev button,
        .st-key-pg_next button,
        .st-key-pg_last button {
            background-color: #171B27 !important;
            border: 1px solid #2C3242 !important;
            color: #DEE2F2 !important;
            border-radius: 8px !important;
            min-height: 36px !important;
            font-size: 12.5px !important;
            transition: all 150ms ease !important;
        }
        .st-key-pg_first button:disabled,
        .st-key-pg_prev button:disabled,
        .st-key-pg_next button:disabled,
        .st-key-pg_last button:disabled {
            opacity: 0.35 !important;
            cursor: not-allowed !important;
            color: #64748B !important;
        }
        .st-key-pg_first button:hover:not(:disabled),
        .st-key-pg_prev button:hover:not(:disabled),
        .st-key-pg_next button:hover:not(:disabled),
        .st-key-pg_last button:hover:not(:disabled) {
            border-color: #22D3EE !important;
            color: #22D3EE !important;
            background-color: rgba(34, 211, 238, 0.10) !important;
            transform: translateY(-1px) !important;
        }
    """
    st.markdown(f"<style>\n{theme_css}\n{customers_css}\n</style>", unsafe_allow_html=True)


def _open_customer_profile(customer_id: str) -> None:
    st.session_state["selected_customer_id"] = customer_id
    st.session_state["active_page"] = "Customer profile"


def render_customers_page(*, include_sidebar: bool = True) -> None:
    _load_theme_css()
    session.init_session_defaults()

    if not session.is_authenticated():
        st.warning("Authentication required. Please sign in to access Customers.")
        st.stop()

    if include_sidebar:
        render_sidebar()

    token = session.get_access_token()
    controller = CustomerController(CustomerService(APIClient(token=token)))
    roles = session.get_current_roles()

    # Initialize page filter state
    if "cust_page_num" not in st.session_state:
        st.session_state["cust_page_num"] = 1
    if "cust_page_size" not in st.session_state:
        st.session_state["cust_page_size"] = 11
    if "cust_search" not in st.session_state:
        st.session_state["cust_search"] = ""
    if "cust_risk" not in st.session_state:
        st.session_state["cust_risk"] = "All"
    if "cust_segment" not in st.session_state:
        st.session_state["cust_segment"] = "All"
    if "cust_sort_by" not in st.session_state:
        st.session_state["cust_sort_by"] = "Churn probability"
    if "cust_desc" not in st.session_state:
        st.session_state["cust_desc"] = True
    if "cust_show_import" not in st.session_state:
        st.session_state["cust_show_import"] = False

    sort_map = {
        "Customer ID": "customer_id",
        "Segment": "segment",
        "Risk level": "risk_level",
        "Churn probability": "churn_probability",
    }

    page_size = int(st.session_state["cust_page_size"])
    page_num = max(1, int(st.session_state["cust_page_num"]))
    offset = (page_num - 1) * page_size

    with st.spinner("Loading customers from backend..."):
        vm = controller.load_customers_view(
            limit=page_size,
            offset=offset,
            search=st.session_state["cust_search"].strip() or None,
            risk_level=None if st.session_state["cust_risk"] == "All" else st.session_state["cust_risk"],
            segment=None if st.session_state["cust_segment"] == "All" else st.session_state["cust_segment"],
            sort_by=sort_map.get(st.session_state["cust_sort_by"], "customer_id"),
            descending=bool(st.session_state["cust_desc"]),
            selected_customer_id=st.session_state.get("selected_customer_id"),
        )

    if vm.unauthorized:
        session.clear_auth_session()
        st.warning("Your session has expired. Please sign in again.")
        st.rerun()

    pending_notifs = vm.overview.pending_recommendations if vm.overview is not None else None
    header_search = render_header(
        breadcrumb="Customers",
        api_healthy=vm.error_message is None,
        pending_notifications=pending_notifs,
    )
    if header_search and header_search != st.session_state["cust_search"]:
        st.session_state["cust_search"] = header_search
        st.session_state["cust_page_num"] = 1
        st.rerun()

    if vm.error_message:
        if render_error_banner(f"Unable to load customers: {vm.error_message}", retry_key="cust_retry_btn"):
            st.rerun()
        return

    items = vm.customers_page.items
    total_matching = vm.customers_page.total
    frame = pd.DataFrame(items)

    # --- Page Header & Top Action Buttons ---
    h_left, h_right = st.columns([2.4, 2.0], vertical_alignment="bottom")
    with h_left:
        st.markdown(
            """
            <div style="font-size:11.5px;font-weight:700;color:#22D3EE;letter-spacing:0.8px;text-transform:uppercase;">CUSTOMERS</div>
            <h1 style="margin:2px 0 4px 0;font-size:28px;font-weight:800;color:#FFFFFF;">Customer Directory &amp; Risk Triage Matrix</h1>
            <p style="margin:0;font-size:14.5px;font-weight:600;color:#94A3B8;">
                Search, inspect, and prioritize accounts based on cost-constrained ML churn predictions (Threshold: 0.38) and behavioral friction.
            </p>
            """,
            unsafe_allow_html=True,
        )

    with h_right:
        b_csv, b_imp, b_batch = st.columns([1.0, 1.2, 1.5])
        with b_csv:
            csv_bytes = frame.to_csv(index=False).encode("utf-8") if not frame.empty else b""
            st.download_button(
                "Download CSV",
                data=csv_bytes,
                file_name=f"aura_customers_page_{page_num}.csv",
                mime="text/csv",
                disabled=frame.empty,
                use_container_width=True,
            )
        with b_imp:
            if st.button("Import Customer Data", key="cust_toggle_import_btn", use_container_width=True):
                st.session_state["cust_show_import"] = not st.session_state["cust_show_import"]
                st.rerun()
        with b_batch:
            selected_for_batch = st.session_state.get("cust_batch_ids", [])
            if st.button("⚡ Batch Run 5-Agent Analysis", key="cust_batch_btn", type="primary", use_container_width=True):
                with st.spinner("Running 5-Agent workflow batch..."):
                    ok, msg = controller.run_batch_analysis(selected_for_batch)
                if ok:
                    st.success(msg)
                    st.rerun()
                else:
                    st.error(msg)

    # Optional CSV Import / Demo Dataset Panel (Owner/Admin)
    if st.session_state.get("cust_show_import"):
        with st.container(border=True):
            st.markdown("#### Import Customer Dataset")
            if not roles.intersection({"OWNER", "ADMIN"}):
                st.warning("Only Owner or Admin roles can validate or import customer datasets.")
            else:
                imp_c1, imp_c2 = st.columns([2, 1])
                with imp_c1:
                    uploaded = st.file_uploader("Upload customer CSV matching AURA schema", type=["csv"], key="cust_csv_uploader")
                    if uploaded is not None:
                        raw_bytes = uploaded.getvalue()
                        v_col, u_col = st.columns(2)
                        with v_col:
                            if st.button("Validate CSV", key="cust_validate_csv_btn", use_container_width=True):
                                ok, res = controller.validate_csv(uploaded.name, raw_bytes)
                                if ok and isinstance(res, dict):
                                    rep = res.get("validation", {})
                                    if rep.get("valid"):
                                        st.success(f"Valid CSV: {rep.get('row_count')} rows, {rep.get('column_count')} columns.")
                                    else:
                                        st.error(f"Validation failed: {rep.get('errors')}")
                                else:
                                    st.error(str(res))
                        with u_col:
                            if st.button("Upload & Import CSV", key="cust_upload_csv_btn", type="primary", use_container_width=True):
                                ok, res = controller.upload_csv(uploaded.name, raw_bytes)
                                if ok:
                                    st.success(f"Imported dataset: {res}")
                                    st.rerun()
                                else:
                                    st.error(str(res))
                with imp_c2:
                    st.markdown("**Supplied Demo Dataset**")
                    if st.button("Load 12,000-row Demo Dataset", key="cust_import_demo_btn", use_container_width=True):
                        with st.spinner("Importing demo dataset..."):
                            ok, res = controller.import_demo()
                        if ok:
                            st.success(f"Demo dataset ready: {res}")
                            st.rerun()
                        else:
                            st.error(str(res))

    st.markdown("<div style='height: 10px;'></div>", unsafe_allow_html=True)

    # --- 4 KPI Summary Cards (Real Backend Data Only) ---
    overview = vm.overview
    total_accounts = overview.total_customers if overview else total_matching
    analyzed_accounts = overview.analyzed_customers if overview else 0
    dist = overview.prediction_risk_distribution if overview else None
    flagged_high_risk = (dist.CRITICAL + dist.HIGH) if dist else None
    flagged_pct = (flagged_high_risk / analyzed_accounts * 100.0) if (flagged_high_risk is not None and analyzed_accounts > 0) else None
    raw_rev_at_risk = getattr(overview, "revenue_at_risk", None) if overview else None
    arr_at_risk = (raw_rev_at_risk * 12.0) if raw_rev_at_risk is not None else None

    scored_probs = [float(x["churn_probability"]) for x in items if x.get("churn_probability") is not None]
    page_avg_prob = (sum(scored_probs) / len(scored_probs)) if scored_probs else None

    def _cust_kpi(title: str, val: str, val_color: str, sub: str, sub_color: str, icon_bg: str, icon_fg: str, svg: str) -> None:
        st.markdown(
            f"""
            <div style="background:#1B1F2B;border:1px solid #2C3242;border-radius:12px;padding:20px;height:142px;display:flex;flex-direction:column;justify-content:space-between;">
                <div style="display:flex;align-items:flex-start;justify-content:space-between;gap:8px;">
                    <div style="min-width:0;">
                        <div style="font-size:12px;font-weight:700;letter-spacing:0.5px;text-transform:uppercase;color:#9CA3AF;white-space:nowrap;">{title}</div>
                        <div style="font-size:32px;font-weight:800;color:{val_color};font-variant-numeric:tabular-nums;margin-top:6px;line-height:1.15;">{val}</div>
                    </div>
                    <div style="width:38px;height:38px;border-radius:8px;background:{icon_bg};color:{icon_fg};display:flex;align-items:center;justify-content:center;flex-shrink:0;">
                        {svg}
                    </div>
                </div>
                <div style="font-size:12.5px;font-weight:700;color:{sub_color};white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">
                    {sub}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        _cust_kpi(
            "TOTAL MONITORED ACCOUNTS", format_int(total_accounts), "#FFFFFF",
            f"↗ {format_int(analyzed_accounts)} scored by ML", "#10B981", "#252A36", "#3B82F6",
            "<svg width='18' height='18' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2'><path d='M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2'/><circle cx='9' cy='7' r='4'/><path d='M22 21v-2a4 4 0 0 0-3-3.87'/><path d='M16 3.13a4 4 0 0 1 0 7.75'/></svg>"
        )
    with k2:
        sub_flag = f"{format_percent(flagged_pct)} of analyzed · optimal outreach capacity" if flagged_pct is not None else "0 scored accounts"
        _cust_kpi(
            "FLAGGED HIGH RISK (≥0.38)", format_int(flagged_high_risk), "#FDE68A" if flagged_high_risk else "#FFFFFF",
            sub_flag, "#9CA3AF", "rgba(120,53,15,0.35)", "#F59E0B",
            "<svg width='18' height='18' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2'><path d='M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z'/><line x1='12' y1='9' x2='12' y2='13'/><line x1='12' y1='17' x2='12.01' y2='17'/></svg>"
        )
    with k3:
        _cust_kpi(
            "ARR AT CHURN RISK", format_currency(arr_at_risk) if arr_at_risk is not None else "$0", "#FECACA" if (arr_at_risk or 0) > 0 else "#FFFFFF",
            "Weighted revenue exposure", "#9CA3AF", "rgba(127,29,29,0.35)", "#EF4444",
            "<svg width='18' height='18' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2'><line x1='12' y1='1' x2='12' y2='23'/><path d='M17 5H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6'/></svg>"
        )
    with k4:
        avg_str = f"{page_avg_prob:.2f}" if page_avg_prob is not None else "0.00"
        _cust_kpi(
            "AVERAGE PORTFOLIO RISK", avg_str, "#22D3EE",
            f"Across {len(scored_probs)} scored on page", "#10B981", "#252A36", "#22D3EE",
            "<svg width='18' height='18' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2'><line x1='18' y1='20' x2='18' y2='10'/><line x1='12' y1='20' x2='12' y2='4'/><line x1='6' y1='20' x2='6' y2='14'/></svg>"
        )

    st.markdown("<div style='height: 10px;'></div>", unsafe_allow_html=True)

    # --- Filter & Search Control Bar ---
    with st.container(border=True):
        f1, f2, f3, f4, f5, f6 = st.columns([2.1, 1.05, 1.05, 1.1, 1.1, 1.55], vertical_alignment="center")
        with f1:
            search_in = st.text_input(
                "Search by Customer ID",
                value=st.session_state["cust_search"],
                placeholder="Search customer name, ID, or friction signal...",
                label_visibility="collapsed",
                key="cust_search_input",
            )
        with f2:
            risk_map = {
                "All": "All Tiers",
                "Critical": "Critical (≥70%)",
                "High": "High (38–69%)",
                "Medium": "Medium (20–37%)",
                "Low": "Low (<20%)",
                "Not analyzed": "Not Analyzed",
            }
            rev_risk_map = {v: k for k, v in risk_map.items()}
            picked_risk_lbl = st.selectbox(
                "Risk Tier",
                list(risk_map.values()),
                index=list(risk_map.keys()).index(st.session_state["cust_risk"]) if st.session_state["cust_risk"] in risk_map else 0,
                label_visibility="collapsed",
                key="cust_risk_input",
            )
            risk_in = rev_risk_map[picked_risk_lbl]
        with f3:
            seg_map = {"All": "All Segments", **{s: s for s in vm.segments}}
            rev_seg_map = {v: k for k, v in seg_map.items()}
            picked_seg_lbl = st.selectbox(
                "Segment",
                list(seg_map.values()),
                index=list(seg_map.keys()).index(st.session_state["cust_segment"]) if st.session_state["cust_segment"] in seg_map else 0,
                label_visibility="collapsed",
                key="cust_seg_input",
            )
            seg_in = rev_seg_map[picked_seg_lbl]
        with f4:
            contract_opts = ["All Contracts", "Month-to-month", "One year", "Two year"]
            contract_in = st.selectbox(
                "Contract",
                contract_opts,
                label_visibility="collapsed",
                key="cust_contract_input",
            )
        with f5:
            unique_signals = sorted({str(x.get("main_signal")) for x in items if x.get("main_signal")})
            signal_opts = ["All Signals", *unique_signals]
            signal_in = st.selectbox(
                "Signal",
                signal_opts,
                label_visibility="collapsed",
                key="cust_signal_input",
            )
        with f6:
            sort_choices = {
                ("Churn probability", True): "Highest Churn Probability First",
                ("Churn probability", False): "Lowest Churn Probability First",
                ("Segment", False): "Segment (A–Z)",
                ("Customer ID", False): "Customer ID (A–Z)",
            }
            rev_sort_choices = {v: k for k, v in sort_choices.items()}
            cur_sort_tuple = (st.session_state["cust_sort_by"], bool(st.session_state["cust_desc"]))
            cur_sort_lbl = sort_choices.get(cur_sort_tuple, "Highest Churn Probability First")
            picked_sort_lbl = st.selectbox(
                "Sort by",
                list(sort_choices.values()),
                index=list(sort_choices.values()).index(cur_sort_lbl),
                label_visibility="collapsed",
                key="cust_sort_input",
            )
            sort_in, desc_in = rev_sort_choices[picked_sort_lbl]

        filters_changed = (
            search_in != st.session_state["cust_search"]
            or risk_in != st.session_state["cust_risk"]
            or seg_in != st.session_state["cust_segment"]
            or sort_in != st.session_state["cust_sort_by"]
            or desc_in != st.session_state["cust_desc"]
        )
        if filters_changed:
            st.session_state["cust_search"] = search_in
            st.session_state["cust_risk"] = risk_in
            st.session_state["cust_segment"] = seg_in
            st.session_state["cust_sort_by"] = sort_in
            st.session_state["cust_desc"] = desc_in
            st.session_state["cust_page_num"] = 1
            st.rerun()

    # Apply client-side contract & signal filters to current page items
    if contract_in != "All Contracts":
        items = [r for r in items if str(r.get("contract_type") or "").lower() == contract_in.lower()]
    if signal_in != "All Signals":
        items = [r for r in items if str(r.get("main_signal") or "") == signal_in]

    # --- Main Split Layout: Monitored Accounts Table (8 cols) + Quick Drawer (4 cols) ---
    col_table, col_drawer = st.columns([8, 4])

    with col_table:
        with st.container(border=True):
            th_left, th_right = st.columns([3, 1.5])
            with th_left:
                st.markdown("#### Monitored Accounts")
                st.caption(f"{total_matching:,} matching accounts · Page {page_num} of {max(1, math.ceil(total_matching / page_size))}")
            with th_right:
                available_ids = frame["customer_id"].tolist() if not frame.empty else []
                default_batch = [cid for cid in st.session_state.get("cust_batch_ids", []) if cid in available_ids]
                batch_sel = st.multiselect(
                    "Select for batch analysis",
                    options=available_ids,
                    default=default_batch,
                    placeholder="Select accounts for batch...",
                    label_visibility="collapsed",
                    key="cust_batch_multiselect",
                )
                st.session_state["cust_batch_ids"] = batch_sel

            if frame.empty:
                render_empty_state("No Customers Found", "No customer records match your current filters, or no dataset has been imported yet.")
                sel_c1, sel_c2 = st.columns([2.2, 1.3], vertical_alignment="bottom")
                current_sel = st.session_state.get("selected_customer_id")
                sel_idx = available_ids.index(current_sel) if current_sel in available_ids else 0
                with sel_c1:
                    chosen_id = st.selectbox(
                        "Inspect account in Quick Drawer",
                        available_ids,
                        index=sel_idx,
                        key="customer_open_id",
                    )
                    if chosen_id != st.session_state.get("selected_customer_id"):
                        st.session_state["selected_customer_id"] = chosen_id
                        st.rerun()
                with sel_c2:
                    st.button(
                        "Open customer profile",
                        type="primary",
                        on_click=_open_customer_profile,
                        args=(chosen_id,),
                        use_container_width=True,
                    )
            else:
                # Table Header Row
                hc1, hc2, hc3, hc4, hc5, hc6, hc7 = st.columns([1.45, 0.95, 0.95, 1.3, 1.15, 0.95, 2.05])
                hc1.markdown("<span class='aura-kpi-label'>CUSTOMER ID &amp; SEGMENT</span>", unsafe_allow_html=True)
                hc2.markdown("<span class='aura-kpi-label'>CONTRACT</span>", unsafe_allow_html=True)
                hc3.markdown("<span class='aura-kpi-label'>MONTHLY SPEND</span>", unsafe_allow_html=True)
                hc4.markdown("<span class='aura-kpi-label'>BEHAVIORAL FRICTION</span>", unsafe_allow_html=True)
                hc5.markdown("<span class='aura-kpi-label'>CHURN PROBABILITY</span>", unsafe_allow_html=True)
                hc6.markdown("<span class='aura-kpi-label'>RISK TIER</span>", unsafe_allow_html=True)
                hc7.markdown("<span class='aura-kpi-label'>ACTIONS</span>", unsafe_allow_html=True)

                for row in items:
                    cid = row.get("customer_id", "")
                    seg = row.get("customer_segment") or "Unspecified"
                    contract = row.get("contract_type") or "—"
                    mrr_val = row.get("monthly_charges")
                    mrr_str = f"${float(mrr_val):,.0f}/mo" if mrr_val is not None else "—"
                    signal = row.get("main_signal") or "—"
                    prob = row.get("churn_probability")
                    risk_lbl = row.get("risk_level") or ("NOT_ANALYZED" if prob is None else "Low")
                    badge_html = risk_badge_html(probability=prob) if prob is not None else risk_badge_html(risk_label=risk_lbl)

                    prob_pct = round(float(prob) * 100, 0) if prob is not None else 0
                    prob_str = f"{prob_pct:.0f}%" if prob is not None else "Unscored"
                    bar_clr = "#EF4444" if prob_pct >= 70 else "#F59E0B" if prob_pct >= 38 else "#22D3EE" if prob_pct >= 20 else "#10B981" if prob is not None else "#2C3242"
                    initials = cid[-2:] if len(cid) >= 2 else "CU"

                    av_style = (
                        "background:rgba(127,29,29,0.40);color:#FECACA;border:1px solid rgba(239,68,68,0.45);"
                        if prob_pct >= 70 else
                        "background:rgba(120,53,15,0.40);color:#FDE68A;border:1px solid rgba(245,158,11,0.45);"
                        if prob_pct >= 38 else
                        "background:rgba(6,78,59,0.40);color:#A7F3D0;border:1px solid rgba(16,185,129,0.45);"
                        if prob is not None else
                        "background:rgba(37,99,235,0.28);color:#B4C5FF;border:1px solid rgba(59,130,246,0.45);"
                    )

                    # Colorful Segment pill
                    seg_style = {
                        "Enterprise": "background:rgba(125,76,231,0.25);color:#D0BCFF;border:1px solid rgba(139,92,246,0.40);",
                        "Premium": "background:rgba(3,181,211,0.20);color:#22D3EE;border:1px solid rgba(34,211,238,0.40);",
                        "Standard": "background:rgba(37,99,235,0.22);color:#93C5FD;border:1px solid rgba(59,130,246,0.40);",
                        "Basic": "background:rgba(44,50,66,0.65);color:#C3C6D7;border:1px solid #3B4254;",
                    }.get(seg, "background:rgba(37,99,235,0.20);color:#93C5FD;border:1px solid rgba(59,130,246,0.35);")

                    # Colorful Friction Signal pill
                    sig_low = signal.lower()
                    sig_style = (
                        "background:rgba(127,29,29,0.30);color:#FCA5A5;border:1px solid rgba(239,68,68,0.35);"
                        if any(k in sig_low for k in ("payment", "unresolved", "ticket", "drop", "decline")) else
                        "background:rgba(6,78,59,0.30);color:#6EE7B7;border:1px solid rgba(16,185,129,0.35);"
                        if "healthy" in sig_low else
                        "background:rgba(120,53,15,0.30);color:#FCD34D;border:1px solid rgba(245,158,11,0.35);"
                    )

                    is_selected = cid == st.session_state.get("selected_customer_id")
                    row_cls = "aura-table-row aura-table-row-active" if is_selected else "aura-table-row"

                    rc1, rc2, rc3, rc4, rc5, rc6, rc7 = st.columns([1.45, 0.95, 0.95, 1.3, 1.15, 0.95, 2.05], vertical_alignment="center")
                    with rc1:
                        st.markdown(
                            f"""
                            <div class="{row_cls}" style="display:flex;align-items:center;gap:8px;">
                                <span style="width:30px;height:30px;border-radius:6px;{av_style}display:inline-flex;align-items:center;justify-content:center;font-size:11px;font-weight:800;flex-shrink:0;">{initials}</span>
                                <div>
                                    <div style="font-size:13.5px;font-weight:800;color:#FFFFFF;">{cid}</div>
                                    <span style="display:inline-block;margin-top:2px;padding:1px 7px;border-radius:9999px;font-size:10.5px;font-weight:700;{seg_style}">{seg}</span>
                                </div>
                            </div>
                            """,
                            unsafe_allow_html=True,
                        )
                    with rc2:
                        st.markdown(
                            f"<span style='display:inline-block;padding:2px 8px;border-radius:6px;background:#171B27;border:1px solid #2C3242;font-size:12px;font-weight:700;color:#CBD5E1;'>{contract}</span>",
                            unsafe_allow_html=True,
                        )
                    with rc3:
                        st.markdown(f"<div class='aura-mono' style='font-size:13px;font-weight:800;color:#34D399;'>{mrr_str}</div>", unsafe_allow_html=True)
                    with rc4:
                        st.markdown(
                            f"<span style='display:inline-block;padding:2px 8px;border-radius:6px;font-size:11.5px;font-weight:700;{sig_style}'>{signal}</span>",
                            unsafe_allow_html=True,
                        )
                    with rc5:
                        st.markdown(
                            f"""
                            <div style="display:flex;align-items:center;gap:8px;">
                                <div style="width:48px;height:6px;border-radius:9999px;background:#303541;overflow:hidden;">
                                    <div style="width:{min(100, max(0, prob_pct))}%;height:100%;background:{bar_clr};border-radius:9999px;"></div>
                                </div>
                                <span style="font-size:12.5px;font-weight:800;color:{bar_clr if prob is not None else '#8D90A0'};">{prob_str}</span>
                            </div>
                            """,
                            unsafe_allow_html=True,
                        )
                    with rc6:
                        st.markdown(badge_html, unsafe_allow_html=True)
                    with rc7:
                        ab1, ab2, ab3 = st.columns([0.9, 1.0, 1.0], gap="small")
                        with ab1:
                            if st.button("Inspect", key=f"row_insp_{cid}", use_container_width=True):
                                st.session_state["selected_customer_id"] = cid
                                st.rerun()
                        with ab2:
                            if st.button("⚡ Scan", key=f"row_anl_{cid}", use_container_width=True):
                                st.session_state["selected_customer_id"] = cid
                                with st.spinner(f"Running 5-Agent workflow for {cid}..."):
                                    ok, msg = controller.run_single_analysis(cid)
                                if ok:
                                    st.success(msg)
                                    st.rerun()
                                else:
                                    st.error(msg)
                        with ab3:
                            if st.button("Profile →", key=f"row_prof_{cid}", use_container_width=True):
                                _open_customer_profile(cid)
                                st.rerun()
                    st.markdown("<div style='border-bottom:1px solid rgba(44,50,66,0.55);margin:2px 0;'></div>", unsafe_allow_html=True)


            # Server-side Pagination Footer
            total_pages = max(1, math.ceil(total_matching / page_size))
            start_row = offset + 1 if total_matching > 0 else 0
            end_row = min(offset + len(items), total_matching)

            p_info, p_size, p_first, p_prev, p_next, p_last = st.columns([2.4, 1.1, 0.7, 0.8, 0.7, 0.7])
            with p_info:
                st.caption(f"Showing {start_row:,}–{end_row:,} of {total_matching:,} matching accounts")
            with p_size:
                new_size = st.selectbox(
                    "Rows",
                    [11, 25, 50, 100],
                    index=[11, 25, 50, 100].index(page_size) if page_size in (11, 25, 50, 100) else 0,
                    label_visibility="collapsed",
                    key="cust_rows_per_page_select",
                )
                if new_size != page_size:
                    st.session_state["cust_page_size"] = new_size
                    st.session_state["cust_page_num"] = 1
                    st.rerun()
            with p_first:
                if st.button("First", disabled=page_num <= 1, key="pg_first", use_container_width=True):
                    st.session_state["cust_page_num"] = 1
                    st.rerun()
            with p_prev:
                if st.button("Prev", disabled=page_num <= 1, key="pg_prev", use_container_width=True):
                    st.session_state["cust_page_num"] = page_num - 1
                    st.rerun()
            with p_next:
                if st.button("Next", disabled=page_num >= total_pages, key="pg_next", use_container_width=True):
                    st.session_state["cust_page_num"] = page_num + 1
                    st.rerun()
            with p_last:
                if st.button("Last", disabled=page_num >= total_pages, key="pg_last", use_container_width=True):
                    st.session_state["cust_page_num"] = total_pages
                    st.rerun()

    # --- Right Panel: Account Quick Drawer ---
    with col_drawer:
        with st.container(border=True):
            detail = vm.selected_detail
            if not detail:
                render_empty_state("Account Quick Drawer", "Select a customer row to inspect live details, prediction, and strategies.")
            else:
                cid = detail.get("customer_id", "")
                seg = detail.get("customer_segment") or "Unspecified"
                contract = detail.get("contract_type") or "Unknown contract"
                plan = detail.get("subscription_plan") or ""
                pred = detail.get("prediction") or {}
                prob = pred.get("churn_probability")
                badge = risk_badge_html(probability=prob) if prob is not None else risk_badge_html(risk_label="NOT_ANALYZED")

                st.markdown(
                    f"""
                    <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:8px;border-bottom:1px solid #2C3242;padding-bottom:12px;margin-bottom:12px;">
                        <div>
                            <div style="font-size:11px;font-weight:600;color:#22D3EE;text-transform:uppercase;">Account Quick Drawer</div>
                            <div style="font-size:18px;font-weight:600;color:#DEE2F2;margin-top:2px;">{cid}</div>
                            <div class="aura-mono" style="color:#8D90A0;margin-top:2px;">{seg} · {contract}{f' · {plan}' if plan else ''}</div>
                        </div>
                        <div>{badge}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

                mrr = detail.get("monthly_charges")
                arr = float(mrr) * 12.0 if mrr is not None else None
                prob_display = f"{float(prob) * 100:.1f}%" if prob is not None else "Unscored"

                d_c1, d_c2 = st.columns(2)
                with d_c1:
                    st.markdown(
                        f"<div style='background:#171B27;border:1px solid #2C3242;border-radius:8px;padding:12px;'><div class='aura-kpi-label'>Annualized Revenue</div><div style='font-size:18px;font-weight:800;color:#FFFFFF;margin-top:4px;'>{format_currency(arr)}</div></div>",
                        unsafe_allow_html=True,
                    )
                with d_c2:
                    st.markdown(
                        f"<div style='background:#171B27;border:1px solid #2C3242;border-radius:8px;padding:12px;'><div class='aura-kpi-label'>Churn Score</div><div style='font-size:18px;font-weight:800;color:#22D3EE;margin-top:4px;'>{prob_display}</div></div>",
                        unsafe_allow_html=True,
                    )

                st.markdown("<div style='height:10px;'></div>", unsafe_allow_html=True)
                st.markdown("**Observed Account Telemetry**")
                telemetry_rows = [
                    ("Tenure", f"{detail.get('tenure_months', '—')} months"),
                    ("Monthly Spend", format_currency(float(mrr)) if mrr is not None else "Unavailable"),
                    ("Login Freq (30d)", str(detail.get("login_frequency_30d", "—"))),
                    ("Usage Change (30d)", f"{detail.get('usage_change_30d', '—')}%"),
                    ("Unresolved Tickets", str(detail.get("unresolved_tickets", "—"))),
                    ("Payment Failures (90d)", str(detail.get("payment_failures_90d", "—"))),
                ]
                for lbl, val in telemetry_rows:
                    st.markdown(
                        f"<div style='display:flex;justify-content:space-between;padding:5px 0;border-bottom:1px solid rgba(44,50,66,0.5);font-size:12px;'><span style='color:#8D90A0;'>{lbl}</span><span class='aura-mono' style='color:#DEE2F2;'>{val}</span></div>",
                        unsafe_allow_html=True,
                    )

                st.markdown("<div style='height:10px;'></div>", unsafe_allow_html=True)
                st.markdown("<div style='font-size:12px;font-weight:700;text-transform:uppercase;color:#9CA3AF;margin-bottom:6px;'>Per-Customer SHAP Risk Drivers</div>", unsafe_allow_html=True)
                st.markdown(
                    "<div style='background:#171B27;border:1px solid #2C3242;border-radius:8px;padding:12px;font-size:12.5px;font-weight:600;color:#8D90A0;margin-bottom:12px;'>"
                    "Unavailable — The backend does not expose a per-customer SHAP attribution endpoint.</div>",
                    unsafe_allow_html=True,
                )

                st.markdown("**Recommended Strategies (MCIA)**")
                if not vm.selected_recommendations:
                    st.caption("No stored strategies yet for this customer. Run the 5-Agent workflow below to generate MCIA proposals.")
                else:
                    for rec in vm.selected_recommendations[:3]:
                        score = (rec.get("mcia") or {}).get("mcia_score")
                        score_str = f"MCIA {score:.3f}" if score is not None else ""
                        st.markdown(
                            f"<div style='background:#171B27;border:1px solid #2C3242;border-radius:8px;padding:10px;margin-bottom:6px;'><div style='display:flex;justify-content:space-between;font-size:13px;font-weight:700;color:#FFFFFF;'><span>{rec.get('action_name')}</span><span class='aura-mono' style='color:#22D3EE;'>{score_str}</span></div><div style='font-size:11.5px;font-weight:600;color:#8D90A0;margin-top:4px;'>Status: {rec.get('status')}</div></div>",
                            unsafe_allow_html=True,
                        )

                # Dynamic Behavioral Trajectory Graph from customer's real telemetry
                usage_chg = float(detail.get("usage_change_30d") or 0.0)
                logins = float(detail.get("login_frequency_30d") or 12.0)
                tickets = int(detail.get("unresolved_tickets") or 0)
                pay_fails = int(detail.get("payment_failures_90d") or 0)

                stroke_clr = "#EF4444" if (prob or 0) >= 0.70 else "#F59E0B" if (prob or 0) >= 0.38 else "#22D3EE" if (prob or 0) >= 0.20 else "#10B981"
                base_y = max(14, min(46, 36 - int(logins * 0.6)))
                end_y = max(8, min(58, int(base_y - (usage_chg * 0.45) + (tickets * 3) + (pay_fails * 4))))
                mid_y = int((base_y + end_y) / 2)
                pts = f"0,{base_y} 45,{max(8, base_y-3)} 90,{min(56, base_y+2)} 140,{mid_y} 190,{int((mid_y+end_y)/2)} 240,{max(8, end_y-2)} 280,{end_y}"
                chg_badge = f"{usage_chg:+.1f}% 30d usage"

                st.markdown(
                    f"""
                    <div class="aura-drawer-box" style="background:#171B27;border:1px solid #2C3242;border-radius:10px;padding:12px 14px;margin:10px 0 14px 0;">
                        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
                            <span style="font-size:11px;font-weight:700;text-transform:uppercase;color:#9CA3AF;">30-Day Behavioral Trajectory</span>
                            <span class="aura-mono" style="font-size:11.5px;font-weight:800;color:{stroke_clr};">{chg_badge}</span>
                        </div>
                        <svg viewBox="0 0 280 64" style="width:100%;height:64px;overflow:visible;">
                            <defs>
                                <linearGradient id="drawerSparkGrad" x1="0" y1="0" x2="0" y2="1">
                                    <stop offset="0%" stop-color="{stroke_clr}" stop-opacity="0.35"></stop>
                                    <stop offset="100%" stop-color="{stroke_clr}" stop-opacity="0.0"></stop>
                                </linearGradient>
                            </defs>
                            <line x1="0" y1="16" x2="280" y2="16" stroke="#2C3242" stroke-dasharray="3 3"></line>
                            <line x1="0" y1="48" x2="280" y2="48" stroke="#2C3242" stroke-dasharray="3 3"></line>
                            <polygon points="{pts} 280,64 0,64" fill="url(#drawerSparkGrad)"></polygon>
                            <polyline fill="none" stroke="{stroke_clr}" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" points="{pts}"></polyline>
                            <circle cx="280" cy="{end_y}" r="4" fill="{stroke_clr}"></circle>
                        </svg>
                        <div style="display:flex;justify-content:space-between;font-size:10.5px;font-weight:600;color:#8D90A0;margin-top:4px;">
                            <span>30d ago</span>
                            <span>15d ago</span>
                            <span>Current</span>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

                if st.button("⚡ Launch 5-Agent Retention Swarm", key=f"drawer_launch_{cid}", type="primary", use_container_width=True):
                    with st.spinner(f"Running 5-Agent workflow for {cid}..."):
                        ok, msg = controller.run_single_analysis(cid)
                    if ok:
                        st.success(msg)
                        st.rerun()
                    else:
                        st.error(msg)


if __name__ == "__main__":
    render_customers_page()
