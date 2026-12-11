"""Formatting helpers for numbers, currencies, and relative timestamps."""
from datetime import datetime, timezone


def format_int(value: int | float | None) -> str:
    if value is None:
        return "Unavailable"
    return f"{int(value):,}"


def format_percent(value: float | None, decimals: int = 1) -> str:
    if value is None:
        return "Unavailable"
    return f"{value:.{decimals}f}%"


def format_currency(value: float | None, currency: str = "USD") -> str:
    if value is None:
        return "Unavailable"
    symbol = "$" if currency.upper() == "USD" else f"{currency.upper()} "
    return f"{symbol}{value:,.0f}"


def format_relative_time(iso_timestamp: str | None) -> str:
    if not iso_timestamp:
        return "Unknown"
    try:
        dt = datetime.fromisoformat(iso_timestamp.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        delta = datetime.now(timezone.utc) - dt
        seconds = max(0, int(delta.total_seconds()))
        if seconds < 60:
            return f"{seconds}s ago"
        minutes = seconds // 60
        if minutes < 60:
            return f"{minutes}m ago"
        hours = minutes // 60
        if hours < 24:
            return f"{hours}h ago"
        days = hours // 24
        return f"{days}d ago"
    except ValueError:
        return iso_timestamp
