"""Reusable KPI card component matching Stitch Command Center."""
import streamlit as st


def render_kpi_card(
    title: str,
    value: str,
    subtitle: str,
    *,
    delta_color: str = "off",
) -> None:
    st.metric(
        label=title,
        value=value,
        delta=subtitle,
        delta_color=delta_color,
    )
