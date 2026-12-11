"""AURA Settings & Organization Governance Console (MVC View)."""
from html import escape
from pathlib import Path

import pandas as pd
import streamlit as st

from frontend.components.header import render_header
from frontend.components.loading_states import render_error_banner
from frontend.components.sidebar import render_sidebar
from frontend.controllers.settings_controller import SettingsController
from frontend.services.api_client import APIClient
from frontend.services.settings_service import SettingsService
from frontend.state import session
from frontend.utils.formatters import format_relative_time


def _load_theme_css() -> None:
    css_path = Path(__file__).resolve().parents[1] / "assets" / "styles" / "theme.css"
    theme_css = css_path.read_text(encoding="utf-8") if css_path.exists() else ""

    settings_css = """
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

        /* 5. Hover Effects on KPI Cards, Guardrail/Member Rows & Footer */
        .set-kpi-card {
            transition: transform 180ms cubic-bezier(0.2, 0, 0, 1), border-color 180ms ease, box-shadow 180ms ease !important;
        }
        .set-kpi-card:hover {
            transform: translateY(-2px) !important;
            border-color: #22D3EE !important;
            box-shadow: 0 8px 22px rgba(34, 211, 238, 0.16) !important;
        }
        .set-item-row,
        .set-footer-bar {
            transition: border-color 150ms ease, background-color 150ms ease, transform 150ms ease !important;
        }
        .set-item-row:hover {
            border-color: #22D3EE !important;
            background-color: #1E2434 !important;
            transform: translateX(2px) !important;
        }
        .set-footer-bar:hover {
            border-color: #3B82F6 !important;
            background-color: #1F2433 !important;
        }

        /* 6. Header Action Buttons, Section Tabs, Presets & Save Buttons */
        .st-key-set_discard_btn button,
        .st-key-set_save_llm_btn button,
        .st-key-set_invite_btn button,
        [class*="st-key-set_preset_"] button {
            background-color: #171B27 !important;
            color: #DEE2F2 !important;
            border: 1px solid #2C3242 !important;
            border-radius: 8px !important;
            min-height: 38px !important;
            font-size: 12px !important;
            transition: all 150ms ease !important;
        }
        .st-key-set_discard_btn button:hover,
        .st-key-set_save_llm_btn button:hover:not(:disabled),
        .st-key-set_invite_btn button:hover:not(:disabled),
        [class*="st-key-set_preset_"] button:hover {
            border-color: #22D3EE !important;
            color: #22D3EE !important;
            transform: translateY(-1px) !important;
        }
        .st-key-set_save_all_btn button,
        .st-key-set_save_mcia_btn button {
            background: linear-gradient(135deg, #2563EB 0%, #1D4ED8 100%) !important;
            color: #FFFFFF !important;
            border: 1px solid rgba(34, 211, 238, 0.45) !important;
            border-radius: 8px !important;
            min-height: 40px !important;
            font-size: 13.5px !important;
            transition: all 150ms ease !important;
        }
        .st-key-set_save_all_btn button:hover:not(:disabled),
        .st-key-set_save_mcia_btn button:hover:not(:disabled) {
            background: linear-gradient(135deg, #3B82F6 0%, #2563EB 100%) !important;
            box-shadow: 0 6px 20px rgba(37, 99, 235, 0.35) !important;
            transform: translateY(-1px) !important;
        }
        [class*="st-key-set_tab_"] button {
            border-radius: 8px !important;
            min-height: 40px !important;
            font-size: 13px !important;
            transition: all 150ms ease !important;
        }
        [class*="st-key-set_tab_"] button[kind="secondary"] {
            background-color: #1B1F2B !important;
            border: 1px solid #2C3242 !important;
            color: #C3C6D7 !important;
        }
        [class*="st-key-set_tab_"] button[kind="secondary"]:hover {
            border-color: #3B82F6 !important;
            color: #FFFFFF !important;
            transform: translateY(-1px) !important;
        }
    """
    st.markdown(f"<style>\n{theme_css}\n{settings_css}\n</style>", unsafe_allow_html=True)


def _role_badge_html(roles: list[str]) -> str:
    joined = " / ".join(roles) if roles else "USER"
    upper = joined.upper()
    if "OWNER" in upper:
        bg, fg, bd = "rgba(3,181,211,0.18)", "#22D3EE", "rgba(34,211,238,0.40)"
    elif "ADMIN" in upper:
        bg, fg, bd = "rgba(125,76,231,0.28)", "#D0BCFF", "rgba(139,92,246,0.40)"
    elif "APPROVER" in upper:
        bg, fg, bd = "rgba(120,53,15,0.30)", "#FDE68A", "rgba(245,158,11,0.40)"
    else:
        bg, fg, bd = "rgba(37,99,235,0.25)", "#B4C5FF", "rgba(59,130,246,0.40)"
    return (
        f'<span style="padding:2px 8px;border-radius:6px;background:{bg};color:{fg};'
        f'border:1px solid {bd};font-size:10px;font-weight:700;white-space:nowrap;">{escape(upper)}</span>'
    )


@st.dialog("Invite New Team Member")
def _open_invite_member_dialog(controller: SettingsController, can_manage: bool) -> None:
    if not can_manage:
        st.warning("User management is limited to organization OWNER and ADMIN roles.")
        return

    email = st.text_input("Work Email", key="set_inv_email")
    full_name = st.text_input("Full Name", key="set_inv_name")
    password = st.text_input("Temporary Password (10+ characters)", type="password", key="set_inv_pwd")
    roles_sel = st.multiselect("Roles", ["ANALYST", "APPROVER", "ADMIN"], default=["ANALYST"], key="set_inv_roles")

    if st.button("Add Member", type="primary", use_container_width=True):
        ok, msg = controller.invite_member(
            email=email,
            full_name=full_name,
            password=password,
            roles=roles_sel,
        )
        if ok:
            st.success(msg)
            st.rerun()
        else:
            st.error(msg)


def render_settings_page(*, include_sidebar: bool = True) -> None:
    _load_theme_css()
    session.init_session_defaults()

    if not session.is_authenticated():
        st.warning("Authentication required. Please sign in to access Settings.")
        st.stop()

    if include_sidebar:
        render_sidebar()

    token = session.get_access_token()
    controller = SettingsController(SettingsService(APIClient(token=token)))
    roles = session.get_current_roles()
    can_manage = (not roles) or bool(roles & {"OWNER", "ADMIN"})

    with st.spinner("Loading organization governance, MCIA weights, and RBAC seats..."):
        vm = controller.load_settings_view()

    if vm.unauthorized:
        st.warning("Your session has expired. Please sign in again.")
        session.clear_auth_session()
        st.rerun()

    render_header(
        breadcrumb="Settings",
        api_healthy=vm.health_ok,
        pending_notifications=vm.pending_notifications,
    )

    if vm.error_message:
        if render_error_banner(vm.error_message, retry_key="set_retry_banner"):
            st.rerun()

    # Initialize slider session state from persisted tenant weights
    for k in ("money", "time", "relation", "feasibility"):
        st.session_state.setdefault(f"set_w_{k}", int(round(vm.mcia_weights.get(k, 0.25) * 100)))

    w_m = int(st.session_state["set_w_money"])
    w_t = int(st.session_state["set_w_time"])
    w_r = int(st.session_state["set_w_relation"])
    w_f = int(st.session_state["set_w_feasibility"])
    w_sum = w_m + w_t + w_r + w_f

    # --- Page Header & Save Actions ---
    hdr_left, hdr_right = st.columns([2.0, 1.4])
    with hdr_left:
        st.markdown(
            """
            <div>
                <div style="font-size:11px;font-weight:700;letter-spacing:0.8px;color:#22D3EE;text-transform:uppercase;">PLATFORM ADMINISTRATION &amp; GOVERNANCE</div>
                <h1 style="margin:2px 0 4px 0;font-size:24px;font-weight:600;color:#DEE2F2;">Settings &amp; Organization Governance Console</h1>
                <p style="margin:0;font-size:13px;color:#C3C6D7;">Manage tenant profile, calibrate MCIA decision weights, configure LLM Gateway authorization, and govern team access roles.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with hdr_right:
        st.markdown("<div style='height:14px;'></div>", unsafe_allow_html=True)
        b_disc, b_save = st.columns(2)
        with b_disc:
            if st.button("Discard Changes", key="set_discard_btn", use_container_width=True):
                for k in ("money", "time", "relation", "feasibility"):
                    st.session_state[f"set_w_{k}"] = int(round(vm.mcia_weights.get(k, 0.25) * 100))
                st.rerun()
        with b_save:
            save_all_clicked = st.button(
                "💾 Save All Settings",
                key="set_save_all_btn",
                type="primary",
                disabled=(not can_manage or w_sum <= 0),
                use_container_width=True,
            )

    st.markdown("<div style='height:12px;'></div>", unsafe_allow_html=True)

    # --- 4 Top KPI Summary Cards ---
    def _set_kpi(title: str, val: str, val_color: str, sub: str, icon_bg: str, icon_fg: str, svg: str, val_size: str = "22px") -> None:
        st.markdown(
            f"""
            <div class="set-kpi-card" style="background:#1B1F2B;border:1px solid #2C3242;border-radius:12px;padding:20px;height:142px;display:flex;flex-direction:column;justify-content:space-between;">
                <div style="display:flex;align-items:flex-start;justify-content:space-between;gap:8px;">
                    <div style="min-width:0;">
                        <div style="font-size:12px;font-weight:700;letter-spacing:0.5px;text-transform:uppercase;color:#9CA3AF;white-space:nowrap;">{title}</div>
                        <div style="font-size:{val_size};font-weight:800;color:{val_color};font-variant-numeric:tabular-nums;margin-top:6px;line-height:1.18;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">{val}</div>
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
        _set_kpi(
            "ACTIVE TENANT ENTITY",
            vm.tenant_name,
            "#FFFFFF",
            f"ID: {vm.tenant_id[:8] or 'local'} · {vm.tenant_industry}",
            "#252A36",
            "#22D3EE",
            "<svg width='18' height='18' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2'><rect x='4' y='2' width='16' height='20' rx='2'/><path d='M9 22v-4h6v4'/><path d='M8 6h.01'/><path d='M16 6h.01'/><path d='M12 6h.01'/><path d='M12 10h.01'/><path d='M12 14h.01'/><path d='M16 10h.01'/><path d='M16 14h.01'/><path d='M8 10h.01'/><path d='M8 14h.01'/></svg>",
            val_size="24px",
        )
    with k2:
        mcia_lbl = "100% Valid" if w_sum == 100 else f"{w_sum}% Sum"
        _set_kpi(
            "MCIA WEIGHT CALIBRATION",
            mcia_lbl,
            "#A7F3D0" if w_sum == 100 else "#FDE68A",
            f"{w_m / 100:.2f}M · {w_t / 100:.2f}T · {w_r / 100:.2f}R · {w_f / 100:.2f}F",
            "rgba(6,78,59,0.35)",
            "#10B981",
            "<svg width='18' height='18' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2'><line x1='12' y1='3' x2='12' y2='21'/><path d='M5 6h14'/><path d='m5 6-3 7h6l-3-7Z'/><path d='m19 6-3 7h6l-3-7Z'/></svg>",
            val_size="26px",
        )
    with k3:
        gw_lbl = "Active & Protected" if vm.llm_available else "Deterministic Guard"
        gw_sub = f"{vm.llm_model or 'Rule Engine'} · Zero PII"
        _set_kpi(
            "LLM GATEWAY VAULT",
            gw_lbl,
            "#D0BCFF",
            gw_sub,
            "rgba(125,76,231,0.28)",
            "#D0BCFF",
            "<svg width='18' height='18' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2'><rect x='3' y='11' width='18' height='11' rx='2'/><path d='M7 11V7a5 5 0 0 1 10 0v4'/></svg>",
            val_size="21px",
        )
    with k4:
        seats_lbl = f"{len(vm.team_members)} Active Seats" if not vm.team_access_restricted else "Admin Restricted"
        _set_kpi(
            "TEAM SEATS",
            seats_lbl,
            "#FFFFFF",
            f"Threshold: {vm.active_threshold:.2f} · RBAC Active",
            "#252A36",
            "#3B82F6",
            "<svg width='18' height='18' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2'><path d='M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2'/><circle cx='9' cy='7' r='4'/><path d='M22 21v-2a4 4 0 0 0-3-3.87'/><path d='M16 3.13a4 4 0 0 1 0 7.75'/></svg>",
            val_size="25px",
        )

    st.markdown("<div style='height:12px;'></div>", unsafe_allow_html=True)

    # --- Settings Section Tabs ---
    st.session_state.setdefault("set_active_tab", "overview")
    t1, t2, t3, t4 = st.columns(4)
    tab_defs = [
        ("overview", "⚖ MCIA & Governance Console", t1),
        ("llm", "🤖 Central LLM Gateway", t2),
        ("rbac", "👥 Team & RBAC Access", t3),
        ("audit", "🛡 Organization & Audit Log", t4),
    ]
    for tab_key, tab_lbl, col in tab_defs:
        with col:
            if st.button(
                tab_lbl,
                key=f"set_tab_{tab_key}",
                type="primary" if st.session_state["set_active_tab"] == tab_key else "secondary",
                use_container_width=True,
            ):
                st.session_state["set_active_tab"] = tab_key
                st.rerun()

    st.markdown("<div style='height:8px;'></div>", unsafe_allow_html=True)
    active_tab = st.session_state["set_active_tab"]

    # Track LLM form values even when on overview tab
    llm_enabled_val = st.session_state.get("set_llm_enabled", vm.llm_enabled)
    llm_limit_val = int(st.session_state.get("set_llm_limit", vm.llm_daily_limit))

    if save_all_clicked:
        ok_mcia, msg_mcia = controller.save_mcia_weights(w_m, w_t, w_r, w_f)
        ok_llm, msg_llm = controller.save_llm_settings(
            enabled=bool(llm_enabled_val),
            daily_call_limit=llm_limit_val,
        )
        if ok_mcia:
            st.success(msg_mcia)
        else:
            st.error(f"MCIA Weights: {msg_mcia}")
        if ok_llm:
            st.success(msg_llm)
        elif "credentials" not in msg_llm.lower():
            st.warning(f"LLM Gateway: {msg_llm}")

    # --- Primary Two-Column Layout (Overview / MCIA) ---
    if active_tab in ("overview", "llm"):
        left_col, right_col = st.columns([1.35, 1.0], gap="large")

        with left_col:
            # Card 1: MCIA Decision Weights Studio
            with st.container(border=True):
                st.markdown(
                    """
                    <div style="display:flex;justify-content:space-between;align-items:flex-start;flex-wrap:wrap;gap:8px;margin-bottom:10px;">
                        <div>
                            <div style="font-size:11px;font-weight:700;text-transform:uppercase;color:#22D3EE;">MULTI-CRITERIA DECISION WEIGHTS</div>
                            <div style="font-size:18px;font-weight:600;color:#DEE2F2;margin-top:2px;">MCIA Decision Weights Studio</div>
                            <div style="font-size:12px;color:#C3C6D7;margin-top:2px;">Calibrate the multi-criteria trade-offs used by the Strategy Agent to rank retention interventions.</div>
                        </div>
                        <span style="padding:3px 9px;border-radius:6px;background:rgba(37,99,235,0.25);border:1px solid rgba(59,130,246,0.40);font-family:'JetBrains Mono',monospace;font-size:11px;color:#B4C5FF;">
                            STRATEGY GOVERNANCE
                        </span>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

                st.slider("Money Weight (Cost & Margin Protection)", 0, 100, key="set_w_money")
                st.slider("Time Weight (Execution Speed & Immediacy)", 0, 100, key="set_w_time")
                st.slider("Relationship Weight (Brand Loyalty & NPS Lift)", 0, 100, key="set_w_relation")
                st.slider("Feasibility Weight (Technical & Operational Ease)", 0, 100, key="set_w_feasibility")

                sum_color = "#A7F3D0" if w_sum == 100 else ("#FDE68A" if w_sum > 0 else "#FECACA")
                sum_badge = "MATHEMATICALLY VALID" if w_sum == 100 else ("AUTO-NORMALIZED ON SAVE" if w_sum > 0 else "SUM MUST BE > 0")
                st.markdown(
                    f"""
                    <div style="padding:10px 14px;border-radius:8px;background:#171B27;border:1px solid #2C3242;display:flex;justify-content:space-between;align-items:center;margin:8px 0 12px 0;">
                        <span style="font-size:13px;font-weight:600;color:#DEE2F2;">Total Weight Sum: <span style="font-family:'JetBrains Mono',monospace;">{w_sum}%</span></span>
                        <span style="padding:2px 10px;border-radius:9999px;background:rgba(6,78,59,0.35);border:1px solid rgba(16,185,129,0.4);font-size:11px;font-weight:700;color:{sum_color};">{sum_badge}</span>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

                st.caption("Quick Preset Configurations")
                p1, p2, p3, p4 = st.columns(4)
                presets = [
                    ("Balanced (25/25/25/25)", (25, 25, 25, 25), p1),
                    ("VIP (10/20/50/20)", (10, 20, 50, 20), p2),
                    ("Lean (50/20/15/15)", (50, 20, 15, 15), p3),
                    ("Crisis (15/50/20/15)", (15, 50, 20, 15), p4),
                ]
                for idx, (plabel, pvals, pcol) in enumerate(presets):
                    with pcol:
                        if st.button(plabel, key=f"set_preset_{idx}", use_container_width=True):
                            st.session_state["set_w_money"] = pvals[0]
                            st.session_state["set_w_time"] = pvals[1]
                            st.session_state["set_w_relation"] = pvals[2]
                            st.session_state["set_w_feasibility"] = pvals[3]
                            st.rerun()

                if st.button("Save MCIA Weights", key="set_save_mcia_btn", type="primary", disabled=(not can_manage or w_sum <= 0)):
                    ok, msg = controller.save_mcia_weights(w_m, w_t, w_r, w_f)
                    if ok:
                        st.success(msg)
                        st.rerun()
                    else:
                        st.error(msg)

            # Card 2: Real-Time Proposal Re-Ranking Preview
            with st.container(border=True):
                st.markdown(
                    """
                    <div style="font-size:11px;font-weight:700;text-transform:uppercase;color:#8D90A0;">DIRECT SENSITIVITY FEEDBACK</div>
                    <div style="font-size:18px;font-weight:600;color:#DEE2F2;margin:2px 0 4px 0;">Real-Time Proposal Re-Ranking Preview</div>
                    <div style="font-size:12px;color:#C3C6D7;margin-bottom:10px;">Live simulation of how your current slider weights rank the backend action library:</div>
                    """,
                    unsafe_allow_html=True,
                )
                ranked_preview = controller.preview_reranking(
                    vm.action_library,
                    money_pct=w_m,
                    time_pct=w_t,
                    relation_pct=w_r,
                    feasibility_pct=w_f,
                )
                if ranked_preview:
                    prev_rows = [
                        {
                            "Rank": f"Rank #{idx}",
                            "Intervention Strategy": item["name"],
                            "MCIA Score": item["mcia_score"],
                            "Tier": "Top Recommendation" if idx == 1 else ("Secondary" if idx == 2 else "Candidate"),
                        }
                        for idx, item in enumerate(ranked_preview, start=1)
                    ]
                    st.dataframe(pd.DataFrame(prev_rows), use_container_width=True, hide_index=True)
                else:
                    st.info("Action library unavailable.")

        with right_col:
            # Card 1: Central LLM Gateway Vault
            with st.container(border=True):
                st.markdown(
                    """
                    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">
                        <div>
                            <div style="font-size:11px;font-weight:700;text-transform:uppercase;color:#D0BCFF;">CENTRAL LLM GATEWAY VAULT</div>
                            <div style="font-size:18px;font-weight:600;color:#DEE2F2;margin-top:2px;">LLM Gateway Configuration</div>
                        </div>
                        <span style="padding:3px 9px;border-radius:6px;background:rgba(6,78,59,0.35);border:1px solid rgba(16,185,129,0.40);font-size:10px;font-weight:700;color:#A7F3D0;">
                            ZERO-PII SHIELD ACTIVE
                        </span>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
                st.checkbox(
                    "Authorize Generative AI for Diagnose & Strategy Agents",
                    value=vm.llm_enabled,
                    key="set_llm_enabled",
                    disabled=not can_manage,
                )
                st.text_input(
                    "Configured Server Model",
                    value=vm.llm_model or "Not configured on server",
                    disabled=True,
                    key="set_llm_model_ro",
                )
                st.number_input(
                    "Daily Tenant Call Quota",
                    min_value=1,
                    max_value=10000,
                    value=int(vm.llm_daily_limit),
                    key="set_llm_limit",
                    disabled=not can_manage,
                )
                st.caption(
                    "Provider API keys are stored only in server environment variables and are never exposed to the client."
                )
                if st.button("Save LLM Authorization", key="set_save_llm_btn", disabled=not can_manage, use_container_width=True):
                    ok, msg = controller.save_llm_settings(
                        enabled=bool(st.session_state["set_llm_enabled"]),
                        daily_call_limit=int(st.session_state["set_llm_limit"]),
                    )
                    if ok:
                        st.success(msg)
                        st.rerun()
                    else:
                        st.error(msg)

            # Card 2: Privacy & Resilience Controls
            with st.container(border=True):
                st.markdown(
                    """
                    <div style="font-size:11px;font-weight:700;text-transform:uppercase;color:#8D90A0;">PRIVACY &amp; RESILIENCE CONTROLS</div>
                    <div style="font-size:18px;font-weight:600;color:#DEE2F2;margin:2px 0 10px 0;">Guardrails &amp; Approval Thresholds</div>
                    <div style="display:flex;flex-direction:column;gap:8px;font-size:12px;color:#DEE2F2;">
                        <div style="padding:10px 12px;border-radius:8px;background:#171B27;border:1px solid #2C3242;">
                            ✓ Automatic PII Stripping (Customer IDs, emails, and names omitted from LLM prompts)
                        </div>
                        <div style="padding:10px 12px;border-radius:8px;background:#171B27;border:1px solid #2C3242;">
                            ✓ Deterministic Fallback Guard (Auto-switches to rule engine if LLM unavailable)
                        </div>
                        <div style="padding:10px 12px;border-radius:8px;background:#171B27;border:1px solid #2C3242;">
                            ✓ Human-in-the-Loop Gate (LangGraph execution pauses until Approver sign-off)
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

            # Card 3: Team Members & Permissions
            with st.container(border=True):
                st.markdown(
                    f"""
                    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">
                        <div style="font-size:18px;font-weight:600;color:#DEE2F2;">Team Members &amp; Permissions</div>
                        <span style="padding:3px 9px;border-radius:6px;background:#252A36;border:1px solid #2C3242;font-family:'JetBrains Mono',monospace;font-size:11px;color:#22D3EE;">
                            {len(vm.team_members)} ACTIVE SEATS
                        </span>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
                if vm.team_access_restricted:
                    st.info("Team seat management is limited to organization OWNER and ADMIN roles.")
                elif vm.team_members:
                    for member in vm.team_members[:6]:
                        m_name = member.get("full_name") or member.get("email") or "Member"
                        m_email = member.get("email") or ""
                        m_roles = member.get("roles") or []
                        st.markdown(
                            f"""
                            <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;padding:8px 12px;border-radius:8px;background:#171B27;border:1px solid #2C3242;margin-bottom:6px;">
                                <div style="min-width:0;">
                                    <div style="font-size:13px;font-weight:600;color:#DEE2F2;">{escape(m_name)}</div>
                                    <div style="font-family:'JetBrains Mono',monospace;font-size:11px;color:#8D90A0;">{escape(m_email)}</div>
                                </div>
                                {_role_badge_html(m_roles)}
                            </div>
                            """,
                            unsafe_allow_html=True,
                        )
                if st.button("➕ Invite New Team Member", key="set_invite_btn", disabled=not can_manage, use_container_width=True):
                    _open_invite_member_dialog(controller, can_manage)

    elif active_tab == "rbac":
        with st.container(border=True):
            st.markdown("### Team & RBAC Access Directory")
            if vm.team_access_restricted:
                st.info("Viewing and inviting tenant users requires OWNER or ADMIN role.")
            else:
                if vm.team_members:
                    df_users = pd.DataFrame(
                        [
                            {
                                "Full Name": m.get("full_name"),
                                "Email": m.get("email"),
                                "Roles": ", ".join(m.get("roles") or []),
                                "Active": m.get("is_active", True),
                            }
                            for m in vm.team_members
                        ]
                    )
                    st.dataframe(df_users, use_container_width=True, hide_index=True)
                if st.button("➕ Invite New Team Member", key="set_rbac_invite_btn", type="primary", disabled=not can_manage):
                    _open_invite_member_dialog(controller, can_manage)

    elif active_tab == "audit":
        with st.container(border=True):
            st.markdown("### Organization Governance & Audit Ledger (`GET /api/audit`)")
            if vm.audit_logs:
                df_audit = pd.DataFrame(
                    [
                        {
                            "Action": a.get("action"),
                            "Resource": f"{a.get('resource_type', '')}:{str(a.get('resource_id', ''))[:10]}",
                            "When": format_relative_time(a.get("created_at")),
                            "Details": str(a.get("details") or {}),
                        }
                        for a in vm.audit_logs
                    ]
                )
                st.dataframe(df_audit, use_container_width=True, hide_index=True)
            else:
                st.info("No audit log events recorded yet.")

    # --- Footer Status Bar ---
    st.markdown(
        f"""
        <div style="margin-top:14px;border:1px solid #2C3242;border-radius:8px;background:#1B1F2B;padding:10px 14px;display:flex;justify-content:space-between;flex-wrap:wrap;gap:8px;font-family:'JetBrains Mono',monospace;font-size:12px;color:#8D90A0;">
            <span>Tenant Schema: {escape(vm.tenant_name)} · Database: sqlite:///./data/aura.db · Security Status: Compliant.</span>
            <span style="color:#A7F3D0;">Governance Active</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    render_settings_page(include_sidebar=True)
