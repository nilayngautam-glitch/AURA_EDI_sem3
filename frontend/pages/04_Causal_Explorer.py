"""AURA Causal Explorer & Observational Behavioral Interaction Graph (MVC View)."""
from html import escape
from pathlib import Path

import networkx as nx
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from frontend.components.header import render_header
from frontend.components.loading_states import render_empty_state, render_error_banner
from frontend.components.sidebar import render_sidebar
from frontend.controllers.causal_controller import CausalController
from frontend.models.causal_models import NodeMetrics
from frontend.services.api_client import APIClient
from frontend.services.causal_service import CausalService
from frontend.state import session
from frontend.utils.formatters import format_int


def _load_theme_css() -> None:
    css_path = Path(__file__).resolve().parents[1] / "assets" / "styles" / "theme.css"
    theme_css = css_path.read_text(encoding="utf-8") if css_path.exists() else ""

    causal_css = """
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

        /* 4. Elevated Card Surfaces (#1B1F2B) + Universal Card Hover Glow */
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

        /* 5. Hover Effects on KPI Cards, Event Cards, Metric Rows, Callouts & Footer */
        .cx-kpi-card {
            transition: transform 180ms cubic-bezier(0.2, 0, 0, 1), border-color 180ms ease, box-shadow 180ms ease !important;
        }
        .cx-kpi-card:hover {
            transform: translateY(-2px) !important;
            border-color: #22D3EE !important;
            box-shadow: 0 8px 22px rgba(34, 211, 238, 0.16) !important;
        }
        .cx-seq-card {
            transition: transform 160ms ease, border-color 160ms ease, background-color 160ms ease, box-shadow 160ms ease !important;
        }
        .cx-seq-card:hover {
            transform: translateY(-2px) !important;
            background-color: #1E2434 !important;
            box-shadow: 0 6px 16px rgba(0, 0, 0, 0.25) !important;
        }
        .cx-metric-row {
            transition: border-color 150ms ease, background-color 150ms ease, transform 150ms ease !important;
        }
        .cx-metric-row:hover {
            border-color: #22D3EE !important;
            background-color: #1E2434 !important;
            transform: translateX(2px) !important;
        }
        .cx-notice-box,
        .cx-footer-bar {
            transition: border-color 160ms ease, background-color 160ms ease !important;
        }
        .cx-notice-box:hover {
            border-color: #F59E0B !important;
        }
        .cx-footer-bar:hover {
            border-color: #3B82F6 !important;
            background-color: #1F2433 !important;
        }

        /* 6. Control Bar Dropdowns, Search & Action Buttons + Hover */
        .st-key-cx_customer_select div[data-baseweb="select"] * {
            color: #22D3EE !important;
        }
        .st-key-cx_customer_select div[data-baseweb="select"] > div,
        .st-key-cx_layout_select div[data-baseweb="select"] > div,
        .st-key-cx_horizon_select div[data-baseweb="select"] > div,
        .st-key-cx_rel_select div[data-baseweb="select"] > div,
        .st-key-cx_node_inspector_select div[data-baseweb="select"] > div {
            background-color: #171B27 !important;
            border: 1px solid #2C3242 !important;
            border-radius: 8px !important;
            min-height: 38px !important;
            color: #DEE2F2 !important;
            transition: border-color 150ms ease, box-shadow 150ms ease, background-color 150ms ease !important;
        }
        .st-key-cx_customer_select div[data-baseweb="select"] > div:hover,
        .st-key-cx_layout_select div[data-baseweb="select"] > div:hover,
        .st-key-cx_horizon_select div[data-baseweb="select"] > div:hover,
        .st-key-cx_rel_select div[data-baseweb="select"] > div:hover,
        .st-key-cx_node_inspector_select div[data-baseweb="select"] > div:hover {
            border-color: #22D3EE !important;
            background-color: #1C2130 !important;
            box-shadow: 0 0 0 2px rgba(34, 211, 238, 0.12) !important;
        }
        .st-key-cx_search_input input {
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
        .st-key-cx_search_input input:hover,
        .st-key-cx_search_input input:focus {
            border-color: #22D3EE !important;
            box-shadow: 0 0 0 2px rgba(34, 211, 238, 0.14) !important;
        }
        .st-key-cx_recompute_btn button,
        .st-key-cx_export_json_btn button {
            background-color: #171B27 !important;
            color: #DEE2F2 !important;
            border: 1px solid #2C3242 !important;
            border-radius: 8px !important;
            min-height: 38px !important;
            font-size: 13px !important;
            transition: all 150ms ease !important;
        }
        .st-key-cx_recompute_btn button:hover,
        .st-key-cx_export_json_btn button:hover:not(:disabled) {
            border-color: #22D3EE !important;
            color: #22D3EE !important;
            background-color: rgba(34, 211, 238, 0.08) !important;
            transform: translateY(-1px) !important;
        }
        .st-key-cx_export_graphml_btn button,
        .st-key-cx_run_strategy_workflow_btn button {
            background: linear-gradient(135deg, #2563EB 0%, #1D4ED8 100%) !important;
            color: #FFFFFF !important;
            border: 1px solid rgba(34, 211, 238, 0.45) !important;
            border-radius: 8px !important;
            min-height: 38px !important;
            font-size: 13.5px !important;
            transition: all 150ms ease !important;
        }
        .st-key-cx_export_graphml_btn button:hover:not(:disabled),
        .st-key-cx_run_strategy_workflow_btn button:hover {
            background: linear-gradient(135deg, #3B82F6 0%, #2563EB 100%) !important;
            box-shadow: 0 6px 20px rgba(37, 99, 235, 0.35) !important;
            transform: translateY(-1px) !important;
        }

        /* 7. Graph Zoom/Pan Toolbar Buttons & Expander Hover */
        .st-key-cx_zoom_in button,
        .st-key-cx_zoom_out button,
        .st-key-cx_zoom_reset button,
        .st-key-cx_drag_toggle button {
            background-color: #171B27 !important;
            border: 1px solid #2C3242 !important;
            color: #DEE2F2 !important;
            border-radius: 8px !important;
            min-height: 36px !important;
            font-size: 12px !important;
            padding: 3px 6px !important;
            white-space: nowrap !important;
            transition: all 150ms ease !important;
        }
        .st-key-cx_zoom_in button:hover,
        .st-key-cx_zoom_out button:hover,
        .st-key-cx_zoom_reset button:hover,
        .st-key-cx_drag_toggle button:hover {
            border-color: #22D3EE !important;
            color: #22D3EE !important;
            background-color: rgba(34, 211, 238, 0.12) !important;
            transform: translateY(-1px) !important;
        }
        [data-testid="stExpander"] details {
            background-color: #1B1F2B !important;
            border: 1px solid #2C3242 !important;
            border-radius: 12px !important;
            transition: border-color 160ms ease !important;
        }
        [data-testid="stExpander"] details:hover {
            border-color: #3B82F6 !important;
        }
    """
    st.markdown(f"<style>\n{theme_css}\n{causal_css}\n</style>", unsafe_allow_html=True)


def _format_customer_option(opt: dict) -> str:
    cid = opt.get("customer_id", "Unknown")
    seg = opt.get("segment") or "Unspecified"
    prob = opt.get("churn_probability")
    if prob is None and isinstance(opt.get("prediction"), dict):
        prob = opt["prediction"].get("churn_probability")
    risk = opt.get("risk_level")
    if not risk and isinstance(opt.get("prediction"), dict):
        risk = opt["prediction"].get("risk_level")
    prob_txt = f"{float(prob) * 100:.1f}%" if prob is not None else "Unscored"
    risk_txt = str(risk or "NOT_ANALYZED").replace("_", " ")
    return f"{cid} — {seg} · Risk: {prob_txt} ({risk_txt})"


def _build_plotly_graph(
    graph: nx.Graph,
    pos: dict[str, tuple[float, float]],
    metrics_map: dict[str, NodeMetrics],
    selected_node_id: str | None,
    *,
    zoom_level: float = 1.0,
    drag_mode: str = "pan",
) -> go.Figure | None:
    if graph.number_of_nodes() == 0 or not pos:
        return None

    has_event_x, has_event_y = [], []
    illustrates_x, illustrates_y = [], []
    for src, dst, attrs in graph.edges(data=True):
        if src not in pos or dst not in pos:
            continue
        x0, y0 = pos[src]
        x1, y1 = pos[dst]
        rel = attrs.get("relation", "")
        if rel == "illustrates":
            illustrates_x.extend([x0, x1, None])
            illustrates_y.extend([y0, y1, None])
        else:
            has_event_x.extend([x0, x1, None])
            has_event_y.extend([y0, y1, None])

    traces: list[go.Scatter] = []
    if has_event_x:
        traces.append(
            go.Scatter(
                x=has_event_x,
                y=has_event_y,
                mode="lines",
                line={"width": 1.3, "color": "rgba(59,130,246,0.45)"},
                hoverinfo="none",
                name="has_event",
            )
        )
    if illustrates_x:
        traces.append(
            go.Scatter(
                x=illustrates_x,
                y=illustrates_y,
                mode="lines",
                line={"width": 1.5, "color": "rgba(245,158,11,0.55)", "dash": "dot"},
                hoverinfo="none",
                name="illustrates",
            )
        )

    node_x, node_y, node_text, node_hover, node_colors, node_sizes, border_colors, border_widths = (
        [],
        [],
        [],
        [],
        [],
        [],
        [],
        [],
    )
    for nid, attrs in graph.nodes(data=True):
        if nid not in pos:
            continue
        x, y = pos[nid]
        node_x.append(x)
        node_y.append(y)
        kind = attrs.get("kind", "")
        nm = metrics_map.get(nid)
        label = nm.label if nm else nid
        node_text.append(label if kind != "event" else "")

        dc_txt = f"{nm.degree_centrality:.3f}" if nm else "0.000"
        bc_txt = f"{nm.betweenness_centrality:.3f}" if nm else "0.000"
        prov_txt = attrs.get("provenance") or "observational"
        node_hover.append(
            f"<b>{label}</b><br>ID: {nid}<br>Kind: {kind}<br>"
            f"Degree centrality: {dc_txt}<br>Betweenness: {bc_txt}<br>"
            f"Provenance: {prov_txt}"
        )

        if kind == "customer":
            node_colors.append("#22D3EE")
            node_sizes.append(28)
        elif kind == "indicator":
            node_colors.append("#F59E0B")
            node_sizes.append(22)
        else:
            node_colors.append("#8B5CF6")
            node_sizes.append(13)

        if nid == selected_node_id:
            border_colors.append("#22D3EE")
            border_widths.append(3.5)
        else:
            border_colors.append("#090E19")
            border_widths.append(1.5)

    traces.append(
        go.Scatter(
            x=node_x,
            y=node_y,
            mode="markers+text",
            text=node_text,
            textposition="top center",
            textfont={"size": 11, "color": "#DEE2F2", "family": "Inter"},
            hovertext=node_hover,
            hoverinfo="text",
            marker={
                "size": node_sizes,
                "color": node_colors,
                "line": {"color": border_colors, "width": border_widths},
            },
            name="Entities",
        )
    )

    xs = [p[0] for p in pos.values()]
    ys = [p[1] for p in pos.values()]
    cx = (min(xs) + max(xs)) / 2.0
    cy = (min(ys) + max(ys)) / 2.0
    half_x = max(0.35, (max(xs) - min(xs)) / 2.0 + 0.25) / max(0.4, zoom_level)
    half_y = max(0.35, (max(ys) - min(ys)) / 2.0 + 0.25) / max(0.4, zoom_level)

    fig = go.Figure(data=traces)
    fig.update_layout(
        paper_bgcolor="#090E19",
        plot_bgcolor="#090E19",
        height=420,
        margin={"l": 12, "r": 12, "t": 12, "b": 12},
        showlegend=False,
        dragmode=drag_mode,
        xaxis={
            "visible": True,
            "showticklabels": False,
            "showgrid": True,
            "gridcolor": "#1E2430",
            "zeroline": False,
            "range": [cx - half_x, cx + half_x],
        },
        yaxis={
            "visible": True,
            "showticklabels": False,
            "showgrid": True,
            "gridcolor": "#1E2430",
            "zeroline": False,
            "range": [cy - half_y, cy + half_y],
            "scaleanchor": "x",
            "scaleratio": 1,
        },
        hoverlabel={"bgcolor": "#1B1F2B", "bordercolor": "#22D3EE", "font": {"color": "#DEE2F2"}},
    )
    return fig


def render_causal_explorer_page(*, include_sidebar: bool = True) -> None:
    _load_theme_css()
    session.init_session_defaults()

    if not session.is_authenticated():
        st.warning("Authentication required. Please sign in to access Causal Explorer.")
        st.stop()

    if include_sidebar:
        render_sidebar()

    token = session.get_access_token()
    controller = CausalController(CausalService(APIClient(token=token)))
    roles = session.get_current_roles()

    st.session_state.setdefault("cx_layout", "Force-Directed Spring 2D")
    st.session_state.setdefault("cx_horizon", "All Simulated (30D)")
    st.session_state.setdefault("cx_relation_filter", "All Relations")
    st.session_state.setdefault("cx_search", "")
    st.session_state.setdefault("cx_zoom", 1.0)
    st.session_state.setdefault("cx_drag_mode", "pan")
    st.session_state.setdefault("cx_selected_node", None)

    preselected_cid = st.session_state.get("selected_customer_id")
    with st.spinner("Loading NetworkX observational graph & customer records..."):
        vm = controller.load_causal_view(selected_customer_id=preselected_cid, seed=42)

    if vm.unauthorized:
        st.warning("Your session has expired. Please sign in again.")
        session.clear_auth_session()
        st.rerun()

    render_header(
        breadcrumb="Causal Explorer",
        api_healthy=vm.health_ok,
        pending_notifications=vm.pending_notifications,
    )

    if vm.error_message:
        if render_error_banner(vm.error_message, retry_key="cx_retry_banner"):
            st.rerun()

    # --- Page Header & Observational Disclaimer ---
    st.markdown(
        """
        <div>
            <div style="font-size:11px;font-weight:700;letter-spacing:0.8px;color:#22D3EE;text-transform:uppercase;">BEHAVIORAL GRAPH INTELLIGENCE</div>
            <h1 style="margin:2px 0 4px 0;font-size:24px;font-weight:600;color:#DEE2F2;">Causal Explorer &amp; Behavioral Interaction Graph</h1>
            <p style="margin:0 0 12px 0;font-size:13px;color:#C3C6D7;">Dynamic NetworkX observational topology inspecting simulated customer events and aggregate feature indicators.</p>
        </div>
        <div class="cx-notice-box" style="border:1px solid rgba(245,158,11,0.45);background:rgba(120,53,15,0.22);border-radius:10px;padding:11px 14px;margin-bottom:14px;font-size:13px;color:#FDE68A;">
            <strong>Observational Graph Notice:</strong> Visualized edges and feature indicators represent simulated event sequences derived from aggregate snapshot features — <strong>not proven causal relationships</strong>. No causal effect is estimated by the backend.
        </div>
        """,
        unsafe_allow_html=True,
    )

    if not vm.customer_options or not vm.selected_customer_id:
        render_empty_state(
            "No customer records imported",
            "Import a dataset or the 12,000-row demo dataset from Dashboard or Customers to inspect customer graphs.",
        )
        return

    # --- Build Real Filtered NetworkX Graph & Compute Centrality ---
    filtered_graph, summary, metrics_map = controller.build_filtered_graph(
        vm.raw_graph,
        customer_detail=vm.customer_detail,
        horizon=st.session_state["cx_horizon"],
        relation_filter=st.session_state["cx_relation_filter"],
        search=st.session_state["cx_search"],
    )

    # --- 4 Top KPI Summary Cards (Strictly Calculated from Real NetworkX & API Data) ---
    pred = (vm.customer_detail or {}).get("prediction") or {}
    prob = pred.get("churn_probability")
    risk_lbl = str(pred.get("risk_level") or "NOT_ANALYZED").replace("_", " ")
    risk_value = f"{float(prob) * 100:.1f}% ({risk_lbl})" if prob is not None else "Not analyzed"

    def _cx_kpi(title: str, val: str, val_color: str, sub: str, icon_bg: str, icon_fg: str, svg: str, val_size: str = "30px") -> None:
        st.markdown(
            f"""
            <div class="cx-kpi-card" style="background:#1B1F2B;border:1px solid #2C3242;border-radius:12px;padding:20px;height:142px;display:flex;flex-direction:column;justify-content:space-between;">
                <div style="display:flex;align-items:flex-start;justify-content:space-between;gap:8px;">
                    <div style="min-width:0;">
                        <div style="font-size:12px;font-weight:700;letter-spacing:0.5px;text-transform:uppercase;color:#9CA3AF;white-space:nowrap;">{title}</div>
                        <div style="font-size:{val_size};font-weight:800;color:{val_color};font-variant-numeric:tabular-nums;margin-top:6px;line-height:1.2;word-break:break-word;">{val}</div>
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
        _cx_kpi(
            "GRAPH NODES",
            format_int(summary.node_count),
            "#FFFFFF",
            f"{summary.event_count} events · {summary.indicator_count} indicators",
            "#252A36",
            "#3B82F6",
            "<svg width='18' height='18' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2'><circle cx='12' cy='12' r='3'/><circle cx='19' cy='5' r='2'/><circle cx='5' cy='19' r='2'/><circle cx='5' cy='5' r='2'/><circle cx='19' cy='19' r='2'/><path d='m14.5 9.5 3-3'/><path d='m6.5 17.5 3-3'/><path d='m9.5 9.5-3-3'/><path d='m17.5 17.5-3-3'/></svg>",
        )
    with k2:
        _cx_kpi(
            "OBSERVATIONAL EDGES",
            format_int(summary.edge_count),
            "#D0BCFF",
            f"Density {summary.density:.3f} · Unweighted relations",
            "rgba(125,76,231,0.28)",
            "#D0BCFF",
            "<svg width='18' height='18' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2'><circle cx='18' cy='5' r='3'/><circle cx='6' cy='12' r='3'/><circle cx='18' cy='19' r='3'/><line x1='8.59' y1='13.51' x2='15.42' y2='17.49'/><line x1='15.41' y1='6.51' x2='8.59' y2='10.49'/></svg>",
        )
    with k3:
        hub_val = summary.top_indicator_label or "None"
        hub_sub = (
            f"Degree centrality: {summary.top_indicator_degree:.3f}"
            if summary.top_indicator_degree is not None
            else "No indicator hubs in filtered graph"
        )
        _cx_kpi(
            "TOP INDICATOR HUB",
            hub_val,
            "#FECACA" if summary.top_indicator_label else "#FFFFFF",
            hub_sub,
            "rgba(127,29,29,0.35)",
            "#EF4444",
            "<svg width='18' height='18' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2'><circle cx='12' cy='12' r='10'/><line x1='12' y1='8' x2='12' y2='12'/><line x1='12' y1='16' x2='12.01' y2='16'/></svg>",
            val_size="20px",
        )
    with k4:
        _cx_kpi(
            "STORED CHURN RISK",
            risk_value,
            "#A7F3D0" if (prob or 0) < 0.38 else "#FDE68A" if (prob or 0) < 0.70 else "#FECACA",
            "Graph Predictive Lift: Unavailable",
            "rgba(6,78,59,0.35)",
            "#10B981",
            "<svg width='18' height='18' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2'><polyline points='22 7 13.5 15.5 8.5 10.5 2 17'/><polyline points='16 7 22 7 22 13'/></svg>",
            val_size="24px",
        )

    st.markdown("<div style='height: 10px;'></div>", unsafe_allow_html=True)

    # --- Graph Control & Triage Bar ---
    option_ids = [c.get("customer_id") for c in vm.customer_options if c.get("customer_id")]
    option_map = {c["customer_id"]: c for c in vm.customer_options if c.get("customer_id")}
    cur_idx = option_ids.index(vm.selected_customer_id) if vm.selected_customer_id in option_ids else 0

    with st.container(border=True):
        c_cust, c_lay, c_hor, c_rel, c_recomp, c_exp = st.columns([2.2, 1.3, 1.15, 1.35, 1.0, 1.0])
        with c_cust:
            chosen_cid = st.selectbox(
                "Target Customer",
                option_ids,
                index=cur_idx,
                format_func=lambda cid: _format_customer_option(option_map[cid]),
                label_visibility="collapsed",
                key="cx_customer_select",
            )
            if chosen_cid != vm.selected_customer_id:
                st.session_state["selected_customer_id"] = chosen_cid
                st.session_state["cx_selected_node"] = None
                st.rerun()

        with c_lay:
            lay_opts = ["Force-Directed Spring 2D", "Radial Tree", "Hierarchical DAG"]
            lay_in = st.selectbox(
                "Layout",
                lay_opts,
                index=lay_opts.index(st.session_state["cx_layout"]) if st.session_state["cx_layout"] in lay_opts else 0,
                label_visibility="collapsed",
                key="cx_layout_select",
            )
            if lay_in != st.session_state["cx_layout"]:
                st.session_state["cx_layout"] = lay_in
                st.rerun()

        with c_hor:
            hor_opts = ["All Simulated (30D)", "Last 14 Days", "Last 7 Days"]
            hor_in = st.selectbox(
                "Horizon",
                hor_opts,
                index=hor_opts.index(st.session_state["cx_horizon"]) if st.session_state["cx_horizon"] in hor_opts else 0,
                label_visibility="collapsed",
                key="cx_horizon_select",
            )
            if hor_in != st.session_state["cx_horizon"]:
                st.session_state["cx_horizon"] = hor_in
                st.rerun()

        with c_rel:
            rel_opts = [
                "All Relations",
                "has_event (Customer → Events)",
                "illustrates (Events → Indicators)",
                "Hubs Only (Degree ≥ 2)",
            ]
            rel_in = st.selectbox(
                "Subgraph Filter",
                rel_opts,
                index=rel_opts.index(st.session_state["cx_relation_filter"]) if st.session_state["cx_relation_filter"] in rel_opts else 0,
                label_visibility="collapsed",
                key="cx_rel_select",
            )
            if rel_in != st.session_state["cx_relation_filter"]:
                st.session_state["cx_relation_filter"] = rel_in
                st.rerun()

        with c_recomp:
            if st.button("↻ Recompute", use_container_width=True, key="cx_recompute_btn"):
                st.rerun()

        with c_exp:
            st.download_button(
                "Export GraphML",
                data=controller.export_graphml(filtered_graph),
                file_name=f"aura_graph_{vm.selected_customer_id}.graphml",
                mime="application/xml",
                use_container_width=True,
                disabled=filtered_graph.number_of_nodes() == 0,
                key="cx_export_graphml_btn",
            )

        s_col, j_col = st.columns([3.5, 1.0])
        with s_col:
            search_in = st.text_input(
                "Filter graph nodes",
                value=st.session_state["cx_search"],
                placeholder="Filter graph entities, event types, or indicators...",
                label_visibility="collapsed",
                key="cx_search_input",
            )
            if search_in != st.session_state["cx_search"]:
                st.session_state["cx_search"] = search_in
                st.rerun()
        with j_col:
            st.download_button(
                "Export JSON",
                data=controller.export_graph_json(filtered_graph, summary),
                file_name=f"aura_graph_{vm.selected_customer_id}.json",
                mime="application/json",
                use_container_width=True,
                disabled=filtered_graph.number_of_nodes() == 0,
                key="cx_export_json_btn",
            )

    st.markdown("<div style='height: 10px;'></div>", unsafe_allow_html=True)

    # --- Two-Column Split Layout ---
    col_left, col_right = st.columns([1.62, 1.0], gap="medium")

    node_ids = list(metrics_map.keys())
    default_node = summary.top_indicator_node or (node_ids[0] if node_ids else None)
    if st.session_state["cx_selected_node"] not in metrics_map:
        st.session_state["cx_selected_node"] = default_node

    with col_left:
        # Graph Canvas Card
        with st.container(border=True):
            gh1, gh2 = st.columns([2.2, 1.0])
            with gh1:
                st.markdown(f"#### Behavioral Topology Network ({vm.selected_customer_id})")
                st.caption("Legend: cyan = customer · purple = simulated event · amber = aggregate-feature indicator")
            with gh2:
                st.markdown(
                    f"""
                    <div style="display:flex;justify-content:flex-end;padding-top:6px;">
                        <span style="display:inline-flex;align-items:center;gap:6px;padding:4px 10px;border-radius:9999px;background:rgba(6,78,59,0.35);border:1px solid rgba(16,185,129,0.45);font-size:11px;font-weight:600;color:#A7F3D0;">
                            <span style="width:7px;height:7px;border-radius:9999px;background:#10B981;display:inline-block;"></span>
                            NetworkX {escape(summary.networkx_version)} Connected
                        </span>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

            pos = controller.compute_layout(filtered_graph, st.session_state["cx_layout"])
            fig = _build_plotly_graph(
                filtered_graph,
                pos,
                metrics_map,
                st.session_state["cx_selected_node"],
                zoom_level=float(st.session_state["cx_zoom"]),
                drag_mode=str(st.session_state["cx_drag_mode"]),
            )
            if fig is None:
                render_empty_state(
                    "No graph nodes in current filter",
                    "This customer has no simulated events matching the selected filter, or features triggered 0 simulated events.",
                )
            else:
                st.plotly_chart(
                    fig,
                    use_container_width=True,
                    config={"scrollZoom": True, "displaylogo": False},
                    key="cx_plotly_graph",
                )

            # Interactive Zoom, Pan, Reset & Node Inspection Controls
            zc1, zc2, zc3, zc4, zc5 = st.columns([0.95, 1.0, 0.9, 1.1, 2.05], gap="small")
            with zc1:
                if st.button("＋ Zoom", use_container_width=True, key="cx_zoom_in"):
                    st.session_state["cx_zoom"] = min(2.4, float(st.session_state["cx_zoom"]) + 0.25)
                    st.rerun()
            with zc2:
                if st.button("－ Out", use_container_width=True, key="cx_zoom_out"):
                    st.session_state["cx_zoom"] = max(0.5, float(st.session_state["cx_zoom"]) - 0.25)
                    st.rerun()
            with zc3:
                if st.button("⟲ Reset", use_container_width=True, key="cx_zoom_reset"):
                    st.session_state["cx_zoom"] = 1.0
                    st.session_state["cx_drag_mode"] = "pan"
                    st.rerun()
            with zc4:
                next_mode = "zoom" if st.session_state["cx_drag_mode"] == "pan" else "pan"
                mode_lbl = f"Mode: {st.session_state['cx_drag_mode'].title()}"
                if st.button(mode_lbl, use_container_width=True, key="cx_drag_toggle"):
                    st.session_state["cx_drag_mode"] = next_mode
                    st.rerun()
            with zc5:
                if node_ids:
                    sel_idx = node_ids.index(st.session_state["cx_selected_node"]) if st.session_state["cx_selected_node"] in node_ids else 0
                    picked = st.selectbox(
                        "Inspect Node",
                        node_ids,
                        index=sel_idx,
                        format_func=lambda nid: f"{metrics_map[nid].label} ({metrics_map[nid].kind})",
                        label_visibility="collapsed",
                        key="cx_node_inspector_select",
                    )
                    if picked != st.session_state["cx_selected_node"]:
                        st.session_state["cx_selected_node"] = picked
                        st.rerun()

            if vm.raw_graph and vm.raw_graph.provenance:
                st.caption(vm.raw_graph.provenance)

        st.markdown("<div style='height: 10px;'></div>", unsafe_allow_html=True)

        # Chronological Simulated Event Progression Card
        with st.container(border=True):
            st.markdown(
                """
                <div>
                    <div style="font-size:11px;font-weight:700;letter-spacing:0.6px;color:#22D3EE;text-transform:uppercase;">SIMULATED 30-DAY TRAJECTORY</div>
                    <h4 style="margin:2px 0 8px 0;color:#DEE2F2;">Chronological Simulated Event Sequence</h4>
                </div>
                """,
                unsafe_allow_html=True,
            )
            if not vm.events:
                render_empty_state(
                    "No simulated events generated",
                    "This customer's aggregate features produced 0 simulated events.",
                )
            else:
                # Filter events by matching event nodes inside the filtered graph
                visible_event_ids = {
                    nid for nid, attrs in filtered_graph.nodes(data=True) if attrs.get("kind") == "event"
                }
                shown_events = [ev for ev in vm.events if ev.event_id in visible_event_ids]
                if not shown_events:
                    shown_events = vm.events

                preview_events = shown_events[-5:]
                cols = st.columns(len(preview_events))
                sev_color = {"high": "#EF4444", "medium": "#F59E0B", "low": "#10B981"}
                for col, ev in zip(cols, preview_events):
                    col_hex = sev_color.get(str(ev.severity or "").lower(), "#3B82F6")
                    with col:
                        st.markdown(
                            f"""
                            <div class="cx-seq-card" style="border:1px solid {col_hex};border-radius:10px;background:#171B27;padding:12px;height:100%;">
                                <div style="display:flex;align-items:center;gap:6px;">
                                    <span style="width:8px;height:8px;border-radius:9999px;background:{col_hex};display:inline-block;flex-shrink:0;"></span>
                                    <span style="font-family:'JetBrains Mono',monospace;font-size:11px;font-weight:700;color:{col_hex};">{escape(ev.timestamp[:10])}</span>
                                </div>
                                <div style="font-size:13px;font-weight:800;color:#FFFFFF;margin-top:6px;">{escape(ev.event_type)}</div>
                                <div style="font-family:'JetBrains Mono',monospace;font-size:10.5px;font-weight:600;color:#8D90A0;margin-top:4px;overflow-wrap:anywhere;">{escape(ev.indicator or '-')}</div>
                            </div>
                            """,
                            unsafe_allow_html=True,
                        )
                if vm.events_provenance:
                    st.caption(f"Showing latest {len(preview_events)} of {len(shown_events)} events · {vm.events_provenance}")

    # --- RIGHT COLUMN: Node Centrality Inspector & Counterfactual Status / Strategy Runner ---
    with col_right:
        with st.container(border=True):
            selected_nid = st.session_state.get("cx_selected_node")
            nm = metrics_map.get(selected_nid) if selected_nid else None

            if nm is None:
                st.markdown("#### Node & Centrality Inspector")
                render_empty_state("No node selected", "Select a node from the graph controls to inspect its NetworkX centrality.")
            else:
                kind_badge = f"{nm.kind.upper()} NODE"
                st.markdown(
                    f"""
                    <div style="border-bottom:1px solid #2C3242;padding-bottom:10px;margin-bottom:12px;">
                        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
                            <span style="font-size:11px;font-weight:800;color:#22D3EE;text-transform:uppercase;letter-spacing:0.5px;">{escape(kind_badge)}</span>
                            <span style="font-family:'JetBrains Mono',monospace;font-size:11px;font-weight:800;padding:2px 9px;border-radius:9999px;background:rgba(127,29,29,0.35);border:1px solid rgba(239,68,68,0.40);color:#FECACA;">DEGREE: {nm.degree}</span>
                        </div>
                        <div style="font-size:18px;font-weight:800;color:#FFFFFF;margin-top:4px;">{escape(nm.label)}</div>
                    </div>
                    <div style="display:flex;flex-direction:column;gap:8px;margin-bottom:12px;">
                        <div class="cx-metric-row" style="background:#171B27;border:1px solid #2C3242;border-radius:8px;padding:9px 12px;display:flex;justify-content:space-between;align-items:center;">
                            <span style="font-size:12.5px;color:#9CA3AF;">Degree Centrality</span>
                            <span style="font-family:'JetBrains Mono',monospace;font-size:12.5px;font-weight:800;color:#FFFFFF;">{nm.degree_centrality:.4f}</span>
                        </div>
                        <div class="cx-metric-row" style="background:#171B27;border:1px solid #2C3242;border-radius:8px;padding:9px 12px;display:flex;justify-content:space-between;align-items:center;">
                            <span style="font-size:12.5px;color:#9CA3AF;">Betweenness Centrality</span>
                            <span style="font-family:'JetBrains Mono',monospace;font-size:12.5px;font-weight:800;color:#FFFFFF;">{nm.betweenness_centrality:.4f}</span>
                        </div>
                        <div class="cx-metric-row" style="background:#171B27;border:1px solid #2C3242;border-radius:8px;padding:9px 12px;display:flex;justify-content:space-between;align-items:center;">
                            <span style="font-size:12.5px;color:#9CA3AF;">Direct Churn Risk Shift</span>
                            <span style="font-family:'JetBrains Mono',monospace;font-size:12px;font-weight:700;color:#FDE68A;">Unavailable (no causal model)</span>
                        </div>
                        <div class="cx-metric-row" style="background:#171B27;border:1px solid #2C3242;border-radius:8px;padding:9px 12px;display:flex;justify-content:space-between;align-items:center;">
                            <span style="font-size:12.5px;color:#9CA3AF;">Provenance</span>
                            <span style="font-size:12px;font-weight:700;color:#22D3EE;">{escape(nm.provenance or 'Observational')}</span>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

                if nm.indicator_feature is not None and nm.feature_value is not None:
                    st.markdown(
                        f"<div style='font-size:12.5px;color:#C3C6D7;margin-bottom:4px;'>Stored Feature Value: <code style='color:#22D3EE;'>{escape(str(nm.indicator_feature))} = {escape(str(nm.feature_value))}</code></div>",
                        unsafe_allow_html=True,
                    )
                if nm.timestamp:
                    st.markdown(
                        f"<div style='font-size:12.5px;color:#C3C6D7;margin-bottom:4px;'>Simulated Event Timestamp: <code style='color:#22D3EE;'>{escape(str(nm.timestamp))}</code></div>",
                        unsafe_allow_html=True,
                    )
                if nm.neighbors:
                    st.caption(f"Connected neighbors ({len(nm.neighbors)}): " + ", ".join(nm.neighbors[:8]))

        st.markdown("<div style='height: 10px;'></div>", unsafe_allow_html=True)

        # Card 2: Counterfactual What-If Status + Real Strategy Workflow
        with st.container(border=True):
            st.markdown(
                """
                <div>
                    <div style="font-size:11px;font-weight:800;letter-spacing:0.6px;color:#D0BCFF;text-transform:uppercase;">STRATEGY &amp; WHAT-IF STATUS</div>
                    <h4 style="margin:2px 0 8px 0;color:#FFFFFF;">Counterfactual What-If &amp; Strategy Actions</h4>
                </div>
                <div style="background:#171B27;border:1px solid #2C3242;border-radius:8px;padding:12px;font-size:12.5px;font-weight:600;color:#9CA3AF;line-height:1.45;margin-bottom:12px;">
                    <strong style="color:#D0BCFF;">Counterfactual What-If Projection Unavailable</strong> — <code style="color:#22D3EE;">POST /api/predictions</code> requires features to match the stored customer record (422 on modified features), and the backend computes no counterfactual risk reduction.
                </div>
                """,
                unsafe_allow_html=True,
            )

            if vm.actions:
                st.markdown("**Ranked Retention Utility (`GET /api/actions`)**")
                act_rows = [
                    {
                        "Action": a.get("name"),
                        "MCIA Utility": round(float(a.get("mcia_score", 0.0)), 3),
                        "Approval": "Required" if a.get("approval_required") else "Optional",
                    }
                    for a in vm.actions[:4]
                ]
                st.dataframe(pd.DataFrame(act_rows), use_container_width=True, hide_index=True)
                st.caption("MCIA scores measure relative decision utility, not retention probability.")

            can_analyze = (not roles) or bool(roles & {"ANALYST", "APPROVER", "OWNER", "ADMIN"})
            if can_analyze:
                if st.button(
                    f"⚡ Run 5-Agent Strategy Workflow ({vm.selected_customer_id})",
                    type="primary",
                    use_container_width=True,
                    key="cx_run_strategy_workflow_btn",
                ):
                    with st.spinner(f"Executing 5-agent LangGraph workflow for {vm.selected_customer_id}..."):
                        ok, msg, res = controller.trigger_five_agent_analysis(vm.selected_customer_id)
                    if ok:
                        st.success(msg)
                    else:
                        st.error(msg)
            else:
                st.caption("Running the 5-agent workflow requires ANALYST, APPROVER, OWNER, or ADMIN role.")

    # --- Expandable Raw Graph Data Tables ---
    st.markdown("<div style='height: 12px;'></div>", unsafe_allow_html=True)
    with st.expander("Raw Observational Graph Tables (Event Sequence & Relationships)", expanded=False):
        t_left, t_right = st.columns(2)
        with t_left:
            st.markdown("#### Event Nodes")
            ev_nodes = [
                {
                    "Event ID": nid,
                    "Event Type": attrs.get("event_type"),
                    "Timestamp": attrs.get("timestamp"),
                    "Provenance": attrs.get("provenance"),
                }
                for nid, attrs in filtered_graph.nodes(data=True)
                if attrs.get("kind") == "event"
            ]
            if ev_nodes:
                st.dataframe(pd.DataFrame(ev_nodes), use_container_width=True, hide_index=True)
            else:
                st.info("No event nodes.")
        with t_right:
            st.markdown("#### Observational Relationships")
            edge_rows = [
                {"Source": a, "Target": b, "Relation": d.get("relation", "")}
                for a, b, d in filtered_graph.edges(data=True)
            ]
            if edge_rows:
                st.dataframe(pd.DataFrame(edge_rows), use_container_width=True, hide_index=True)
            else:
                st.info("No graph edges.")

    # --- Footer Bar ---
    st.markdown(
        f"""
        <div class="cx-footer-bar" style="margin-top:14px;border:1px solid #2C3242;border-radius:8px;background:#1B1F2B;padding:10px 14px;display:flex;justify-content:space-between;flex-wrap:wrap;gap:8px;font-family:'JetBrains Mono',monospace;font-size:12px;color:#8D90A0;">
            <span>Graph topology computed via NetworkX v{escape(summary.networkx_version)} · {summary.node_count} nodes · {summary.edge_count} edges</span>
            <span style="color:#A7F3D0;">Observational sandbox · No causal effect estimated</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    render_causal_explorer_page(include_sidebar=True)
