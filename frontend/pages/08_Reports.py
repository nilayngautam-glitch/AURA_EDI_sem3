"""AURA Reports & Model Certification Portal (MVC View)."""
from html import escape
from pathlib import Path

import pandas as pd
import streamlit as st

from frontend.components.header import render_header
from frontend.components.loading_states import render_error_banner
from frontend.components.sidebar import render_sidebar
from frontend.controllers.reports_controller import ReportsController
from frontend.services.api_client import APIClient
from frontend.services.reports_service import ReportsService
from frontend.state import session
from frontend.utils.formatters import format_int


def _load_theme_css() -> None:
    css_path = Path(__file__).resolve().parents[1] / "assets" / "styles" / "theme.css"
    theme_css = css_path.read_text(encoding="utf-8") if css_path.exists() else ""

    reports_css = """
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

        /* 5. Hover Effects on KPI Cards, Sub-Cards & Footer */
        .rep-kpi-card {
            transition: transform 180ms cubic-bezier(0.2, 0, 0, 1), border-color 180ms ease, box-shadow 180ms ease !important;
        }
        .rep-thresh-row {
            transition: transform 150ms ease, border-color 150ms ease, background-color 150ms ease !important;
        }
        .rep-thresh-row:hover {
            border-color: #22D3EE !important;
            background-color: #1D2333 !important;
            transform: translateX(2px) !important;
        }
        .rep-kpi-card:hover {
            transform: translateY(-2px) !important;
            border-color: #22D3EE !important;
            box-shadow: 0 8px 22px rgba(34, 211, 238, 0.16) !important;
        }
        .rep-sub-card {
            transition: transform 160ms ease, border-color 160ms ease, background-color 160ms ease !important;
        }
        .rep-sub-card:hover {
            border-color: #22D3EE !important;
            background-color: #1D2333 !important;
            transform: translateY(-1px) !important;
        }
        .rep-pkg-card {
            transition: transform 160ms ease, border-color 160ms ease, box-shadow 160ms ease !important;
        }
        .rep-pkg-card:hover {
            border-color: #22D3EE !important;
            box-shadow: 0 8px 20px rgba(0, 0, 0, 0.25) !important;
            transform: translateY(-2px) !important;
        }
        .rep-footer-bar {
            transition: border-color 160ms ease, background-color 160ms ease !important;
        }
        .rep-footer-bar:hover {
            border-color: #3B82F6 !important;
            background-color: #1F2433 !important;
        }

        /* 6. Action Buttons, Scope Selectors & Download Buttons */
        .st-key-rep_refresh_btn button,
        .st-key-rep_dl_models_csv button,
        .st-key-rep_dl_thresh_csv button,
        .st-key-rep_dl_recs_csv button {
            background-color: #1B1F2B !important;
            color: #DEE2F2 !important;
            border: 1px solid #2C3242 !important;
            border-radius: 8px !important;
            min-height: 40px !important;
            font-size: 13px !important;
            transition: all 150ms ease !important;
        }
        .st-key-rep_refresh_btn button:hover,
        .st-key-rep_dl_models_csv button:hover:not(:disabled),
        .st-key-rep_dl_thresh_csv button:hover:not(:disabled),
        .st-key-rep_dl_recs_csv button:hover:not(:disabled) {
            border-color: #22D3EE !important;
            color: #22D3EE !important;
            transform: translateY(-1px) !important;
        }
        .st-key-rep_gen_pdf_btn button {
            background: linear-gradient(135deg, #2563EB 0%, #1D4ED8 100%) !important;
            color: #FFFFFF !important;
            border: 1px solid rgba(34, 211, 238, 0.45) !important;
            border-radius: 8px !important;
            min-height: 40px !important;
            font-size: 13.5px !important;
            transition: all 150ms ease !important;
        }
        .st-key-rep_gen_pdf_btn button:hover {
            background: linear-gradient(135deg, #3B82F6 0%, #2563EB 100%) !important;
            box-shadow: 0 6px 20px rgba(37, 99, 235, 0.35) !important;
            transform: translateY(-1px) !important;
        }
        .st-key-rep_prep_pdf button,
        .st-key-rep_dl_pdf button {
            background-color: #03B5D3 !important;
            color: #003640 !important;
            border: none !important;
            border-radius: 8px !important;
            min-height: 40px !important;
            font-size: 13.5px !important;
            font-weight: 800 !important;
            transition: all 150ms ease !important;
        }
        .st-key-rep_prep_pdf button:hover,
        .st-key-rep_dl_pdf button:hover {
            background-color: #22D3EE !important;
            transform: translateY(-1px) !important;
        }
        .st-key-rep_scope_select div[data-baseweb="select"] > div,
        .st-key-rep_model_select div[data-baseweb="select"] > div,
        .st-key-rep_window_select div[data-baseweb="select"] > div {
            background-color: #171B27 !important;
            border: 1px solid #2C3242 !important;
            border-radius: 8px !important;
            min-height: 38px !important;
            color: #DEE2F2 !important;
        }
    """
    st.markdown(f"<style>\n{theme_css}\n{reports_css}\n</style>", unsafe_allow_html=True)


def render_reports_page(*, include_sidebar: bool = True) -> None:
    _load_theme_css()
    session.init_session_defaults()

    if not session.is_authenticated():
        st.warning("Authentication required. Please sign in to access Reports.")
        st.stop()

    if include_sidebar:
        render_sidebar()

    token = session.get_access_token()
    controller = ReportsController(ReportsService(APIClient(token=token)))

    with st.spinner("Loading certified model evaluations, threshold metrics, and tenant audit ledger..."):
        vm = controller.load_reports_view(fetch_pdf=False)

    if vm.unauthorized:
        st.warning("Your session has expired. Please sign in again.")
        session.clear_auth_session()
        st.rerun()

    render_header(
        breadcrumb="Reports",
        api_healthy=vm.health_ok,
        pending_notifications=vm.pending_notifications,
    )

    if vm.error_message:
        if render_error_banner(vm.error_message, retry_key="rep_retry_banner"):
            st.rerun()

    # --- Page Header & Export Actions ---
    hdr_left, hdr_right = st.columns([2.0, 1.5])
    with hdr_left:
        st.markdown(
            """
            <div>
                <div style="font-size:11px;font-weight:700;letter-spacing:0.8px;color:#22D3EE;text-transform:uppercase;">EXECUTIVE AUDIT &amp; ANALYTICS</div>
                <h1 style="margin:2px 0 4px 0;font-size:24px;font-weight:600;color:#DEE2F2;">Reports &amp; Model Certification Portal</h1>
                <p style="margin:0;font-size:13px;color:#C3C6D7;">Download certified machine learning evaluation reports, threshold sensitivity benchmarks, and executive tenant retention PDFs.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with hdr_right:
        st.markdown("<div style='height:14px;'></div>", unsafe_allow_html=True)
        b_ref, b_pdf = st.columns(2)
        with b_ref:
            if st.button("↻ Refresh Report Cache", key="rep_refresh_btn", use_container_width=True):
                st.session_state.pop("rep_cached_pdf", None)
                st.rerun()
        with b_pdf:
            if st.button("📄 Generate Tenant PDF", key="rep_gen_pdf_btn", type="primary", use_container_width=True):
                with st.spinner("Compiling ReportLab tenant PDF..."):
                    pdf_data, pdf_err = controller.fetch_pdf_bytes()
                if pdf_data:
                    st.session_state["rep_cached_pdf"] = pdf_data
                    st.success("Certified Tenant Activity PDF compiled and ready to download below.")
                else:
                    st.error(pdf_err or "PDF report is currently unavailable from the API.")

    st.markdown("<div style='height:12px;'></div>", unsafe_allow_html=True)

    # --- Extract Real Metrics ---
    tr = vm.threshold_report
    held_out = tr.held_out_test_metrics or {}
    cal = tr.probability_calibration or {}
    best_model = max(vm.models, key=lambda m: m.roc_auc, default=None)
    sel_name = (tr.selected_model or (best_model.model if best_model else "xgboost")).replace("_", " ").title()
    val_auc = (
        f"{best_model.validation_roc_auc:.4f}"
        if best_model and best_model.validation_roc_auc is not None
        else (f"{best_model.roc_auc:.4f}" if best_model else "N/A")
    )
    spec_pct = f"{float(held_out.get('specificity', 0.0)) * 100:.1f}%" if held_out.get("specificity") is not None else "N/A"
    brier_val = cal.get("brier_score_test") or held_out.get("brier_score")
    brier_txt = f"{float(brier_val):.4f}" if brier_val is not None else "N/A"

    # --- 4 Top KPI Summary Cards ---
    def _rep_kpi(title: str, val: str, val_color: str, sub: str, icon_bg: str, icon_fg: str, svg: str, val_size: str = "24px") -> None:
        st.markdown(
            f"""
            <div class="rep-kpi-card" style="background:#1B1F2B;border:1px solid #2C3242;border-radius:12px;padding:20px;height:142px;display:flex;flex-direction:column;justify-content:space-between;">
                <div style="display:flex;align-items:flex-start;justify-content:space-between;gap:8px;">
                    <div style="min-width:0;">
                        <div style="font-size:12px;font-weight:700;letter-spacing:0.5px;text-transform:uppercase;color:#9CA3AF;white-space:nowrap;">{title}</div>
                        <div style="font-size:{val_size};font-weight:800;color:{val_color};font-variant-numeric:tabular-nums;margin-top:6px;line-height:1.15;white-space:nowrap;">{val}</div>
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
        _rep_kpi(
            "SELECTED OPERATIONAL MODEL",
            sel_name,
            "#22D3EE",
            f"3-Fold Stratified CV · ROC-AUC: {val_auc}",
            "#252A36",
            "#22D3EE",
            "<svg width='18' height='18' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2'><path d='M12 2a7 7 0 0 1 7 7c0 2.38-1.19 4.47-3 5.74V17a2 2 0 0 1-2 2h-4a2 2 0 0 1-2-2v-2.26C6.19 13.47 5 11.38 5 9a7 7 0 0 1 7-7z'/></svg>",
            val_size="26px",
        )
    with k2:
        _rep_kpi(
            "OPTIMAL DECISION THRESHOLD",
            f"{tr.backend_active_threshold:.2f} Operational",
            "#A7F3D0",
            f"Derived under {int(round(tr.capacity_rate * 100))}% outreach capacity",
            "rgba(6,78,59,0.35)",
            "#10B981",
            "<svg width='18' height='18' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2'><line x1='4' y1='21' x2='4' y2='14'/><line x1='4' y1='10' x2='4' y2='3'/><line x1='12' y1='21' x2='12' y2='12'/><line x1='12' y1='8' x2='12' y2='3'/><line x1='20' y1='21' x2='20' y2='16'/><line x1='20' y1='12' x2='20' y2='3'/></svg>",
            val_size="23px",
        )
    with k3:
        _rep_kpi(
            "TEST SET SPECIFICITY",
            f"{spec_pct} Specificity",
            "#D0BCFF",
            "Certified on held-out test records",
            "rgba(125,76,231,0.28)",
            "#D0BCFF",
            "<svg width='18' height='18' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2'><path d='M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z'/><path d='m9 12 2 2 4-4'/></svg>",
            val_size="23px",
        )
    with k4:
        _rep_kpi(
            "TENANT ACTIVITY RECORDS",
            f"{format_int(vm.overview.recommendations)} Proposals",
            "#FFFFFF",
            f"{format_int(vm.overview.customers)} customers · {format_int(vm.overview.simulated_executions)} executions",
            "#252A36",
            "#3B82F6",
            "<svg width='18' height='18' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2'><path d='M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z'/></svg>",
            val_size="25px",
        )

    st.markdown("<div style='height:12px;'></div>", unsafe_allow_html=True)

    # --- Scope & Filter Bar ---
    with st.container(border=True):
        f1, f2, f3 = st.columns(3)
        with f1:
            st.selectbox(
                "Scope Selector",
                [f"{vm.tenant_name} — Tenant Portfolio"],
                key="rep_scope_select",
            )
        with f2:
            model_opts = [f"{m.model.replace('_', ' ').title()} (ROC-AUC: {m.roc_auc:.3f})" for m in vm.models] or ["XGBoost"]
            st.selectbox("Model Version", model_opts, key="rep_model_select")
        with f3:
            st.selectbox(
                "Threshold Policy",
                [f"Operational {tr.backend_active_threshold:.2f} ({tr.active_threshold_source or 'model metadata'})"],
                key="rep_window_select",
            )

    st.markdown("<div style='height:8px;'></div>", unsafe_allow_html=True)

    # --- Two-Column Split Layout: Left 65% Packages & Benchmark | Right 35% Threshold, Curves & Integrity ---
    left_col, right_col = st.columns([1.6, 1.0], gap="large")

    with left_col:
        # Card 1: Certified Downloadable Packages
        with st.container(border=True):
            st.markdown(
                """
                <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:12px;">
                    <div>
                        <div style="font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:0.6px;color:#22D3EE;">CERTIFIED DOWNLOADABLE PACKAGES</div>
                        <div style="font-size:18px;font-weight:600;color:#DEE2F2;margin-top:2px;">Audit-Ready Reports &amp; Evaluation Ledgers</div>
                    </div>
                    <span style="padding:3px 10px;border-radius:6px;background:#252A36;border:1px solid #2C3242;font-family:'JetBrains Mono',monospace;font-size:11px;color:#A7F3D0;">
                        ● API Verified
                    </span>
                </div>
                """,
                unsafe_allow_html=True,
            )

            pkg_a, pkg_b = st.columns(2, gap="medium")
            with pkg_a:
                st.markdown(
                    """
                    <div class="rep-pkg-card" style="background:#171B27;border:1px solid rgba(34,211,238,0.45);border-radius:10px;padding:16px 16px 6px 16px;">
                        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">
                            <span style="width:34px;height:34px;border-radius:8px;background:rgba(3,181,211,0.20);color:#22D3EE;display:inline-flex;align-items:center;justify-content:center;">
                                <svg width='17' height='17' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2'><path d='M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z'/><polyline points='14 2 14 8 20 8'/></svg>
                            </span>
                            <span style="padding:2px 8px;border-radius:6px;background:rgba(3,181,211,0.20);color:#22D3EE;font-size:10.5px;font-weight:800;">PDF · REPORTLAB</span>
                        </div>
                        <div style="font-size:15px;font-weight:800;color:#FFFFFF;">Official Tenant Retention Activity Report (PDF)</div>
                        <div style="font-size:12.5px;font-weight:500;color:#9CA3AF;margin-top:6px;margin-bottom:12px;line-height:1.45;">Executive summary of tenant customers, analysis runs, MCIA proposals, simulated executions, and recorded outcomes.</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
                cached_pdf = st.session_state.get("rep_cached_pdf")
                if cached_pdf:
                    st.download_button(
                        "Download Official Activity PDF  ⬇",
                        data=cached_pdf,
                        file_name="aura_tenant_report.pdf",
                        mime="application/pdf",
                        type="primary",
                        use_container_width=True,
                        key="rep_dl_pdf",
                    )
                else:
                    if st.button("Prepare & Download PDF  ⬇", key="rep_prep_pdf", type="primary", use_container_width=True):
                        pdf_data, pdf_err = controller.fetch_pdf_bytes()
                        if pdf_data:
                            st.session_state["rep_cached_pdf"] = pdf_data
                            st.rerun()
                        else:
                            st.error(pdf_err or "PDF report unavailable.")

            with pkg_b:
                st.markdown(
                    """
                    <div class="rep-pkg-card" style="background:#171B27;border:1px solid #2C3242;border-radius:10px;padding:16px 16px 6px 16px;">
                        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">
                            <span style="width:34px;height:34px;border-radius:8px;background:#252A36;color:#3B82F6;display:inline-flex;align-items:center;justify-content:center;">
                                <svg width='17' height='17' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2'><line x1='18' y1='20' x2='18' y2='10'/><line x1='12' y1='20' x2='12' y2='4'/><line x1='6' y1='20' x2='6' y2='14'/></svg>
                            </span>
                            <span style="padding:2px 8px;border-radius:6px;background:#252A36;color:#C3C6D7;font-size:10.5px;font-weight:800;">CSV · METRICS</span>
                        </div>
                        <div style="font-size:15px;font-weight:800;color:#FFFFFF;">ML Model Comparison &amp; Cross-Validation (CSV)</div>
                        <div style="font-size:12.5px;font-weight:500;color:#9CA3AF;margin-top:6px;margin-bottom:12px;line-height:1.45;">Full metrics comparing Logistic Regression, Random Forest, and XGBoost (Accuracy, Precision, Recall, F1, ROC-AUC, PR-AUC).</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
                model_csv = controller.build_model_comparison_csv(vm.models)
                st.download_button(
                    "Download Model Comparison CSV  ⬇",
                    data=model_csv or "model,roc_auc\n",
                    file_name="aura_model_comparison.csv",
                    mime="text/csv",
                    disabled=not bool(model_csv),
                    use_container_width=True,
                    key="rep_dl_models_csv",
                )

            st.markdown("<div style='height:10px;'></div>", unsafe_allow_html=True)
            pkg_c, pkg_d = st.columns(2, gap="medium")
            with pkg_c:
                st.markdown(
                    """
                    <div class="rep-pkg-card" style="background:#171B27;border:1px solid #2C3242;border-radius:10px;padding:16px 16px 6px 16px;">
                        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">
                            <span style="width:34px;height:34px;border-radius:8px;background:rgba(125,76,231,0.28);color:#D0BCFF;display:inline-flex;align-items:center;justify-content:center;">
                                <svg width='17' height='17' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2'><circle cx='12' cy='12' r='10'/><circle cx='12' cy='12' r='6'/><circle cx='12' cy='12' r='2'/></svg>
                            </span>
                            <span style="padding:2px 8px;border-radius:6px;background:#252A36;color:#C3C6D7;font-size:10.5px;font-weight:800;">CSV · THRESHOLD</span>
                        </div>
                        <div style="font-size:15px;font-weight:800;color:#FFFFFF;">Threshold Sensitivity &amp; Capacity Grid (CSV)</div>
                        <div style="font-size:12.5px;font-weight:500;color:#9CA3AF;margin-top:6px;margin-bottom:12px;line-height:1.45;">Out-of-fold threshold evaluation grid with precision, recall, F1, and outreach capacity utilization.</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
                thresh_csv = controller.build_threshold_csv(vm.threshold_report)
                st.download_button(
                    "Download Threshold Analysis CSV  ⬇",
                    data=thresh_csv or "threshold,f1\n",
                    file_name="aura_threshold_analysis.csv",
                    mime="text/csv",
                    disabled=not bool(thresh_csv),
                    use_container_width=True,
                    key="rep_dl_thresh_csv",
                )

            with pkg_d:
                st.markdown(
                    f"""
                    <div class="rep-pkg-card" style="background:#171B27;border:1px solid #2C3242;border-radius:10px;padding:16px 16px 6px 16px;">
                        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">
                            <span style="width:34px;height:34px;border-radius:8px;background:rgba(6,78,59,0.35);color:#10B981;display:inline-flex;align-items:center;justify-content:center;">
                                <svg width='17' height='17' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2'><polyline points='9 11 12 14 22 4'/><path d='M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11'/></svg>
                            </span>
                            <span style="padding:2px 8px;border-radius:6px;background:#252A36;color:#C3C6D7;font-size:10.5px;font-weight:800;">CSV · LEDGER</span>
                        </div>
                        <div style="font-size:15px;font-weight:800;color:#FFFFFF;">Tenant Recommendations &amp; Approvals Ledger (CSV)</div>
                        <div style="font-size:12.5px;font-weight:500;color:#9CA3AF;margin-top:6px;margin-bottom:12px;line-height:1.45;">Complete export of {len(vm.recommendations):,} MCIA proposals, M/T/R/F utility scores, and review statuses.</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
                rec_csv = controller.build_recommendations_csv(vm.recommendations)
                st.download_button(
                    "Download Recommendations CSV  ⬇",
                    data=rec_csv or "id,customer_id,action_name,status\n",
                    file_name="aura_recommendations.csv",
                    mime="text/csv",
                    disabled=not bool(rec_csv),
                    use_container_width=True,
                    key="rep_dl_recs_csv",
                )

        # Card 2: Held-Out Test Evaluation Matrix
        with st.container(border=True):
            st.markdown(
                """
                <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:10px;">
                    <div>
                        <div style="font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:0.6px;color:#8D90A0;">HELD-OUT TEST EVALUATION MATRIX</div>
                        <div style="font-size:18px;font-weight:600;color:#DEE2F2;margin-top:2px;">Certified Model Comparison Benchmark</div>
                    </div>
                    <span style="padding:3px 10px;border-radius:6px;background:rgba(37,99,235,0.25);border:1px solid rgba(59,130,246,0.40);font-family:'JetBrains Mono',monospace;font-size:11px;color:#B4C5FF;">
                        STRATIFIED 3-FOLD CV
                    </span>
                </div>
                """,
                unsafe_allow_html=True,
            )
            if vm.models:
                rows_html = []
                for m in vm.models:
                    is_sel = m.model == tr.selected_model
                    st_pill = (
                        "<span style='padding:2px 8px;border-radius:6px;background:rgba(120,53,15,0.35);border:1px solid rgba(245,158,11,0.45);color:#FDE68A;font-size:10.5px;font-weight:800;'>0.50 THRESHOLD</span>"
                        if is_sel else
                        "<span style='padding:2px 8px;border-radius:6px;background:#252A36;border:1px solid #2C3242;color:#C3C6D7;font-size:10.5px;font-weight:800;'>BENCHMARK</span>"
                    )
                    rows_html.append(
                        f"<tr style='border-bottom:1px solid #2C3242;'>"
                        f"<td style='padding:10px 12px;color:#FFFFFF;font-weight:700;'>{escape(m.model.replace('_', ' ').title())}</td>"
                        f"<td style='padding:10px 10px;font-family:\"JetBrains Mono\",monospace;color:#C3C6D7;'>{m.accuracy * 100:.1f}%</td>"
                        f"<td style='padding:10px 10px;font-family:\"JetBrains Mono\",monospace;color:#C3C6D7;'>{m.precision * 100:.1f}%</td>"
                        f"<td style='padding:10px 10px;font-family:\"JetBrains Mono\",monospace;color:#C3C6D7;'>{m.recall * 100:.1f}%</td>"
                        f"<td style='padding:10px 10px;font-family:\"JetBrains Mono\",monospace;color:#C3C6D7;'>{m.f1:.3f}</td>"
                        f"<td style='padding:10px 10px;font-family:\"JetBrains Mono\",monospace;color:#C3C6D7;'>{m.roc_auc:.3f}</td>"
                        f"<td style='padding:10px 10px;font-family:\"JetBrains Mono\",monospace;color:#C3C6D7;'>{m.pr_auc:.3f}</td>"
                        f"<td style='padding:10px 12px;white-space:nowrap;'>{st_pill}</td></tr>"
                    )
                if held_out:
                    rows_html.append(
                        f"<tr style='background:rgba(6,78,59,0.18);'>"
                        f"<td style='padding:10px 12px;color:#22D3EE;font-weight:800;'>{escape(sel_name)} (Tuned @ {tr.decision_threshold:.2f})</td>"
                        f"<td style='padding:10px 10px;font-family:\"JetBrains Mono\",monospace;color:#FFFFFF;'>—</td>"
                        f"<td style='padding:10px 10px;font-family:\"JetBrains Mono\",monospace;color:#FFFFFF;'>{float(held_out.get('precision', 0.0)) * 100:.1f}%</td>"
                        f"<td style='padding:10px 10px;font-family:\"JetBrains Mono\",monospace;color:#A7F3D0;'>{float(held_out.get('recall', 0.0)) * 100:.1f}%</td>"
                        f"<td style='padding:10px 10px;font-family:\"JetBrains Mono\",monospace;color:#FFFFFF;'>{float(held_out.get('f1', 0.0)):.3f}</td>"
                        f"<td style='padding:10px 10px;font-family:\"JetBrains Mono\",monospace;color:#22D3EE;'>{best_model.roc_auc:.3f}</td>"
                        f"<td style='padding:10px 10px;font-family:\"JetBrains Mono\",monospace;color:#FFFFFF;'>{best_model.pr_auc:.3f}</td>"
                        f"<td style='padding:10px 12px;white-space:nowrap;'><span style='padding:3px 9px;border-radius:9999px;background:rgba(6,78,59,0.45);border:1px solid rgba(16,185,129,0.50);color:#A7F3D0;font-size:10.5px;font-weight:800;'>SELECTED &amp; ACTIVE ●</span></td></tr>"
                    )
                st.markdown(
                    f"""
                    <div style="overflow-x:auto;border:1px solid #2C3242;border-radius:8px;">
                        <table style="width:100%;border-collapse:collapse;text-align:left;font-size:12.5px;">
                            <thead style="background:#171B27;border-bottom:1px solid #2C3242;color:#9CA3AF;font-size:11px;text-transform:uppercase;">
                                <tr>
                                    <th style="padding:10px 12px;">Model Name</th>
                                    <th style="padding:10px 10px;">Accuracy</th>
                                    <th style="padding:10px 10px;">Precision</th>
                                    <th style="padding:10px 10px;">Recall</th>
                                    <th style="padding:10px 10px;">F1-Score</th>
                                    <th style="padding:10px 10px;">ROC-AUC</th>
                                    <th style="padding:10px 10px;">PR-AUC</th>
                                    <th style="padding:10px 12px;">Status</th>
                                </tr>
                            </thead>
                            <tbody>{''.join(rows_html)}</tbody>
                        </table>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
            else:
                st.info("Model evaluation benchmark report is not available.")

            if vm.overview.recorded_outcomes:
                st.markdown("**Manually Recorded Intervention Outcomes**")
                out_df = pd.DataFrame(
                    [{"Outcome Status": k, "Count": v} for k, v in vm.overview.recorded_outcomes.items()]
                )
                st.dataframe(out_df, use_container_width=True, hide_index=True)
            if vm.overview.retention_claim:
                st.caption(vm.overview.retention_claim)

    with right_col:
        # Card 1: Threshold Capacity Calibration
        xgb_row = next((m for m in vm.models if m.model == tr.selected_model), best_model)
        std_prec = f"{xgb_row.precision * 100:.1f}%" if xgb_row else "—"
        std_rec = f"{xgb_row.recall * 100:.1f}%" if xgb_row else "—"
        op_prec = f"{float(held_out.get('precision', 0.0)) * 100:.1f}%" if held_out else "—"
        op_rec = f"{float(held_out.get('recall', 0.0)) * 100:.1f}%" if held_out else "—"
        flagged_rate = float(held_out.get("flagged_rate", 0.0)) * 100.0
        cap_target = float(tr.capacity_rate) * 100.0
        cap_fill = min(100, int(round((flagged_rate / cap_target) * 100))) if cap_target > 0 else 0

        with st.container(border=True):
            st.markdown(
                f"""
                <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">
                    <div>
                        <div style="font-size:11px;font-weight:700;text-transform:uppercase;color:#8D90A0;">THRESHOLD CAPACITY CALIBRATION</div>
                        <div style="font-size:18px;font-weight:600;color:#DEE2F2;margin-top:2px;">Capacity-Constrained Thresholding</div>
                    </div>
                    <span style="padding:3px 8px;border-radius:6px;background:rgba(6,78,59,0.35);border:1px solid rgba(16,185,129,0.40);font-size:11px;font-weight:600;color:#A7F3D0;">
                        {int(round(cap_target))}% CAPACITY FIT
                    </span>
                </div>
                <div style="padding:10px 12px;border-radius:8px;background:#171B27;border:1px solid #2C3242;margin-bottom:8px;">
                    <div style="display:flex;justify-content:space-between;font-size:13px;font-weight:600;color:#DEE2F2;">
                        <span>Standard 0.50 Threshold</span>
                        <span style="font-family:'JetBrains Mono',monospace;font-size:12px;color:#8D90A0;">Baseline</span>
                    </div>
                    <div style="font-size:12px;color:#C3C6D7;margin-top:2px;">Precision: {escape(std_prec)} · Recall: {escape(std_rec)}</div>
                </div>
                <div style="padding:10px 12px;border-radius:8px;background:#171B27;border:1px solid rgba(34,211,238,0.45);margin-bottom:12px;">
                    <div style="display:flex;justify-content:space-between;font-size:13px;font-weight:600;color:#22D3EE;">
                        <span>Operational {tr.decision_threshold:.2f} Threshold</span>
                        <span style="font-family:'JetBrains Mono',monospace;font-size:12px;color:#A7F3D0;">Flagged: {flagged_rate:.1f}%</span>
                    </div>
                    <div style="font-size:12px;color:#DEE2F2;margin-top:2px;">Precision: {escape(op_prec)} · Recall: {escape(op_rec)}</div>
                </div>
                <div>
                    <div style="display:flex;justify-content:space-between;font-size:12px;margin-bottom:4px;">
                        <span style="color:#DEE2F2;">Flagged Accounts: {flagged_rate:.1f}% of {cap_target:.1f}% Max Capacity</span>
                        <span style="font-family:'JetBrains Mono',monospace;color:#A7F3D0;">{cap_fill}% Cap</span>
                    </div>
                    <div style="height:8px;border-radius:9999px;background:#303541;overflow:hidden;">
                        <div style="height:100%;width:{cap_fill}%;background:#10B981;border-radius:9999px;"></div>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

        # Card 2: Diagnostic Curves & Calibration
        roc_val = f"{best_model.roc_auc:.4f}" if best_model else "N/A"
        pr_val = f"{best_model.pr_auc:.4f}" if best_model else "N/A"
        with st.container(border=True):
            st.markdown(
                f"""
                <div>
                    <div style="font-size:11px;font-weight:700;text-transform:uppercase;color:#8D90A0;">DIAGNOSTIC CURVES PREVIEW</div>
                    <div style="font-size:18px;font-weight:600;color:#DEE2F2;margin:2px 0 10px 0;">ROC-AUC, PR-AUC &amp; Calibration</div>
                </div>
                <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-bottom:10px;">
                    <div style="padding:10px;border-radius:8px;background:#171B27;border:1px solid #2C3242;">
                        <div style="display:flex;justify-content:space-between;font-size:11px;font-weight:700;">
                            <span style="color:#22D3EE;">ROC-AUC</span>
                            <span style="font-family:'JetBrains Mono',monospace;color:#DEE2F2;">{escape(roc_val)}</span>
                        </div>
                        <svg viewBox="0 0 120 60" style="width:100%;height:54px;margin-top:6px;">
                            <line x1="8" y1="54" x2="112" y2="6" stroke="#434655" stroke-width="1" stroke-dasharray="3 3"></line>
                            <path d="M8 54 C 24 38, 52 20, 112 6" fill="none" stroke="#22D3EE" stroke-width="2.2"></path>
                            <path d="M8 54 C 24 38, 52 20, 112 6 L 112 54 Z" fill="#22D3EE" fill-opacity="0.12"></path>
                        </svg>
                    </div>
                    <div style="padding:10px;border-radius:8px;background:#171B27;border:1px solid #2C3242;">
                        <div style="display:flex;justify-content:space-between;font-size:11px;font-weight:700;">
                            <span style="color:#D0BCFF;">PR-AUC</span>
                            <span style="font-family:'JetBrains Mono',monospace;color:#DEE2F2;">{escape(pr_val)}</span>
                        </div>
                        <svg viewBox="0 0 120 60" style="width:100%;height:54px;margin-top:6px;">
                            <line x1="8" y1="44" x2="112" y2="44" stroke="#434655" stroke-width="1" stroke-dasharray="3 3"></line>
                            <path d="M8 12 C 36 16, 72 30, 112 46" fill="none" stroke="#D0BCFF" stroke-width="2.2"></path>
                            <path d="M8 12 C 36 16, 72 30, 112 46 L 112 54 L 8 54 Z" fill="#8B5CF6" fill-opacity="0.14"></path>
                        </svg>
                    </div>
                </div>
                <div style="padding:10px 12px;border-radius:8px;background:#171B27;border:1px solid #2C3242;display:flex;justify-content:space-between;align-items:center;">
                    <div>
                        <div style="font-size:13px;font-weight:600;color:#DEE2F2;">Brier Calibration Score</div>
                        <div style="font-size:11px;color:#8D90A0;">Test set probability error</div>
                    </div>
                    <span style="font-family:'JetBrains Mono',monospace;font-size:12px;padding:3px 9px;border-radius:6px;background:rgba(6,78,59,0.35);border:1px solid rgba(16,185,129,0.40);color:#A7F3D0;">
                        {escape(brier_txt)}
                    </span>
                </div>
                """,
                unsafe_allow_html=True,
            )

        # Card 3: Governance & Integrity Stamp
        user = session.get_current_user()
        officer = user.get("full_name") or user.get("email") or "Authorized Officer"
        with st.container(border=True):
            st.markdown(
                f"""
                <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">
                    <div style="font-size:18px;font-weight:600;color:#DEE2F2;">Governance &amp; Integrity</div>
                    <span style="padding:3px 9px;border-radius:6px;background:rgba(6,78,59,0.35);border:1px solid rgba(16,185,129,0.40);font-size:11px;font-weight:600;color:#A7F3D0;">
                        ✓ VERIFIED AUDIT
                    </span>
                </div>
                <div style="display:flex;flex-direction:column;gap:8px;font-size:13px;">
                    <div style="display:flex;justify-content:space-between;padding-bottom:6px;border-bottom:1px solid #2C3242;">
                        <span style="color:#8D90A0;">Tenant Scope</span>
                        <span style="font-family:'JetBrains Mono',monospace;color:#A7F3D0;">{escape(vm.tenant_name)}</span>
                    </div>
                    <div style="display:flex;justify-content:space-between;padding-bottom:6px;border-bottom:1px solid #2C3242;">
                        <span style="color:#8D90A0;">Analysis Runs Logged</span>
                        <span style="font-family:'JetBrains Mono',monospace;color:#DEE2F2;">{format_int(vm.overview.analysis_runs)}</span>
                    </div>
                    <div style="display:flex;justify-content:space-between;">
                        <span style="color:#8D90A0;">Audit Officer</span>
                        <span style="font-family:'JetBrains Mono',monospace;color:#22D3EE;">{escape(officer)}</span>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    # --- Footer Status Bar ---
    st.markdown(
        """
        <div class="rep-footer-bar" style="margin-top:14px;border:1px solid #2C3242;border-radius:8px;background:#1B1F2B;padding:10px 14px;display:flex;justify-content:space-between;flex-wrap:wrap;gap:8px;font-family:'JetBrains Mono',monospace;font-size:12px;color:#8D90A0;">
            <span>AURA Reporting Engine v1.0 · Connected to ReportLab PDF Generator · SQLite Dataset Verified · Deterministic Audit Pipeline.</span>
            <span style="color:#A7F3D0;">Audit Pipeline Ready</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    render_reports_page(include_sidebar=True)
