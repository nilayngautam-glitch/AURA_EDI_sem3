"""AURA Agent Control Center — LangGraph Swarm Telemetry (MVC View)."""
from html import escape
from pathlib import Path

import streamlit as st

from frontend.components.header import render_header
from frontend.components.loading_states import render_empty_state, render_error_banner
from frontend.components.sidebar import render_sidebar
from frontend.controllers.agent_controller import (
    AgentController,
    compute_duration_ms,
    format_duration_label,
)
from frontend.models.agent_models import AgentExecutionStep, AnalysisRunDetail, LLMGatewayStatus
from frontend.services.agent_service import AgentService
from frontend.services.api_client import APIClient
from frontend.state import session
from frontend.utils.formatters import format_relative_time


def _load_theme_css() -> None:
    css_path = Path(__file__).resolve().parents[1] / "assets" / "styles" / "theme.css"
    theme_css = css_path.read_text(encoding="utf-8") if css_path.exists() else ""

    agent_css = """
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

        /* 5. Hover Effects on KPI Cards, DAG Step Cards, Matrix Rows & Footer */
        .acc-kpi-card {
            transition: transform 180ms cubic-bezier(0.2, 0, 0, 1), border-color 180ms ease, box-shadow 180ms ease !important;
        }
        .acc-kpi-card:hover {
            transform: translateY(-2px) !important;
            border-color: #22D3EE !important;
            box-shadow: 0 8px 22px rgba(34, 211, 238, 0.16) !important;
        }
        .acc-step-card {
            transition: transform 160ms ease, border-color 160ms ease, background-color 160ms ease !important;
        }
        .acc-step-card:hover {
            border-color: #22D3EE !important;
            background-color: #1D2333 !important;
            transform: translateX(3px) !important;
        }
        .acc-matrix-row {
            transition: background-color 140ms ease, padding-left 140ms ease !important;
            border-radius: 6px !important;
        }
        .acc-matrix-row:hover {
            background-color: rgba(34, 211, 238, 0.06) !important;
            padding-left: 6px !important;
            padding-right: 6px !important;
        }
        .acc-footer-bar {
            transition: border-color 160ms ease, background-color 160ms ease !important;
        }
        .acc-footer-bar:hover {
            border-color: #3B82F6 !important;
            background-color: #1F2433 !important;
        }

        /* 6. Top Action Buttons & Run Selector */
        .st-key-acc_refresh_btn button,
        .st-key-acc_config_llm_btn button {
            background-color: #1B1F2B !important;
            color: #DEE2F2 !important;
            border: 1px solid #2C3242 !important;
            border-radius: 8px !important;
            min-height: 40px !important;
            font-size: 13px !important;
            transition: all 150ms ease !important;
        }
        .st-key-acc_refresh_btn button:hover,
        .st-key-acc_config_llm_btn button:hover {
            border-color: #22D3EE !important;
            color: #22D3EE !important;
            transform: translateY(-1px) !important;
        }
        .st-key-acc_trigger_swarm_btn button,
        .st-key-acc_jump_retention_btn button {
            background: linear-gradient(135deg, #2563EB 0%, #1D4ED8 100%) !important;
            color: #FFFFFF !important;
            border: 1px solid rgba(34, 211, 238, 0.45) !important;
            border-radius: 8px !important;
            min-height: 40px !important;
            font-size: 13.5px !important;
            transition: all 150ms ease !important;
        }
        .st-key-acc_trigger_swarm_btn button:hover,
        .st-key-acc_jump_retention_btn button:hover {
            background: linear-gradient(135deg, #3B82F6 0%, #2563EB 100%) !important;
            box-shadow: 0 6px 20px rgba(37, 99, 235, 0.35) !important;
            transform: translateY(-1px) !important;
        }
        .st-key-acc_run_selector div[data-baseweb="select"] * {
            color: #22D3EE !important;
        }
        .st-key-acc_run_selector div[data-baseweb="select"] > div {
            background-color: #1B1F2B !important;
            border: 1px solid #2C3242 !important;
            border-radius: 8px !important;
            min-height: 38px !important;
        }
    """
    st.markdown(f"<style>\n{theme_css}\n{agent_css}\n</style>", unsafe_allow_html=True)


def _run_status_pill(status: str) -> str:
    st_val = (status or "unknown").lower()
    if st_val in ("pending_approval", "running", "awaiting_approval"):
        return (
            '<span style="display:inline-flex;align-items:center;gap:6px;padding:4px 12px;border-radius:9999px;'
            'background:rgba(120,53,15,0.40);color:#FDE68A;border:1px solid rgba(245,158,11,0.50);'
            'font-size:11px;font-weight:700;text-transform:uppercase;white-space:nowrap;">'
            '<span style="width:7px;height:7px;border-radius:9999px;background:#F59E0B;display:inline-block;"></span>'
            "PAUSED AT HUMAN APPROVAL INTERRUPT</span>"
        )
    if st_val.startswith("completed") or st_val == "approved":
        return (
            '<span style="display:inline-flex;align-items:center;gap:6px;padding:4px 12px;border-radius:9999px;'
            'background:rgba(6,78,59,0.40);color:#A7F3D0;border:1px solid rgba(16,185,129,0.45);'
            'font-size:11px;font-weight:700;text-transform:uppercase;white-space:nowrap;">'
            f"{escape(st_val.replace('_', ' '))}</span>"
        )
    if st_val == "failed":
        return (
            '<span style="display:inline-flex;align-items:center;gap:6px;padding:4px 12px;border-radius:9999px;'
            'background:rgba(127,29,29,0.40);color:#FECACA;border:1px solid rgba(239,68,68,0.45);'
            'font-size:11px;font-weight:700;text-transform:uppercase;white-space:nowrap;">FAILED</span>'
        )
    return (
        '<span style="display:inline-flex;align-items:center;gap:6px;padding:4px 12px;border-radius:9999px;'
        'background:rgba(44,50,66,0.50);color:#C3C6D7;border:1px solid #2C3242;'
        f'font-size:11px;font-weight:700;text-transform:uppercase;white-space:nowrap;">{escape(st_val)}</span>'
    )


def _step_badge_html(status: str, latency_label: str) -> str:
    st_val = (status or "pending").lower()
    if st_val == "completed":
        return (
            f'<span style="padding:3px 10px;border-radius:9999px;background:rgba(6,78,59,0.40);'
            f'color:#A7F3D0;border:1px solid rgba(16,185,129,0.40);font-family:\'JetBrains Mono\',monospace;'
            f'font-size:11px;white-space:nowrap;">COMPLETED · {escape(latency_label)}</span>'
        )
    if st_val == "failed":
        return (
            f'<span style="padding:3px 10px;border-radius:9999px;background:rgba(127,29,29,0.40);'
            f'color:#FECACA;border:1px solid rgba(239,68,68,0.45);font-family:\'JetBrains Mono\',monospace;'
            f'font-size:11px;white-space:nowrap;">FAILED · {escape(latency_label)}</span>'
        )
    return (
        '<span style="padding:3px 10px;border-radius:9999px;background:rgba(37,99,235,0.25);'
        'color:#B4C5FF;border:1px solid rgba(59,130,246,0.40);font-size:11px;font-weight:600;'
        'text-transform:uppercase;white-space:nowrap;">QUEUED / PENDING RESUME</span>'
    )


def _find_step(run: AnalysisRunDetail, prefix: str) -> AgentExecutionStep | None:
    for step in run.agent_executions:
        if step.agent.lower().startswith(prefix.lower()):
            return step
    return None


@st.dialog("Configure LLM Gateway")
def _open_llm_gateway_dialog(
    controller: AgentController,
    llm: LLMGatewayStatus,
    can_edit: bool,
) -> None:
    st.caption(
        "Server-side provider credentials are never exposed to the browser. "
        "Without tenant authorization and server credentials, deterministic explanations remain active."
    )
    if not can_edit:
        st.warning("Updating LLM Gateway authorization requires OWNER or ADMIN role.")

    enabled = st.checkbox(
        "Authorize configured LLM provider for this organization",
        value=llm.enabled_for_tenant,
        key="acc_llm_enabled",
    )
    limit = st.number_input(
        "Daily call limit",
        min_value=1,
        max_value=10000,
        value=int(llm.daily_call_limit or 50),
        key="acc_llm_limit",
    )
    if not llm.provider_configured:
        st.info("No server-side LLM provider credentials are currently configured; deterministic fallback is active.")

    if st.button("Save LLM Gateway Settings", type="primary", use_container_width=True, disabled=not can_edit):
        ok, msg = controller.update_llm_gateway(enabled=enabled, daily_call_limit=int(limit))
        if ok:
            st.success(msg)
            st.rerun()
        else:
            st.error(msg)


@st.dialog("Trigger Diagnostic Swarm")
def _open_trigger_swarm_dialog(controller: AgentController, customer_options: list[dict], can_trigger: bool) -> None:
    if not can_trigger:
        st.warning("Triggering the 5-agent workflow requires ANALYST or APPROVER role.")
        return
    if not customer_options:
        st.info("No customers imported yet. Import a dataset from Dashboard or Customers first.")
        return

    options = [
        (
            str(c.get("customer_id")),
            f"{c.get('customer_id')} — {c.get('segment') or 'Unspecified'} "
            f"(Risk: {float(c['churn_probability']) * 100:.1f}%)"
            if c.get("churn_probability") is not None
            else f"{c.get('customer_id')} — {c.get('segment') or 'Unspecified'} (Unscored)",
        )
        for c in customer_options
        if c.get("customer_id")
    ]
    selected = st.selectbox(
        "Target Customer",
        options,
        format_func=lambda opt: opt[1],
        key="acc_trigger_customer_select",
    )
    if st.button("⚡ Execute 5-Agent LangGraph Swarm", type="primary", use_container_width=True):
        with st.spinner(f"Executing LangGraph swarm for {selected[0]}..."):
            ok, msg, new_run_id = controller.trigger_swarm(selected[0])
        if ok:
            if new_run_id:
                st.session_state["acc_selected_run_id"] = new_run_id
            st.success(msg)
            st.rerun()
        else:
            st.error(msg)


def _render_dag_pipeline(run: AnalysisRunDetail, llm: LLMGatewayStatus) -> None:
    detect = _find_step(run, "Detect")
    diagnose = _find_step(run, "Diagnose")
    predict = _find_step(run, "Predict")
    strategy = _find_step(run, "Strategy")
    approval = _find_step(run, "HumanApproval")
    execute = _find_step(run, "Execute")

    # 1. Detect
    det_lat = format_duration_label(compute_duration_ms(detect.started_at, detect.completed_at)) if detect else "—"
    det_signals = len((detect.output or {}).get("signals", [])) if detect and isinstance(detect.output, dict) else 0
    det_desc = (
        f"Identified {det_signals} degradation/account signal(s) from customer snapshot."
        if detect
        else "Awaiting feature ingestion."
    )

    # 2. Diagnose
    diag_lat = format_duration_label(compute_duration_ms(diagnose.started_at, diagnose.completed_at)) if diagnose else "—"
    diag_items = len((diagnose.output or {}).get("items", [])) if diagnose and isinstance(diagnose.output, dict) else 0
    diag_mode = f"LLM ({llm.model})" if llm.available and llm.model else "Deterministic Rules (Fallback)"
    diag_desc = (
        f"Synthesized {diag_items} diagnostic root-cause item(s) via {diag_mode}."
        if diagnose
        else "Awaiting diagnosis."
    )

    # 3. Predict
    pred_lat = format_duration_label(compute_duration_ms(predict.started_at, predict.completed_at)) if predict else "—"
    pred_out = predict.output if predict and isinstance(predict.output, dict) else {}
    if predict and "churn_probability" in pred_out:
        prob_val = float(pred_out["churn_probability"]) * 100.0
        risk_lbl = str(pred_out.get("risk_level", "UNKNOWN"))
        pred_desc = f"Churn Prob: {prob_val:.1f}% · Risk Level: {risk_lbl}"
    else:
        pred_desc = "Awaiting ML inference."

    # 4. Strategy
    strat_lat = format_duration_label(compute_duration_ms(strategy.started_at, strategy.completed_at)) if strategy else "—"
    strat_cands = (strategy.output or {}).get("candidates", []) if strategy and isinstance(strategy.output, dict) else []
    if strategy and strat_cands:
        top_cand = strat_cands[0]
        strat_desc = (
            f"Synthesized {len(strat_cands)} MCIA candidate(s). Top Rank: {top_cand.get('name', 'Action')} "
            f"(MCIA Score: {float(top_cand.get('mcia_score', 0.0)):.3f})."
        )
    elif strategy:
        strat_desc = "Completed MCIA evaluation (no eligible candidates)."
    else:
        strat_desc = "Awaiting MCIA strategy ranking."

    # 5. Human Approval Interrupt
    is_paused = (run.status or "").lower() in ("pending_approval", "running", "awaiting_approval")
    if is_paused:
        app_border = "2px dashed #F59E0B"
        app_bg = "rgba(120, 53, 15, 0.20)"
        app_badge = (
            '<span style="padding:3px 10px;border-radius:9999px;background:rgba(120,53,15,0.50);'
            'color:#FDE68A;border:1px solid rgba(245,158,11,0.50);font-size:11px;font-weight:700;'
            'text-transform:uppercase;white-space:nowrap;">CURRENT ACTIVE STATE</span>'
        )
        app_desc = "PAUSED: Execution halted pending authorized review. Graph state persisted in SQLite checkpointer."
    elif approval:
        app_border = "1px solid #2C3242"
        app_bg = "#171B27"
        app_lat = format_duration_label(compute_duration_ms(approval.started_at, approval.completed_at))
        app_badge = _step_badge_html(approval.status, app_lat)
        dec = (approval.output or {}).get("decision", "reviewed") if isinstance(approval.output, dict) else "reviewed"
        app_desc = f"Human review completed: decision = {dec}."
    else:
        app_border = "1px solid #2C3242"
        app_bg = "#171B27"
        app_badge = _step_badge_html("completed", "0ms")
        app_desc = "No human approval interrupt required for this run."

    # 6. Execute
    exec_lat = format_duration_label(compute_duration_ms(execute.started_at, execute.completed_at)) if execute else "—"
    exec_desc = (
        f"Simulated execution recorded ({execute.status})."
        if execute
        else "Queued — will execute immediately upon human approval in Retention Actions."
    )

    ic_detect = "<span style='width:32px;height:32px;border-radius:8px;background:#252A36;color:#22D3EE;display:inline-flex;align-items:center;justify-content:center;flex-shrink:0;'><svg width='16' height='16' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2'><circle cx='12' cy='12' r='10'/><circle cx='12' cy='12' r='6'/><circle cx='12' cy='12' r='2'/></svg></span>"
    ic_diagnose = "<span style='width:32px;height:32px;border-radius:8px;background:rgba(125,76,231,0.28);color:#D0BCFF;display:inline-flex;align-items:center;justify-content:center;flex-shrink:0;'><svg width='16' height='16' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2'><path d='M12 2a7 7 0 0 1 7 7c0 2.38-1.19 4.47-3 5.74V17a2 2 0 0 1-2 2h-4a2 2 0 0 1-2-2v-2.26C6.19 13.47 5 11.38 5 9a7 7 0 0 1 7-7z'/></svg></span>"
    ic_predict = "<span style='width:32px;height:32px;border-radius:8px;background:#252A36;color:#22D3EE;display:inline-flex;align-items:center;justify-content:center;flex-shrink:0;'><svg width='16' height='16' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2'><polyline points='22 7 13.5 15.5 8.5 10.5 2 17'/><polyline points='16 7 22 7 22 13'/></svg></span>"
    ic_strategy = "<span style='width:32px;height:32px;border-radius:8px;background:rgba(125,76,231,0.28);color:#D0BCFF;display:inline-flex;align-items:center;justify-content:center;flex-shrink:0;'><svg width='16' height='16' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2'><path d='M9 18h6'/><path d='M10 22h4'/><path d='M12 2a7 7 0 0 0-4 12.7V17h8v-2.3A7 7 0 0 0 12 2z'/></svg></span>"
    ic_approval = "<span style='width:32px;height:32px;border-radius:8px;background:rgba(120,53,15,0.40);color:#F59E0B;display:inline-flex;align-items:center;justify-content:center;flex-shrink:0;'><svg width='16' height='16' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2'><polygon points='13 2 3 14 12 14 11 22 21 10 12 10 13 2'/></svg></span>"
    ic_execute = "<span style='width:32px;height:32px;border-radius:8px;background:rgba(37,99,235,0.25);color:#B4C5FF;display:inline-flex;align-items:center;justify-content:center;flex-shrink:0;'><svg width='16' height='16' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2'><line x1='22' y1='2' x2='11' y2='13'/><polygon points='22 2 15 22 11 13 2 9 22 2'/></svg></span>"

    cards = [
        f"<div class='acc-step-card' style='padding:14px 16px;border-radius:10px;background:#171B27;border:1px solid #2C3242;'>"
        f"<div style='display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;'>"
        f"<div style='display:flex;align-items:center;gap:10px;'>{ic_detect}<span style='font-size:14.5px;font-weight:800;color:#FFFFFF;'>1. DETECT AGENT</span></div>"
        f"{_step_badge_html(detect.status if detect else 'pending', det_lat)}</div>"
        f"<div style='font-size:12px;color:#8D90A0;margin-top:6px;padding-left:42px;'>Task: Rule-based &amp; statistical feature ingestion.</div>"
        f"<div style='font-size:13px;color:#DEE2F2;margin-top:3px;padding-left:42px;'>Result: {escape(det_desc)}</div></div>",

        f"<div class='acc-step-card' style='padding:14px 16px;border-radius:10px;background:#171B27;border:1px solid #2C3242;'>"
        f"<div style='display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;'>"
        f"<div style='display:flex;align-items:center;gap:10px;'>{ic_diagnose}<span style='font-size:14.5px;font-weight:800;color:#FFFFFF;'>2. DIAGNOSE AGENT</span></div>"
        f"{_step_badge_html(diagnose.status if diagnose else 'pending', diag_lat)}</div>"
        f"<div style='font-size:12px;color:#8D90A0;margin-top:6px;padding-left:42px;'>Task: Root-cause analysis via sanitized LLM gateway / deterministic rules.</div>"
        f"<div style='font-size:13px;color:#DEE2F2;margin-top:3px;padding-left:42px;'>Result: {escape(diag_desc)}</div></div>",

        f"<div class='acc-step-card' style='padding:14px 16px;border-radius:10px;background:#171B27;border:1px solid #2C3242;'>"
        f"<div style='display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;'>"
        f"<div style='display:flex;align-items:center;gap:10px;'>{ic_predict}<span style='font-size:14.5px;font-weight:800;color:#FFFFFF;'>3. PREDICT AGENT</span></div>"
        f"{_step_badge_html(predict.status if predict else 'pending', pred_lat)}</div>"
        f"<div style='font-size:12px;color:#8D90A0;margin-top:6px;padding-left:42px;'>Task: ML churn probability inference via fitted XGBoost pipeline.</div>"
        f"<div style='font-family:\"JetBrains Mono\",monospace;font-size:12px;color:#FECACA;margin-top:3px;padding-left:42px;'>{escape(pred_desc)}</div></div>",

        f"<div class='acc-step-card' style='padding:14px 16px;border-radius:10px;background:#171B27;border:1px solid #2C3242;'>"
        f"<div style='display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;'>"
        f"<div style='display:flex;align-items:center;gap:10px;'>{ic_strategy}<span style='font-size:14.5px;font-weight:800;color:#FFFFFF;'>4. STRATEGY AGENT</span></div>"
        f"{_step_badge_html(strategy.status if strategy else 'pending', strat_lat)}</div>"
        f"<div style='font-size:12px;color:#8D90A0;margin-top:6px;padding-left:42px;'>Task: Multi-Criteria Intervention Analysis (MCIA) candidate ranking.</div>"
        f"<div style='font-size:13px;color:#DEE2F2;margin-top:3px;padding-left:42px;'>Result: {escape(strat_desc)}</div></div>",

        f"<div class='acc-step-card' style='padding:14px 16px;border-radius:10px;background:{app_bg};border:{app_border};'>"
        f"<div style='display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;'>"
        f"<div style='display:flex;align-items:center;gap:10px;'>{ic_approval}<span style='font-size:14.5px;font-weight:800;color:#FDE68A;'>5. HUMAN APPROVAL INTERRUPT</span></div>"
        f"{app_badge}</div>"
        f"<div style='font-size:13px;color:#DEE2F2;margin-top:6px;padding-left:42px;'>{escape(app_desc)}</div></div>",

        f"<div class='acc-step-card' style='padding:14px 16px;border-radius:10px;background:#171B27;border:1px solid #2C3242;'>"
        f"<div style='display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;'>"
        f"<div style='display:flex;align-items:center;gap:10px;'>{ic_execute}<span style='font-size:14.5px;font-weight:800;color:#FFFFFF;'>6. EXECUTE AGENT</span></div>"
        f"{_step_badge_html(execute.status if execute else 'queued', exec_lat)}</div>"
        f"<div style='font-size:12px;color:#8D90A0;margin-top:6px;padding-left:42px;'>Task: Idempotent simulated action dispatch and audit logging.</div>"
        f"<div style='font-size:13px;color:#C3C6D7;margin-top:3px;padding-left:42px;'>Status: {escape(exec_desc)}</div></div>",
    ]
    st.markdown(f"<div style='display:flex;flex-direction:column;gap:10px;'>{''.join(cards)}</div>", unsafe_allow_html=True)


def render_agent_control_center_page(*, include_sidebar: bool = True) -> None:
    _load_theme_css()
    session.init_session_defaults()

    if not session.is_authenticated():
        st.warning("Authentication required. Please sign in to access Agent Control Center.")
        st.stop()

    if include_sidebar:
        render_sidebar()

    token = session.get_access_token()
    controller = AgentController(AgentService(APIClient(token=token)))
    roles = session.get_current_roles()
    can_trigger = (not roles) or bool(roles & {"ANALYST", "APPROVER", "OWNER", "ADMIN"})
    can_edit_llm = (not roles) or bool(roles & {"OWNER", "ADMIN"})

    selected_run_id = st.session_state.get("acc_selected_run_id")
    with st.spinner("Loading LangGraph swarm telemetry and checkpoint state..."):
        vm = controller.load_agent_view(selected_run_id=selected_run_id)

    if vm.unauthorized:
        st.warning("Your session has expired. Please sign in again.")
        session.clear_auth_session()
        st.rerun()

    render_header(
        breadcrumb="Agent Control Center",
        api_healthy=vm.health_ok,
        pending_notifications=vm.pending_notifications,
    )

    if vm.error_message:
        if render_error_banner(vm.error_message, retry_key="acc_retry_banner"):
            st.rerun()

    # --- Page Header & Swarm Controls ---
    hdr_left, hdr_right = st.columns([1.85, 1.65])
    with hdr_left:
        st.markdown(
            """
            <div>
                <div style="font-size:11px;font-weight:700;letter-spacing:0.8px;color:#22D3EE;text-transform:uppercase;">AUTONOMOUS MULTI-AGENT ORCHESTRATION</div>
                <h1 style="margin:2px 0 4px 0;font-size:24px;font-weight:600;color:#DEE2F2;">Agent Control Center — LangGraph Swarm Telemetry</h1>
                <p style="margin:0;font-size:13px;color:#C3C6D7;">Live topological state graph, inter-agent execution logs, LLM gateway status, and checkpointed human-in-the-loop interrupts.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with hdr_right:
        st.markdown("<div style='height:14px;'></div>", unsafe_allow_html=True)
        b_rep, b_cfg, b_trg = st.columns(3)
        with b_rep:
            if st.button("↻ Refresh Telemetry", key="acc_refresh_btn", use_container_width=True):
                st.rerun()
        with b_cfg:
            if st.button("⚙ Configure LLM", key="acc_config_llm_btn", use_container_width=True):
                _open_llm_gateway_dialog(controller, vm.llm_gateway, can_edit_llm)
        with b_trg:
            if st.button("⚡ Trigger Swarm", key="acc_trigger_swarm_btn", type="primary", use_container_width=True):
                _open_trigger_swarm_dialog(controller, vm.customer_options, can_trigger)

    st.markdown("<div style='height:12px;'></div>", unsafe_allow_html=True)

    # --- 4 Top KPI Summary Cards ---
    def _acc_kpi(title: str, val: str, val_color: str, sub: str, icon_bg: str, icon_fg: str, svg: str) -> None:
        st.markdown(
            f"""
            <div class="acc-kpi-card" style="background:#1B1F2B;border:1px solid #2C3242;border-radius:12px;padding:20px;height:142px;display:flex;flex-direction:column;justify-content:space-between;">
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
        _acc_kpi(
            "WORKFLOW RUNS",
            f"{vm.total_runs} Runs",
            "#FFFFFF",
            f"{vm.paused_or_running_count} Paused/Active · {vm.completed_count} Completed",
            "#252A36",
            "#22D3EE",
            "<svg width='18' height='18' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2'><rect x='4' y='8' width='16' height='12' rx='2'/><path d='M12 8V4H8'/><path d='M2 14h2'/><path d='M20 14h2'/></svg>",
        )
    with k2:
        _acc_kpi(
            "END-TO-END LATENCY",
            format_duration_label(vm.avg_latency_ms),
            "#22D3EE",
            "Average run duration across completed flows",
            "#252A36",
            "#22D3EE",
            "<svg width='18' height='18' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2'><circle cx='12' cy='12' r='10'/><polyline points='12 6 12 12 16 14'/></svg>",
        )
    with k3:
        gw_val = "Enabled" if vm.llm_gateway.enabled_for_tenant else "Deterministic"
        gw_sub = f"Model: {vm.llm_gateway.model or 'None'} · Limit: {vm.llm_gateway.daily_call_limit}/day"
        _acc_kpi(
            "LLM GATEWAY",
            gw_val,
            "#D0BCFF",
            gw_sub,
            "rgba(125,76,231,0.28)",
            "#D0BCFF",
            "<svg width='18' height='18' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2'><path d='M12 2a7 7 0 0 1 7 7c0 2.38-1.19 4.47-3 5.74V17a2 2 0 0 1-2 2h-4a2 2 0 0 1-2-2v-2.26C6.19 13.47 5 11.38 5 9a7 7 0 0 1 7-7z'/></svg>",
        )
    with k4:
        _acc_kpi(
            "CHECKPOINT PERSISTENCE",
            "SqliteSaver",
            "#A7F3D0",
            f"{vm.paused_or_running_count} awaiting human resume",
            "rgba(6,78,59,0.35)",
            "#10B981",
            "<svg width='18' height='18' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2'><ellipse cx='12' cy='5' rx='9' ry='3'/><path d='M21 12c0 1.66-4 3-9 3s-9-1.34-9-3'/><path d='M3 5v14c0 1.66 4 3 9 3s9-1.34 9-3V5'/></svg>",
        )

    st.markdown("<div style='height:12px;'></div>", unsafe_allow_html=True)

    if not vm.runs or vm.selected_run is None:
        render_empty_state(
            "No LangGraph workflow runs recorded yet",
            "Click 'Trigger Swarm' above or run a 5-agent workflow from Customers or Causal Explorer to inspect live telemetry.",
        )
        return

    # --- Workflow Run Selector & Status Bar ---
    run_options = [
        (
            r.run_id,
            f"RUN-{r.run_id[:8]} · {r.customer_id or 'Unknown'} · {format_relative_time(r.created_at)} ({r.status})",
        )
        for r in vm.runs
    ]
    current_idx = next((i for i, opt in enumerate(run_options) if opt[0] == vm.selected_run.run_id), 0)

    sel_col, status_col, thread_col = st.columns([2.2, 1.3, 1.2])
    with sel_col:
        chosen = st.selectbox(
            "Select Active Workflow Run",
            run_options,
            index=current_idx,
            format_func=lambda opt: opt[1],
            label_visibility="collapsed",
            key="acc_run_selector",
        )
        if chosen[0] != vm.selected_run.run_id:
            st.session_state["acc_selected_run_id"] = chosen[0]
            st.rerun()

    with status_col:
        st.markdown(f"<div style='padding-top:4px;'>{_run_status_pill(vm.selected_run.status)}</div>", unsafe_allow_html=True)

    with thread_col:
        st.markdown(
            f"<div style='padding-top:8px;text-align:right;font-family:\"JetBrains Mono\",monospace;font-size:12px;color:#8D90A0;'>"
            f"Run ID: <strong style='color:#DEE2F2;'>{escape(vm.selected_run.run_id[:12])}</strong></div>",
            unsafe_allow_html=True,
        )

    st.markdown("<div style='height:8px;'></div>", unsafe_allow_html=True)

    # --- Two-Column Split Layout: Left 65% DAG Pipeline + Console | Right 35% Telemetry & Health ---
    left_col, right_col = st.columns([1.6, 1.0], gap="large")

    with left_col:
        with st.container(border=True):
            st.markdown(
                f"""
                <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;border-bottom:1px solid #2C3242;padding-bottom:10px;margin-bottom:12px;">
                    <div>
                        <div style="font-size:18px;font-weight:600;color:#DEE2F2;">LangGraph Multi-Agent Execution Pipeline (RUN-{escape(vm.selected_run.run_id[:8])})</div>
                        <div style="font-size:12px;color:#8D90A0;">StateGraph deterministic transitions with human-in-the-loop interrupt checkpointing</div>
                    </div>
                    <span style="display:inline-flex;align-items:center;gap:6px;padding:4px 10px;border-radius:9999px;background:rgba(6,78,59,0.3);border:1px solid rgba(16,185,129,0.4);font-size:11px;font-weight:600;color:#A7F3D0;">
                        Swarm Bus: Active
                    </span>
                </div>
                """,
                unsafe_allow_html=True,
            )
            _render_dag_pipeline(vm.selected_run, vm.llm_gateway)

        # Live Agent Console Terminal
        console_lines = controller.build_console_lines(vm.selected_run)
        console_text = "\n".join(console_lines)
        with st.container(border=True):
            st.markdown(
                """
                <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
                    <span style="font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:0.6px;color:#22D3EE;">Live Agent Console Terminal</span>
                    <span style="font-family:'JetBrains Mono',monospace;font-size:11px;color:#A7F3D0;">STDOUT · UTF-8</span>
                </div>
                """,
                unsafe_allow_html=True,
            )
            st.code(console_text, language="log")

    with right_col:
        # Card 1: LLM Gateway Telemetry & Privacy Vault
        provider_label = vm.llm_gateway.model or ("Configured" if vm.llm_gateway.provider_configured else "None (Deterministic)")
        fallback_label = "ACTIVE" if not vm.llm_gateway.available else "STANDBY"
        with st.container(border=True):
            st.markdown(
                f"""
                <div style="border-bottom:1px solid #2C3242;padding-bottom:10px;margin-bottom:12px;">
                    <div style="display:flex;justify-content:space-between;align-items:center;">
                        <span style="font-size:11px;font-weight:700;text-transform:uppercase;color:#D0BCFF;">PRIVACY VAULT</span>
                        <span style="padding:2px 8px;border-radius:9999px;background:rgba(6,78,59,0.4);color:#A7F3D0;border:1px solid rgba(16,185,129,0.4);font-size:10px;font-weight:700;">PII SCRUBBED</span>
                    </div>
                    <div style="font-size:18px;font-weight:600;color:#DEE2F2;margin-top:4px;">LLM Gateway Telemetry</div>
                </div>
                <div style="display:flex;flex-direction:column;gap:8px;font-size:13px;">
                    <div style="display:flex;justify-content:space-between;">
                        <span style="color:#8D90A0;">Provider / Model</span>
                        <span style="font-family:'JetBrains Mono',monospace;color:#DEE2F2;">{escape(provider_label)}</span>
                    </div>
                    <div style="display:flex;justify-content:space-between;">
                        <span style="color:#8D90A0;">Tenant Authorization</span>
                        <span style="font-family:'JetBrains Mono',monospace;color:#22D3EE;">{'Authorized' if vm.llm_gateway.enabled_for_tenant else 'Disabled'}</span>
                    </div>
                    <div style="display:flex;justify-content:space-between;">
                        <span style="color:#8D90A0;">Daily Call Limit</span>
                        <span style="font-family:'JetBrains Mono',monospace;color:#A7F3D0;">{vm.llm_gateway.daily_call_limit} calls/day</span>
                    </div>
                    <div style="display:flex;justify-content:space-between;align-items:center;">
                        <span style="color:#8D90A0;">Deterministic Fallback</span>
                        <span style="padding:2px 8px;border-radius:9999px;background:rgba(6,78,59,0.4);color:#A7F3D0;border:1px solid rgba(16,185,129,0.4);font-size:10px;font-weight:700;">{escape(fallback_label)}</span>
                    </div>
                </div>
                <p style="margin:12px 0 0 0;padding-top:10px;border-top:1px solid rgba(44,50,66,0.7);font-size:12px;color:#C3C6D7;">
                    Customer IDs and raw contact names are omitted from LLM prompt context.
                </p>
                """,
                unsafe_allow_html=True,
            )

        # Card 2: Agent Health & Latency Matrix
        matrix_rows_html = []
        for ag in vm.agents_status:
            step = _find_step(vm.selected_run, ag.name)
            lat = format_duration_label(compute_duration_ms(step.started_at, step.completed_at)) if step else "—"
            st_lbl = step.status.upper() if step else ("STANDBY" if ag.name == "Execute" else "READY")
            color = "#A7F3D0" if st_lbl == "COMPLETED" else ("#22D3EE" if st_lbl in ("STANDBY", "READY") else "#FDE68A")
            matrix_rows_html.append(
                f'<div class="acc-matrix-row" style="display:flex;justify-content:space-between;align-items:center;padding:8px 0;border-bottom:1px solid rgba(44,50,66,0.5);">'
                f'<span style="font-size:13px;color:#DEE2F2;">{escape(ag.name)} Agent <span style="font-size:11px;color:#8D90A0;">({escape(ag.mode)})</span></span>'
                f'<span style="font-family:\'JetBrains Mono\',monospace;font-size:12px;color:{color};">{escape(lat)} · {escape(st_lbl)}</span>'
                f"</div>"
            )
        with st.container(border=True):
            st.markdown(
                f"""
                <div>
                    <div style="font-size:11px;font-weight:700;text-transform:uppercase;color:#22D3EE;">5-AGENT SWARM</div>
                    <div style="font-size:18px;font-weight:600;color:#DEE2F2;margin:2px 0 8px 0;">Agent Health &amp; Latency Matrix</div>
                    {''.join(matrix_rows_html)}
                </div>
                """,
                unsafe_allow_html=True,
            )

        # Card 3: Persistent Checkpoint Controls
        with st.container(border=True):
            st.markdown(
                f"""
                <div>
                    <div style="font-size:11px;font-weight:700;text-transform:uppercase;color:#22D3EE;">STATE PERSISTENCE</div>
                    <div style="font-size:18px;font-weight:600;color:#DEE2F2;margin:2px 0 10px 0;">Persistent Checkpoint Controls</div>
                    <div style="display:flex;justify-content:space-between;font-size:13px;margin-bottom:6px;">
                        <span style="color:#8D90A0;">Checkpointer Engine</span>
                        <span style="font-family:'JetBrains Mono',monospace;color:#DEE2F2;">SqliteSaver</span>
                    </div>
                    <div style="display:flex;justify-content:space-between;font-size:13px;margin-bottom:12px;">
                        <span style="color:#8D90A0;">Thread State</span>
                        <span style="font-family:'JetBrains Mono',monospace;color:#FDE68A;">{escape(vm.selected_run.status)}</span>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            if st.button("⚡ Jump to Retention Actions →", key="acc_jump_retention_btn", type="primary", use_container_width=True):
                session.navigate_to("Retention Actions")
                st.rerun()

    # --- Footer Status Bar ---
    st.markdown(
        f"""
        <div class="acc-footer-bar" style="margin-top:14px;border:1px solid #2C3242;border-radius:8px;background:#1B1F2B;padding:10px 14px;display:flex;justify-content:space-between;flex-wrap:wrap;gap:8px;font-family:'JetBrains Mono',monospace;font-size:12px;color:#8D90A0;">
            <span>LangGraph State Graph · Run: {escape(vm.selected_run.run_id)} · SQLite Checkpointer Healthy · Fallback Ready.</span>
            <span style="color:#A7F3D0;">Zero-PII Gateway Active</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    render_agent_control_center_page(include_sidebar=True)
