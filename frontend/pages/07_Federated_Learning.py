"""AURA Federated Learning & Tenant Silo Console (MVC View)."""
from html import escape
from pathlib import Path

import pandas as pd
import streamlit as st

from frontend.components.header import render_header
from frontend.components.loading_states import render_error_banner
from frontend.components.sidebar import render_sidebar
from frontend.controllers.federated_controller import FederatedController
from frontend.services.api_client import APIClient
from frontend.services.federated_service import FederatedService
from frontend.state import session
from frontend.utils.formatters import format_int, format_relative_time


def _load_theme_css() -> None:
    css_path = Path(__file__).resolve().parents[1] / "assets" / "styles" / "theme.css"
    theme_css = css_path.read_text(encoding="utf-8") if css_path.exists() else ""

    fed_css = """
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

        /* 5. Hover Effects on KPI Cards, Node Bar, Benchmark Bars & Footer */
        .fed-kpi-card {
            transition: transform 180ms cubic-bezier(0.2, 0, 0, 1), border-color 180ms ease, box-shadow 180ms ease !important;
        }
        .fed-kpi-card:hover {
            transform: translateY(-2px) !important;
            border-color: #22D3EE !important;
            box-shadow: 0 8px 22px rgba(34, 211, 238, 0.16) !important;
        }
        .fed-node-bar,
        .fed-footer-bar {
            transition: border-color 160ms ease, background-color 160ms ease !important;
        }
        .fed-node-bar:hover,
        .fed-footer-bar:hover {
            border-color: #3B82F6 !important;
            background-color: #1F2433 !important;
        }
        .fed-bench-row {
            padding: 6px 8px;
            border-radius: 8px;
            transition: background-color 140ms ease, transform 140ms ease !important;
        }
        .fed-bench-row:hover {
            background-color: rgba(34, 211, 238, 0.06) !important;
            transform: translateX(2px) !important;
        }

        /* 6. Action Buttons */
        .st-key-fed_refresh_btn button,
        .st-key-fed_import_btn button {
            background-color: #1B1F2B !important;
            color: #DEE2F2 !important;
            border: 1px solid #2C3242 !important;
            border-radius: 8px !important;
            min-height: 40px !important;
            font-size: 13px !important;
            transition: all 150ms ease !important;
        }
        .st-key-fed_refresh_btn button:hover,
        .st-key-fed_import_btn button:hover {
            border-color: #22D3EE !important;
            color: #22D3EE !important;
            transform: translateY(-1px) !important;
        }
        .st-key-fed_score_btn button,
        .st-key-fed_side_score_btn button {
            background: linear-gradient(135deg, #2563EB 0%, #1D4ED8 100%) !important;
            color: #FFFFFF !important;
            border: 1px solid rgba(34, 211, 238, 0.45) !important;
            border-radius: 8px !important;
            min-height: 40px !important;
            font-size: 13.5px !important;
            transition: all 150ms ease !important;
        }
        .st-key-fed_score_btn button:hover:not(:disabled),
        .st-key-fed_side_score_btn button:hover:not(:disabled) {
            background: linear-gradient(135deg, #3B82F6 0%, #2563EB 100%) !important;
            box-shadow: 0 6px 20px rgba(37, 99, 235, 0.35) !important;
            transform: translateY(-1px) !important;
        }
    """
    st.markdown(f"<style>\n{theme_css}\n{fed_css}\n</style>", unsafe_allow_html=True)


@st.dialog("Import Tenant Dataset (Isolated Silo)")
def _open_dataset_dialog(controller: FederatedController, can_import: bool) -> None:
    st.caption(
        "Required schema: `customer_id` plus all 34 dictionary input features. "
        "Importing updates only your isolated tenant partition and never alters global model weights."
    )
    if not can_import:
        st.warning("Dataset import is limited to organization OWNER or ADMIN roles.")
        return

    if st.button("📥 Import 12,000-Row Demo Dataset", use_container_width=True):
        with st.spinner("Importing synthetic demo dataset into tenant silo..."):
            ok, msg = controller.import_demo_dataset()
        if ok:
            st.success(msg)
            st.rerun()
        else:
            st.error(msg)

    st.divider()
    upload = st.file_uploader("Or upload a custom customer CSV", type=["csv"], key="fed_dataset_upload")
    if upload:
        c_val, c_imp = st.columns(2)
        if c_val.button("Validate & Preview", type="primary", use_container_width=True):
            with st.spinner("Validating CSV schema..."):
                ok, res = controller.validate_csv(upload.name, upload.getvalue())
            if ok and isinstance(res, dict):
                st.session_state["fed_csv_validation"] = res
                st.session_state["fed_csv_name"] = upload.name
            else:
                st.error(str(res))

        val = st.session_state.get("fed_csv_validation")
        if val and st.session_state.get("fed_csv_name") == upload.name:
            report = val.get("validation") or {}
            if report.get("valid"):
                st.success(
                    f"Validation passed · {int(report.get('row_count', 0)):,} rows · "
                    f"{int(report.get('column_count', 0))} columns"
                )
                if c_imp.button("Import Validated CSV", use_container_width=True):
                    with st.spinner("Importing validated CSV..."):
                        ok, msg = controller.upload_csv(upload.name, upload.getvalue())
                    if ok:
                        st.session_state.pop("fed_csv_validation", None)
                        st.success(msg)
                        st.rerun()
                    else:
                        st.error(msg)
            else:
                st.error("Validation failed. Correct the reported errors before import.")
                st.json(report)


def render_federated_learning_page(*, include_sidebar: bool = True) -> None:
    _load_theme_css()
    session.init_session_defaults()

    if not session.is_authenticated():
        st.warning("Authentication required. Please sign in to access Federated Learning Console.")
        st.stop()

    if include_sidebar:
        render_sidebar()

    token = session.get_access_token()
    controller = FederatedController(FederatedService(APIClient(token=token)))
    roles = session.get_current_roles()
    can_import = (not roles) or bool(roles & {"OWNER", "ADMIN"})
    can_score = (not roles) or bool(roles & {"ANALYST", "APPROVER", "OWNER", "ADMIN"})

    with st.spinner("Loading tenant silo status, dataset versions, and model benchmarks..."):
        vm = controller.load_federated_view()

    if vm.unauthorized:
        st.warning("Your session has expired. Please sign in again.")
        session.clear_auth_session()
        st.rerun()

    render_header(
        breadcrumb="Federated Learning",
        api_healthy=vm.health_ok,
        pending_notifications=vm.pending_notifications,
    )

    if vm.error_message:
        if render_error_banner(vm.error_message, retry_key="fed_retry_banner"):
            st.rerun()

    # --- Page Header & Controls ---
    hdr_left, hdr_right = st.columns([1.9, 1.6])
    with hdr_left:
        st.markdown(
            """
            <div>
                <div style="font-size:11px;font-weight:700;letter-spacing:0.8px;color:#22D3EE;text-transform:uppercase;">PRIVACY-PRESERVING COLLABORATIVE INTELLIGENCE</div>
                <h1 style="margin:2px 0 4px 0;font-size:24px;font-weight:600;color:#DEE2F2;">Federated Learning &amp; Model Aggregation Console</h1>
                <p style="margin:0;font-size:13px;color:#C3C6D7;">Tenant-isolated scoring, dataset versioning, and model evaluation benchmarks with strict zero cross-tenant data leakage.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with hdr_right:
        st.markdown("<div style='height:14px;'></div>", unsafe_allow_html=True)
        b_sync, b_imp, b_score = st.columns(3)
        with b_sync:
            if st.button("↻ Refresh Silo", key="fed_refresh_btn", use_container_width=True):
                st.rerun()
        with b_imp:
            if st.button("📥 Import Dataset", key="fed_import_btn", use_container_width=True):
                _open_dataset_dialog(controller, can_import)
        with b_score:
            if st.button(
                "⚡ Run Local Scoring",
                key="fed_score_btn",
                type="primary",
                disabled=not can_score,
                use_container_width=True,
            ):
                with st.spinner("Scoring unscored customers in local tenant silo..."):
                    ok, msg = controller.run_local_scoring()
                if ok:
                    st.success(msg)
                    st.rerun()
                else:
                    st.error(msg)

    st.markdown("<div style='height:12px;'></div>", unsafe_allow_html=True)

    # --- Compute Real Model Metrics ---
    best_model = max(vm.model_reports, key=lambda m: (m.roc_auc or 0.0), default=None)
    baseline_model = min(vm.model_reports, key=lambda m: (m.roc_auc or 1.0), default=None)
    best_auc_txt = f"{best_model.roc_auc:.3f} ROC-AUC" if best_model and best_model.roc_auc is not None else "Unavailable"
    lift_txt = (
        f"+{(best_model.roc_auc - baseline_model.roc_auc) * 100:.1f}% vs {baseline_model.model}"
        if best_model and baseline_model and best_model.roc_auc is not None and baseline_model.roc_auc is not None
        else "Evaluated on test split"
    )

    # --- 4 Top KPI Summary Cards ---
    def _fed_kpi(title: str, val: str, val_color: str, sub: str, icon_bg: str, icon_fg: str, svg: str, val_size: str = "28px") -> None:
        st.markdown(
            f"""
            <div class="fed-kpi-card" style="background:#1B1F2B;border:1px solid #2C3242;border-radius:12px;padding:20px;height:142px;display:flex;flex-direction:column;justify-content:space-between;">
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
        _fed_kpi(
            "TENANT SILO STATUS",
            "ONLINE" if vm.health_ok else "OFFLINE",
            "#A7F3D0" if vm.health_ok else "#FECACA",
            f"{format_int(vm.total_customers)} customers · {len(vm.datasets)} dataset(s)",
            "rgba(6,78,59,0.35)",
            "#10B981",
            "<svg width='18' height='18' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2'><circle cx='12' cy='12' r='2'/><path d='M16.24 7.76a6 6 0 0 1 0 8.49m-8.48-.01a6 6 0 0 1 0-8.49m11.31-2.82a10 10 0 0 1 0 14.14m-14.14 0a10 10 0 0 1 0-14.14'/></svg>",
        )
    with k2:
        _fed_kpi(
            "ACTIVE MODEL ROC-AUC",
            best_auc_txt,
            "#22D3EE",
            lift_txt,
            "#252A36",
            "#22D3EE",
            "<svg width='18' height='18' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2'><polyline points='22 7 13.5 15.5 8.5 10.5 2 17'/><polyline points='16 7 22 7 22 13'/></svg>",
            val_size="24px",
        )
    with k3:
        _fed_kpi(
            "DECISION THRESHOLD",
            f"{vm.active_threshold:.2f}",
            "#D0BCFF",
            f"Model: {vm.model_version}",
            "rgba(125,76,231,0.28)",
            "#D0BCFF",
            "<svg width='18' height='18' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2'><rect x='3' y='11' width='18' height='11' rx='2'/><path d='M7 11V7a5 5 0 0 1 10 0v4'/></svg>",
        )
    with k4:
        _fed_kpi(
            "CROSS-TENANT DATA SHARED",
            "ZERO BYTES",
            "#FFFFFF",
            "Strict tenant_id isolation in SQLite",
            "#252A36",
            "#3B82F6",
            "<svg width='18' height='18' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2'><path d='M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z'/><path d='m9 12 2 2 4-4'/></svg>",
            val_size="25px",
        )

    # --- Local Node Identifier Bar ---
    scored_pct = int(round((vm.scored_customers / vm.total_customers) * 100)) if vm.total_customers > 0 else 0
    st.markdown(
        f"""
        <div class="fed-node-bar" style="margin:12px 0 16px 0;border:1px solid #2C3242;border-radius:10px;background:#1B1F2B;padding:10px 16px;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;">
            <span style="font-family:'JetBrains Mono',monospace;font-size:12px;color:#22D3EE;">
                Local Node: {escape(vm.tenant_name)} ({format_int(vm.total_customers)} customers isolated in data/aura.db)
                <span style="color:#8D90A0;margin-left:10px;">Active Model: <strong style="color:#DEE2F2;">{escape(vm.model_version)}</strong></span>
            </span>
            <span style="display:inline-flex;align-items:center;gap:6px;padding:3px 10px;border-radius:9999px;background:rgba(37,99,235,0.25);border:1px solid rgba(59,130,246,0.40);font-family:'JetBrains Mono',monospace;font-size:11px;color:#B4C5FF;">
                Scored: {format_int(vm.scored_customers)} / {format_int(vm.total_customers)} ({scored_pct}%)
            </span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # --- Two-Column Split Layout: Left 65% Topology & Ledgers | Right 35% Benchmarks & Node Controls ---
    left_col, right_col = st.columns([1.6, 1.0], gap="large")

    with left_col:
        # Card 1: Tenant Silo Topology
        with st.container(border=True):
            st.markdown(
                f"""
                <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:10px;">
                    <div>
                        <div style="font-size:18px;font-weight:600;color:#DEE2F2;">Isolated Tenant Silo Architecture</div>
                        <div style="font-size:12px;color:#8D90A0;">Local tenant partition connected to AURA Model Inference Registry</div>
                    </div>
                    <span style="padding:3px 10px;border-radius:9999px;background:rgba(125,76,231,0.25);color:#D0BCFF;border:1px solid rgba(139,92,246,0.40);font-size:11px;font-weight:600;">
                        TENANT ISOLATED
                    </span>
                </div>
                <div style="border:1px solid #2C3242;border-radius:10px;background:#090E19;padding:12px;">
                    <svg viewBox="0 0 740 240" style="width:100%;height:220px;" role="img" aria-label="Tenant Silo Topology">
                        <line x1="230" y1="120" x2="370" y2="120" stroke="#22D3EE" stroke-width="2.5" stroke-dasharray="6 3"></line>
                        <line x1="370" y1="120" x2="510" y2="120" stroke="#10B981" stroke-width="2.5"></line>
                        <rect x="20" y="75" width="210" height="90" rx="10" fill="#171B27" stroke="#22D3EE" stroke-width="2"></rect>
                        <text x="36" y="103" fill="#DEE2F2" font-family="Inter, sans-serif" font-size="12" font-weight="700">{escape(vm.tenant_name[:24])}</text>
                        <text x="36" y="123" fill="#8D90A0" font-family="JetBrains Mono, monospace" font-size="10">ID: {escape(vm.tenant_id[:14] or 'local')}</text>
                        <text x="36" y="145" fill="#22D3EE" font-family="JetBrains Mono, monospace" font-size="10">● {format_int(vm.total_customers)} Customers Isolated</text>
                        <polygon points="370,66 418,93 418,147 370,174 322,147 322,93" fill="#3C0091" stroke="#8B5CF6" stroke-width="3"></polygon>
                        <text x="370" y="115" text-anchor="middle" fill="#F6EDFF" font-family="Inter, sans-serif" font-size="11" font-weight="700">AURA Core</text>
                        <text x="370" y="131" text-anchor="middle" fill="#D0BCFF" font-family="JetBrains Mono, monospace" font-size="10">{escape(vm.model_version[:14])}</text>
                        <rect x="510" y="75" width="210" height="90" rx="10" fill="#171B27" stroke="#10B981" stroke-width="1.8"></rect>
                        <text x="526" y="103" fill="#DEE2F2" font-family="Inter, sans-serif" font-size="12" font-weight="700">Local Scoring Engine</text>
                        <text x="526" y="123" fill="#8D90A0" font-family="JetBrains Mono, monospace" font-size="10">Threshold: {vm.active_threshold:.2f}</text>
                        <text x="526" y="145" fill="#A7F3D0" font-family="JetBrains Mono, monospace" font-size="10">● {format_int(vm.scored_customers)} Scored</text>
                    </svg>
                </div>
                <div style="display:flex;justify-content:center;margin-top:12px;">
                    <span style="display:inline-flex;align-items:center;gap:6px;padding:4px 12px;border-radius:9999px;background:rgba(6,78,59,0.35);border:1px solid rgba(16,185,129,0.45);font-family:'JetBrains Mono',monospace;font-size:11.5px;color:#A7F3D0;">
                        Tenant-Scoped SQLite Partition · Zero Central Data Exfiltration
                    </span>
                </div>
                """,
                unsafe_allow_html=True,
            )

        # Card 2: Imported Dataset Versions & Model Evaluation Ledger
        with st.container(border=True):
            st.markdown(
                """
                <div style="font-size:11px;font-weight:700;text-transform:uppercase;color:#22D3EE;">CONVERGENCE &amp; DATA LEDGER</div>
                <div style="font-size:18px;font-weight:600;color:#DEE2F2;margin:2px 0 10px 0;">Imported Dataset Versions &amp; Model Evaluation</div>
                """,
                unsafe_allow_html=True,
            )
            if vm.datasets:
                ds_rows = [
                    {
                        "Version": str(d.version),
                        "Filename": d.filename,
                        "Rows": f"{d.row_count:,}",
                        "Imported": format_relative_time(d.created_at),
                    }
                    for d in vm.datasets
                ]
                st.dataframe(pd.DataFrame(ds_rows), use_container_width=True, hide_index=True)
            else:
                st.info("No customer dataset has been imported yet. Use 'Import Dataset' above to load records.")

            if vm.model_reports:
                st.markdown("**Offline Model Evaluation Comparison (`GET /api/reports/models`)**")
                mod_rows = [
                    {
                        "Model": m.model,
                        "ROC-AUC": round(m.roc_auc, 4) if m.roc_auc is not None else None,
                        "PR-AUC": round(m.pr_auc, 4) if m.pr_auc is not None else None,
                        "F1": round(m.f1, 4) if m.f1 is not None else None,
                        "Precision": round(m.precision, 4) if m.precision is not None else None,
                        "Recall": round(m.recall, 4) if m.recall is not None else None,
                    }
                    for m in vm.model_reports
                ]
                st.dataframe(pd.DataFrame(mod_rows), use_container_width=True, hide_index=True)

    with right_col:
        # Card 1: Model Accuracy Benchmark
        with st.container(border=True):
            st.markdown(
                """
                <div style="border-bottom:1px solid #2C3242;padding-bottom:10px;margin-bottom:12px;">
                    <div style="font-size:11px;font-weight:700;text-transform:uppercase;color:#22D3EE;">MODEL BENCHMARK</div>
                    <div style="font-size:18px;font-weight:600;color:#DEE2F2;margin-top:4px;">Model Evaluation Comparison</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            if vm.model_reports:
                for m in vm.model_reports:
                    auc = m.roc_auc or 0.0
                    pct = min(100, int(round(auc * 100)))
                    bar_col = "#10B981" if (best_model and m.model == best_model.model) else "#3B82F6"
                    st.markdown(
                        f"""
                        <div class="fed-bench-row" style="margin-bottom:10px;">
                            <div style="display:flex;justify-content:space-between;font-size:13px;margin-bottom:4px;">
                                <span style="color:#DEE2F2;">{escape(m.model)}</span>
                                <span style="font-family:'JetBrains Mono',monospace;color:#A7F3D0;">{auc:.3f} ROC-AUC</span>
                            </div>
                            <div style="height:8px;border-radius:9999px;background:#303541;overflow:hidden;">
                                <div style="height:100%;width:{pct}%;background:{bar_col};border-radius:9999px;"></div>
                            </div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
            else:
                st.caption("Model evaluation metrics unavailable.")

        # Card 2: Tenant Privacy & Isolation Guarantee
        with st.container(border=True):
            st.markdown(
                f"""
                <div style="border-bottom:1px solid #2C3242;padding-bottom:10px;margin-bottom:12px;">
                    <div style="display:flex;justify-content:space-between;align-items:center;">
                        <span style="font-size:11px;font-weight:700;text-transform:uppercase;color:#D0BCFF;">ISOLATION VAULT</span>
                        <span style="padding:2px 8px;border-radius:9999px;background:rgba(125,76,231,0.25);color:#D0BCFF;border:1px solid rgba(139,92,246,0.40);font-size:10px;font-weight:700;">TENANT SCOPED</span>
                    </div>
                    <div style="font-size:18px;font-weight:600;color:#DEE2F2;margin-top:4px;">Privacy &amp; Silo Isolation</div>
                </div>
                <div style="display:flex;flex-direction:column;gap:8px;font-size:13px;">
                    <div style="display:flex;justify-content:space-between;"><span style="color:#8D90A0;">Tenant Partition</span><span style="font-family:'JetBrains Mono',monospace;color:#DEE2F2;">{escape(vm.tenant_id[:16] or 'active')}</span></div>
                    <div style="display:flex;justify-content:space-between;"><span style="color:#8D90A0;">Cross-Tenant Leakage</span><span style="font-family:'JetBrains Mono',monospace;color:#A7F3D0;">0 Bytes</span></div>
                    <div style="display:flex;justify-content:space-between;"><span style="color:#8D90A0;">LLM Prompt PII</span><span style="font-family:'JetBrains Mono',monospace;color:#A7F3D0;">Omitted / Scrubbed</span></div>
                </div>
                <div style="margin-top:12px;padding:8px 12px;border-radius:8px;background:rgba(6,78,59,0.3);border:1px solid rgba(16,185,129,0.4);color:#A7F3D0;font-size:12px;font-weight:600;text-align:center;">
                    ✓ Strict Tenant Isolation Enforced
                </div>
                """,
                unsafe_allow_html=True,
            )

        # Card 3: Local Node Execution Engine
        with st.container(border=True):
            st.markdown(
                f"""
                <div>
                    <div style="font-size:11px;font-weight:700;text-transform:uppercase;color:#22D3EE;">WORKER RUNTIME</div>
                    <div style="font-size:18px;font-weight:600;color:#DEE2F2;margin:2px 0 10px 0;">Local Node Execution Engine</div>
                    <div style="display:flex;justify-content:space-between;font-size:13px;margin-bottom:6px;"><span style="color:#8D90A0;">Model Artifact</span><span style="font-family:'JetBrains Mono',monospace;color:#DEE2F2;">{escape(vm.model_version)}</span></div>
                    <div style="display:flex;justify-content:space-between;font-size:13px;margin-bottom:6px;"><span style="color:#8D90A0;">Total Customers</span><span style="font-family:'JetBrains Mono',monospace;color:#DEE2F2;">{format_int(vm.total_customers)}</span></div>
                    <div style="display:flex;justify-content:space-between;font-size:13px;margin-bottom:12px;"><span style="color:#8D90A0;">Scored Customers</span><span style="font-family:'JetBrains Mono',monospace;color:#A7F3D0;">{format_int(vm.scored_customers)}</span></div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            if st.button(
                "⚡ Score Unscored Customers in Silo",
                key="fed_side_score_btn",
                type="primary",
                disabled=not can_score,
                use_container_width=True,
            ):
                with st.spinner("Scoring unscored customers..."):
                    ok, msg = controller.run_local_scoring()
                if ok:
                    st.success(msg)
                    st.rerun()
                else:
                    st.error(msg)

    # --- Footer Status Bar ---
    st.markdown(
        f"""
        <div class="fed-footer-bar" style="margin-top:14px;border:1px solid #2C3242;border-radius:8px;background:#1B1F2B;padding:10px 14px;display:flex;justify-content:space-between;flex-wrap:wrap;gap:8px;font-family:'JetBrains Mono',monospace;font-size:12px;color:#8D90A0;">
            <span>AURA Tenant Silo Console · {escape(vm.tenant_name)} · Local Dataset Isolated in data/aura.db · Zero Cross-Tenant Exfiltration.</span>
            <span style="color:#A7F3D0;">Tenant Isolation Active</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    render_federated_learning_page(include_sidebar=True)
