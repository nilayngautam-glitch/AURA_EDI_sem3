"""Sticky top header component delegating to the shared sidebar top-navbar."""
from frontend.components.sidebar import render_top_navbar


def render_header(
    *,
    breadcrumb: str,
    api_healthy: bool,
    pending_notifications: int | None = None,
) -> str:
    return render_top_navbar(
        breadcrumb=breadcrumb,
        api_healthy=api_healthy,
        pending_notifications=pending_notifications,
    )
