"""Streamlit session state management helpers."""
import streamlit as st
from frontend.state import state_keys


def init_session_defaults() -> None:
    defaults = {
        state_keys.ACTIVE_PAGE: "Dashboard",
        state_keys.SIDEBAR_COLLAPSED: False,
        state_keys.THEME_MODE: "dark",
        state_keys.DASHBOARD_DATE_RANGE: "30d",
        state_keys.DASHBOARD_SEARCH_QUERY: "",
        state_keys.DASHBOARD_RISK_FILTER: "all",
        state_keys.DASHBOARD_SORT_BY: "prob",
        state_keys.DASHBOARD_SORT_DESC: True,
        state_keys.SCAN_IN_PROGRESS: False,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def is_authenticated() -> bool:
    return bool(st.session_state.get(state_keys.ACCESS_TOKEN))


def get_access_token() -> str | None:
    return st.session_state.get(state_keys.ACCESS_TOKEN)


def get_current_user() -> dict:
    return st.session_state.get(state_keys.USER) or {}


def get_current_tenant() -> dict:
    return st.session_state.get(state_keys.TENANT) or {}


def get_current_roles() -> set[str]:
    roles = st.session_state.get(state_keys.ROLES) or []
    return {str(r).upper() for r in roles}


def clear_auth_session() -> None:
    for key in (
        state_keys.ACCESS_TOKEN,
        state_keys.USER,
        state_keys.TENANT,
        state_keys.ROLES,
        state_keys.LOGIN_TENANTS,
    ):
        st.session_state.pop(key, None)


def navigate_to(page_label: str, customer_id: str | None = None) -> None:
    st.session_state[state_keys.ACTIVE_PAGE] = page_label
    if customer_id is not None:
        st.session_state[state_keys.SELECTED_CUSTOMER_ID] = customer_id
