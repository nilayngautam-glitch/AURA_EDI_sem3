"""Single reusable sidebar and top-navbar component for AURA screens 01-09."""
from html import escape
from typing import Callable
import streamlit as st

from frontend.config.navigation import NAV_ITEMS
from frontend.services.api_client import APIClient
from frontend.state import session, state_keys
from frontend.utils.exceptions import APIClientError


# Maps legacy / sub-page route names to their canonical sidebar item label
SIDEBAR_ALIASES: dict[str, str] = {
    "Overview": "Dashboard",
    "History & activity": "Churn History",
    "Causal explorer": "Causal Explorer",
    "Retention center": "Retention Actions",
    "Customer profile": "Agent Control Center",
    "Datasets": "Federated Learning",
    "Model report": "Reports",
}


def _svg_uri(svg: str) -> str:
    encoded = (
        svg.replace("%", "%25")
        .replace("#", "%23")
        .replace("<", "%3C")
        .replace(">", "%3E")
        .replace('"', "'")
    )
    return f'url("data:image/svg+xml,{encoded}")'


def _inject_sidebar_css(collapsed: bool, active_idx: int) -> None:
    width_px = "76px" if collapsed else "256px"

    # 9 crisp Material-style SVG icons matching dashboard page 1.html
    nav_icons = [
        # 1. Dashboard (solid filled cyan grid matching target image)
        _svg_uri("<svg xmlns='http://www.w3.org/2000/svg' width='18' height='18' viewBox='0 0 24 24' fill='#22D3EE'><rect x='3' y='3' width='8' height='10' rx='1.5'/><rect x='13' y='3' width='8' height='6' rx='1.5'/><rect x='13' y='11' width='8' height='10' rx='1.5'/><rect x='3' y='15' width='8' height='6' rx='1.5'/></svg>"),
        # 2. Customers
        _svg_uri("<svg xmlns='http://www.w3.org/2000/svg' width='18' height='18' viewBox='0 0 24 24' fill='none' stroke='#C3C6D7' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'><path d='M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2'/><circle cx='9' cy='7' r='4'/><path d='M22 21v-2a4 4 0 0 0-3-3.87'/><path d='M16 3.13a4 4 0 0 1 0 7.75'/></svg>"),
        # 3. Churn History
        _svg_uri("<svg xmlns='http://www.w3.org/2000/svg' width='18' height='18' viewBox='0 0 24 24' fill='none' stroke='#C3C6D7' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'><path d='M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8'/><path d='M3 3v5h5'/><path d='M12 7v5l4 2'/></svg>"),
        # 4. Causal Explorer
        _svg_uri("<svg xmlns='http://www.w3.org/2000/svg' width='18' height='18' viewBox='0 0 24 24' fill='none' stroke='#C3C6D7' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'><rect x='16' y='16' width='6' height='6' rx='1'/><rect x='2' y='16' width='6' height='6' rx='1'/><rect x='9' y='2' width='6' height='6' rx='1'/><path d='M5 16v-3a1 1 0 0 1 1-1h12a1 1 0 0 1 1 1v3'/><path d='M12 12V8'/></svg>"),
        # 5. Retention Actions
        _svg_uri("<svg xmlns='http://www.w3.org/2000/svg' width='18' height='18' viewBox='0 0 24 24' fill='none' stroke='#C3C6D7' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'><polygon points='13 2 3 14 12 14 11 22 21 10 12 10 13 2'/></svg>"),
        # 6. Agent Control Center (purple #D0BCFF matching dashboard page 1.html)
        _svg_uri("<svg xmlns='http://www.w3.org/2000/svg' width='18' height='18' viewBox='0 0 24 24' fill='none' stroke='#D0BCFF' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'><path d='M12 8V4H8'/><rect x='4' y='8' width='16' height='12' rx='2'/><path d='M2 14h2'/><path d='M20 14h2'/><path d='M15 13v2'/><path d='M9 13v2'/></svg>"),
        # 7. Federated Learning
        _svg_uri("<svg xmlns='http://www.w3.org/2000/svg' width='18' height='18' viewBox='0 0 24 24' fill='none' stroke='#C3C6D7' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'><circle cx='12' cy='12' r='3'/><circle cx='19' cy='5' r='2'/><circle cx='5' cy='19' r='2'/><circle cx='5' cy='5' r='2'/><circle cx='19' cy='19' r='2'/><path d='m14.5 9.5 3-3'/><path d='m6.5 17.5 3-3'/><path d='m9.5 9.5-3-3'/><path d='m17.5 17.5-3-3'/></svg>"),
        # 8. Reports
        _svg_uri("<svg xmlns='http://www.w3.org/2000/svg' width='18' height='18' viewBox='0 0 24 24' fill='none' stroke='#C3C6D7' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'><rect x='3' y='3' width='18' height='18' rx='2'/><path d='M8 17v-5'/><path d='M12 17V7'/><path d='M16 17v-3'/></svg>"),
        # 9. Settings
        _svg_uri("<svg xmlns='http://www.w3.org/2000/svg' width='18' height='18' viewBox='0 0 24 24' fill='none' stroke='#C3C6D7' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'><circle cx='12' cy='12' r='3'/><path d='M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z'/></svg>"),
    ]

    logout_icon = _svg_uri(
        "<svg xmlns='http://www.w3.org/2000/svg' width='16' height='16' viewBox='0 0 24 24' "
        "fill='none' stroke='#F87171' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'>"
        "<path d='M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4'/><polyline points='16 17 21 12 16 7'/>"
        "<line x1='21' y1='12' x2='9' y2='12'/></svg>"
    )

    dock_icon = _svg_uri(
        "<svg xmlns='http://www.w3.org/2000/svg' width='17' height='17' viewBox='0 0 24 24' "
        "fill='none' stroke='#8D90A0' stroke-width='1.9' stroke-linecap='round' stroke-linejoin='round'>"
        "<rect x='3' y='3' width='18' height='18' rx='2'/><line x1='15' y1='3' x2='15' y2='21'/></svg>"
    )

    nav_button_rules = "\n".join(
        f"""
        [data-testid="stSidebar"] .st-key-sidebar_nav_{idx} button,
        [data-testid="stSidebar"] .st-key-sidebar_nav_{idx} button[kind="secondary"] {{
            width: 100% !important;
            display: flex !important;
            justify-content: {"center" if collapsed else "flex-start"} !important;
            align-items: center !important;
            padding: {"10px 0" if collapsed else "9px 14px"} !important;
            border-radius: 8px !important;
            min-height: 40px !important;
            background: {"linear-gradient(90deg, rgba(37, 99, 235, 0.24) 0%, rgba(34, 211, 238, 0.08) 100%)" if idx == active_idx else "transparent"} !important;
            background-color: {"rgba(37, 99, 235, 0.22)" if idx == active_idx else "transparent"} !important;
            border: none !important;
            border-left: 3px solid {"#22D3EE" if idx == active_idx else "transparent"} !important;
            box-shadow: {"inset 0 0 0 1px rgba(59, 130, 246, 0.35)" if idx == active_idx else "none"} !important;
            transition: all 180ms cubic-bezier(0.2, 0, 0, 1) !important;
        }}
        [data-testid="stSidebar"] .st-key-sidebar_nav_{idx} button > div,
        [data-testid="stSidebar"] .st-key-sidebar_nav_{idx} button [data-testid="stMarkdownContainer"] {{
            width: 100% !important;
            display: flex !important;
            justify-content: {"center" if collapsed else "flex-start"} !important;
        }}
        [data-testid="stSidebar"] .st-key-sidebar_nav_{idx} button [data-testid="stMarkdownContainer"] p {{
            display: flex !important;
            align-items: center !important;
            justify-content: {"center" if collapsed else "flex-start"} !important;
            white-space: nowrap !important;
            font-size: {"0px" if collapsed else "14.5px"} !important;
            font-weight: {"700" if idx == active_idx else "600"} !important;
            color: {"#E0F2FE" if idx == active_idx else "#A8B0C4"} !important;
            margin: 0 !important;
            transition: color 160ms ease, transform 160ms ease !important;
        }}
        [data-testid="stSidebar"] .st-key-sidebar_nav_{idx} button [data-testid="stMarkdownContainer"] p::before {{
            content: "" !important;
            display: inline-block !important;
            width: 18px !important;
            height: 18px !important;
            min-width: 18px !important;
            margin-right: {"0px" if collapsed else "12px"} !important;
            background-image: {uri} !important;
            background-size: 18px 18px !important;
            background-repeat: no-repeat !important;
            background-position: center !important;
            transition: transform 180ms ease !important;
        }}
        [data-testid="stSidebar"] .st-key-sidebar_nav_{idx} button:hover {{
            background: {"linear-gradient(90deg, rgba(37, 99, 235, 0.30) 0%, rgba(34, 211, 238, 0.12) 100%)" if idx == active_idx else "rgba(34, 211, 238, 0.07)"} !important;
            border-left-color: #22D3EE !important;
            transform: {"none" if collapsed else "translateX(3px)"} !important;
        }}
        [data-testid="stSidebar"] .st-key-sidebar_nav_{idx} button:hover [data-testid="stMarkdownContainer"] p {{
            color: #FFFFFF !important;
        }}
        [data-testid="stSidebar"] .st-key-sidebar_nav_{idx} button:hover [data-testid="stMarkdownContainer"] p::before {{
            transform: scale(1.08) !important;
        }}
        [data-testid="stSidebar"] .st-key-sidebar_nav_{idx} button:active {{
            transform: scale(0.98) !important;
        }}
        """
        for idx, uri in enumerate(nav_icons)
    )

    st.markdown(
        f"""
        <style>
        [data-testid="stSidebarNav"],
        [data-testid="stSidebarHeader"],
        [data-testid="stSidebarCollapseButton"],
        [data-testid="collapsedControl"],
        header[data-testid="stHeader"],
        [data-testid="stToolbar"],
        [data-testid="stDecoration"],
        .stDeployButton,
        #MainMenu {{
            display: none !important;
        }}

        /* Push main content right so fixed sidebar never overlaps dashboard cards */
        [data-testid="stAppViewContainer"] {{
            margin-left: {width_px} !important;
            width: calc(100% - {width_px}) !important;
            transition: margin-left 180ms ease, width 180ms ease !important;
        }}

        /* Fixed full-height sidebar with NO scrollbar */
        [data-testid="stSidebar"] {{
            position: fixed !important;
            top: 0 !important;
            left: 0 !important;
            bottom: 0 !important;
            height: 100vh !important;
            overflow: hidden !important;
            background-color: #090E19 !important;
            border-right: 1px solid #2C3242 !important;
            min-width: {width_px} !important;
            max-width: {width_px} !important;
            width: {width_px} !important;
        }}

        [data-testid="stSidebar"] > div:first-child,
        [data-testid="stSidebarContent"],
        [data-testid="stSidebarUserContent"] {{
            height: 100vh !important;
            overflow: hidden !important;
            padding-top: 0.65rem !important;
            padding-bottom: 0.75rem !important;
            padding-left: 0.75rem !important;
            padding-right: 0.75rem !important;
            display: flex !important;
            flex-direction: column !important;
        }}

        [data-testid="stSidebarUserContent"] > div {{
            height: 100% !important;
            display: flex !important;
            flex-direction: column !important;
        }}

        {nav_button_rules}

        /* Collapse button with dock icon matching image_917b25.png */
        .st-key-sidebar_collapse_btn button {{
            background: transparent !important;
            border: 1px solid transparent !important;
            padding: 4px !important;
            min-height: 32px !important;
            border-radius: 6px !important;
            transition: background-color 150ms ease, border-color 150ms ease !important;
        }}
        .st-key-sidebar_collapse_btn button [data-testid="stMarkdownContainer"] p::before {{
            content: "" !important;
            display: inline-block !important;
            width: 17px !important;
            height: 17px !important;
            vertical-align: -3px !important;
            background-image: {dock_icon} !important;
            background-size: 17px 17px !important;
            background-repeat: no-repeat !important;
        }}
        .st-key-sidebar_collapse_btn button:hover {{
            background: #1B1F2B !important;
            border-color: #2C3242 !important;
        }}
        .st-key-sidebar_collapse_btn button [data-testid="stMarkdownContainer"] p {{
            font-size: 0px !important;
            line-height: 0px !important;
            margin: 0 !important;
        }}

        /* Pin Logout to bottom + vector icon + hover/toggle effect */
        .st-key-sidebar_logout_btn {{
            margin-top: auto !important;
            padding-top: 10px !important;
        }}
        .st-key-sidebar_logout_btn button {{
            background-color: #141925 !important;
            color: #DEE2F2 !important;
            border: 1px solid #2C3242 !important;
            border-radius: 8px !important;
            font-weight: 700 !important;
            font-size: 13.5px !important;
            min-height: 38px !important;
            transition: transform 160ms ease, background-color 180ms ease, border-color 180ms ease, box-shadow 180ms ease, color 180ms ease !important;
        }}
        .st-key-sidebar_logout_btn button [data-testid="stMarkdownContainer"] p::before {{
            content: "" !important;
            display: inline-block !important;
            width: 16px !important;
            height: 16px !important;
            margin-right: {"0px" if collapsed else "8px"} !important;
            vertical-align: -3px !important;
            background-image: {logout_icon} !important;
            background-size: 16px 16px !important;
            background-repeat: no-repeat !important;
        }}
        .st-key-sidebar_logout_btn button:hover {{
            transform: translateY(-1px) !important;
            border-color: rgba(239, 68, 68, 0.70) !important;
            color: #FECACA !important;
            background-color: rgba(127, 29, 29, 0.32) !important;
            box-shadow: 0 6px 18px rgba(239, 68, 68, 0.22) !important;
        }}
        .st-key-sidebar_logout_btn button:active {{
            transform: scale(0.98) !important;
            background-color: rgba(127, 29, 29, 0.50) !important;
        }}

        /* --- Shared Top Navbar & Main Spacing for Pages 01-09 --- */
        [data-testid="stElementContainer"]:has(style:only-child),
        [data-testid="stElementContainer"]:has([data-testid="stMarkdownContainer"] > style:only-child),
        [data-testid="stElementContainer"]:empty {{
            display: none !important;
            margin: 0 !important;
            padding: 0 !important;
            height: 0 !important;
        }}
        [data-testid="stMainBlockContainer"],
        .block-container {{
            padding-top: 0.45rem !important;
            margin-top: 0px !important;
        }}
        .st-key-aura_top_header {{
            border-bottom: 1px solid #262E3F !important;
            padding-top: 2px !important;
            padding-bottom: 12px !important;
            margin-bottom: 14px !important;
        }}
        [class*="st-key-header_customer_search_"] div[data-baseweb="input"] > div {{
            background-color: #141925 !important;
            border: 1px solid #262E3F !important;
            border-radius: 10px !important;
            min-height: 40px !important;
            transition: border-color 160ms ease-out, box-shadow 160ms ease-out !important;
        }}
        [class*="st-key-header_customer_search_"] div[data-baseweb="input"] > div:hover,
        [class*="st-key-header_customer_search_"] div[data-baseweb="input"] > div:focus-within {{
            border-color: #3B82F6 !important;
            box-shadow: 0 0 0 2px rgba(59, 130, 246, 0.14) !important;
        }}
        [class*="st-key-header_customer_search_"] div[data-baseweb="input"] input {{
            background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='15' height='15' viewBox='0 0 24 24' fill='none' stroke='%238D90A0' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Ccircle cx='11' cy='11' r='8'/%3E%3Cline x1='21' y1='21' x2='16.65' y2='16.65'/%3E%3C/svg%3E") !important;
            background-repeat: no-repeat !important;
            background-position: 13px center !important;
            background-size: 15px 15px !important;
            padding-left: 38px !important;
            font-size: 13.5px !important;
            color: #DEE2F2 !important;
        }}
        [class*="st-key-header_notif_btn_"] div.stButton {{
            display: flex !important;
            justify-content: flex-end !important;
        }}
        [class*="st-key-header_notif_btn_"] div.stButton > button {{
            position: relative !important;
            background-color: #141925 !important;
            border: 1px solid #262E3F !important;
            border-radius: 10px !important;
            min-height: 40px !important;
            height: 40px !important;
            width: 42px !important;
            min-width: 42px !important;
            padding: 0 !important;
            background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='17' height='17' viewBox='0 0 24 24' fill='none' stroke='%23DEE2F2' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9'/%3E%3Cpath d='M13.73 21a2 2 0 0 1-3.46 0'/%3E%3C/svg%3E") !important;
            background-repeat: no-repeat !important;
            background-position: center center !important;
            background-size: 17px 17px !important;
            overflow: visible !important;
            transition: border-color 160ms ease-out, background-color 160ms ease-out, transform 160ms ease-out !important;
        }}
        [class*="st-key-header_notif_btn_"] div.stButton > button:hover {{
            border-color: #3B82F6 !important;
            background-color: #1B2130 !important;
            transform: translateY(-1px) !important;
        }}
        [class*="st-key-header_notif_btn_active_"] div.stButton > button [data-testid="stMarkdownContainer"] p {{
            position: absolute !important;
            top: -6px !important;
            right: -6px !important;
            min-width: 18px !important;
            height: 18px !important;
            padding: 0 5px !important;
            margin: 0 !important;
            border-radius: 9999px !important;
            background: #EF4444 !important;
            color: #FFFFFF !important;
            font-size: 11px !important;
            font-weight: 700 !important;
            line-height: 18px !important;
            display: inline-flex !important;
            align-items: center !important;
            justify-content: center !important;
            box-shadow: 0 0 0 2px #0E131E !important;
        }}
        [class*="st-key-header_notif_btn_empty_"] div.stButton > button [data-testid="stMarkdownContainer"] {{
            display: none !important;
        }}
        .aura-header-health,
        .aura-header-user {{
            transition: transform 160ms ease-out, border-color 160ms ease-out, box-shadow 160ms ease-out, background-color 160ms ease-out;
        }}
        .aura-header-health:hover {{
            transform: translateY(-1px);
            box-shadow: 0 4px 14px rgba(16, 185, 129, 0.22);
        }}
        .aura-header-user:hover {{
            border-color: #3B82F6 !important;
            background-color: #1B2130 !important;
            transform: translateY(-1px);
        }}

        </style>
        """,
        unsafe_allow_html=True,
    )


def _initials(name: str) -> str:
    parts = [p for p in (name or "").strip().split() if p]
    if len(parts) >= 2:
        return (parts[0][0] + parts[-1][0]).upper()
    if parts:
        return parts[0][:2].upper()
    return "AU"


def _role_subtitle(user: dict) -> str:
    title = str(user.get("title") or user.get("job_title") or "").strip()
    if title:
        return title
    roles = session.get_current_roles()
    for role_key, label in (
        ("OWNER", "Workspace Owner"),
        ("ADMIN", "Administrator"),
        ("APPROVER", "Retention Approver"),
        ("ANALYST", "Retention Analyst"),
    ):
        if role_key in roles:
            return label
    return "Workspace Member"


def render_top_navbar(
    *,
    breadcrumb: str,
    api_healthy: bool,
    pending_notifications: int | None = None,
) -> str:
    """Shared top navigation bar for all authenticated screens (01-09)."""
    user = session.get_current_user()
    full_name = user.get("full_name") or user.get("email") or "Authenticated User"
    initials = _initials(full_name)
    role_label = _role_subtitle(user)
    slug = breadcrumb.lower().replace(" ", "_")

    placeholders = {
        "dashboard": "Search customers...",
        "customers": "Search customers by ID or segment...",
        "churn history": "Search runs, events, or audit logs...",
        "causal explorer": "Search customer graphs or signals...",
        "retention actions": "Search retention actions or customers...",
        "agent control center": "Search agent runs or customer IDs...",
        "federated learning": "Search datasets or versions...",
        "reports": "Search model metrics or reports...",
        "settings": "Search settings, API keys, or team members...",
    }
    search_placeholder = placeholders.get(breadcrumb.lower(), f"Search {breadcrumb.lower()}...")

    with st.container(key="aura_top_header"):
        col_search, col_spacer, col_health, col_notif, col_user = st.columns(
            [3.6, 1.5, 1.55, 0.45, 1.55],
            gap="small",
            vertical_alignment="center",
        )

        with col_search:
            search_val = st.text_input(
                "Search",
                value=st.session_state.get(state_keys.DASHBOARD_SEARCH_QUERY, ""),
                placeholder=search_placeholder,
                label_visibility="collapsed",
                key=f"header_customer_search_{slug}",
            )
            st.session_state[state_keys.DASHBOARD_SEARCH_QUERY] = search_val

        with col_spacer:
            st.empty()

        with col_health:
            if api_healthy:
                st.markdown(
                    """
                    <div style="display:flex;justify-content:flex-end;align-items:center;">
                        <span class="aura-header-health" style="display:inline-flex;align-items:center;gap:7px;height:38px;padding:0 14px;border-radius:9999px;background:rgba(6,78,59,0.28);border:1px solid rgba(16,185,129,0.40);font-size:12.5px;font-weight:600;color:#34D399;white-space:nowrap;">
                            <span style="width:7px;height:7px;border-radius:9999px;background:#10B981;display:inline-block;"></span>
                            All Systems Operational
                        </span>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
            else:
                st.markdown(
                    """
                    <div style="display:flex;justify-content:flex-end;align-items:center;">
                        <span class="aura-header-health" style="display:inline-flex;align-items:center;gap:7px;height:38px;padding:0 14px;border-radius:9999px;background:rgba(127,29,29,0.35);border:1px solid rgba(239,68,68,0.40);font-size:12.5px;font-weight:600;color:#FECACA;white-space:nowrap;">
                            <span style="width:7px;height:7px;border-radius:9999px;background:#EF4444;display:inline-block;"></span>
                            API Disconnected
                        </span>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

        with col_notif:
            notif_count = pending_notifications if pending_notifications is not None else 0
            has_count = notif_count > 0
            notif_label = str(notif_count) if has_count else " "
            notif_state = "active" if has_count else "empty"
            if st.button(
                notif_label,
                key=f"header_notif_btn_{notif_state}_{slug}",
                help=f"{notif_count} pending retention recommendations",
            ):
                session.navigate_to("Retention Actions")
                st.rerun()

        with col_user:
            st.markdown(
                f"""
                <div style="display:flex;justify-content:flex-end;align-items:center;">
                    <div class="aura-header-user" style="display:inline-flex;align-items:center;gap:10px;height:42px;padding:0 12px 0 8px;border-radius:10px;background:#141925;border:1px solid #262E3F;">
                        <span style="width:28px;height:28px;border-radius:9999px;background:#2563EB;color:#FFFFFF;display:inline-flex;align-items:center;justify-content:center;font-size:11.5px;font-weight:700;flex-shrink:0;">{escape(initials)}</span>
                        <div style="line-height:1.2;text-align:left;">
                            <div style="font-size:13px;font-weight:700;color:#F1F5F9;white-space:nowrap;">{escape(full_name)}</div>
                            <div style="font-size:11px;font-weight:500;color:#94A3B8;white-space:nowrap;">{escape(role_label)}</div>
                        </div>
                        <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="#8D90A0" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" style="flex-shrink:0;margin-left:2px;"><polyline points="6 9 12 15 18 9"/></svg>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    return search_val


def perform_logout() -> None:
    """Sign out via existing backend auth endpoint and clear session state."""
    token = session.get_access_token()
    if token:
        try:
            APIClient(token=token).post("/api/auth/logout", timeout=5)
        except APIClientError:
            pass
    session.clear_auth_session()
    for key in ("sidebar_nav_radio", "_last_synced_page", state_keys.ACTIVE_PAGE):
        st.session_state.pop(key, None)


def render_sidebar(on_logout: Callable[[], None] | None = None) -> str:
    """Render the unified AURA sidebar and return the active page route."""
    session.init_session_defaults()
    collapsed = bool(st.session_state.get(state_keys.SIDEBAR_COLLAPSED, False))

    labels = [item.label for item in NAV_ITEMS]
    raw_page = st.session_state.get(state_keys.ACTIVE_PAGE) or "Dashboard"
    canonical = SIDEBAR_ALIASES.get(raw_page, raw_page)
    if canonical not in labels:
        canonical = "Dashboard"

    active_idx = labels.index(canonical)
    _inject_sidebar_css(collapsed, active_idx)

    if st.session_state.get("_last_synced_page") != canonical:
        st.session_state["sidebar_nav_radio"] = canonical
        st.session_state["_last_synced_page"] = canonical

    with st.sidebar:
        # Brand header + collapse/expand control
        if collapsed:
            st.markdown(
                """
                <div style="display:flex;justify-content:center;padding:4px 0 12px 0;border-bottom:1px solid #2C3242;margin-bottom:10px;">
                    <div style="width:34px;height:34px;border-radius:8px;background:rgba(37,99,235,0.20);border:1px solid rgba(59,130,246,0.40);display:flex;align-items:center;justify-content:center;">
                        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#22D3EE" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
                            <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"></path>
                            <path d="M9 12l2 2 4-4"></path>
                        </svg>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            if st.button("»", key="sidebar_collapse_btn", help="Expand sidebar", use_container_width=True):
                st.session_state[state_keys.SIDEBAR_COLLAPSED] = False
                st.rerun()
        else:
            b_brand, b_toggle = st.columns([4.2, 1.1])
            with b_brand:
                st.markdown(
                    """
                    <div style="display:flex;align-items:center;gap:10px;padding:2px 0 10px 0;">
                        <div style="width:34px;height:34px;border-radius:8px;background:rgba(37,99,235,0.20);border:1px solid rgba(59,130,246,0.40);display:flex;align-items:center;justify-content:center;flex-shrink:0;">
                            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#22D3EE" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
                                <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"></path>
                                <path d="M9 12l2 2 4-4"></path>
                            </svg>
                        </div>
                        <div>
                            <div style="font-size:14px;font-weight:800;color:#DEE2F2;line-height:1.2;">AURA</div>
                            <div style="font-size:12px;font-weight:700;color:#22D3EE;letter-spacing:0.8px;text-transform:uppercase;">RETENTION AI</div>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
            with b_toggle:
                if st.button("«", key="sidebar_collapse_btn", help="Collapse sidebar", use_container_width=True):
                    st.session_state[state_keys.SIDEBAR_COLLAPSED] = True
                    st.rerun()
            st.markdown("<div style='border-bottom:1px solid #2C3242;margin-bottom:10px;'></div>", unsafe_allow_html=True)

        # 9 Native Full-Width Nav Buttons (zero radio circles)
        for idx, label in enumerate(labels):
            if st.button(label, key=f"sidebar_nav_{idx}", use_container_width=True):
                if label != canonical:
                    session.navigate_to(label)
                    st.rerun()

        # Bottom Logout ONLY (pinned to bottom, no scrollbar)
        logout_label = "" if collapsed else "Logout"
        if st.button(logout_label, key="sidebar_logout_btn", help="Logout", use_container_width=True):
            if on_logout is not None:
                on_logout()
            else:
                perform_logout()
                st.rerun()

    return raw_page if raw_page in SIDEBAR_ALIASES or raw_page in labels else canonical
