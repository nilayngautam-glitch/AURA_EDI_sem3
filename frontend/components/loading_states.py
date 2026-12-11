"""Loading, empty, and error state UI helpers."""
import streamlit as st


def render_error_banner(message: str, *, retry_key: str = "retry_dashboard") -> bool:
    col1, col2 = st.columns([5, 1])
    with col1:
        st.error(message)
    with col2:
        return st.button("Retry", key=retry_key, use_container_width=True)


def render_empty_state(title: str, description: str) -> None:
    st.info(f"**{title}** — {description}")
