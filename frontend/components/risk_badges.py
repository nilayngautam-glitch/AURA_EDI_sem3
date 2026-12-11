"""Risk badge rendering helpers using centralized risk policy."""
from frontend.config.settings import classify_risk, RISK_STYLES


def risk_badge_html(probability: float | None = None, risk_label: str | None = None) -> str:
    if probability is not None:
        style = classify_risk(float(probability))
        bg, fg, br, dot, label = (
            style.badge_bg,
            style.badge_text,
            style.badge_border,
            style.color,
            style.label,
        )
    elif risk_label:
        normalized = risk_label.strip().upper()
        if normalized in ("NOT_ANALYZED", "UNSCORED", "UNKNOWN"):
            bg = "rgba(99, 102, 241, 0.18)"
            fg = "#A5B4FC"
            br = "rgba(99, 102, 241, 0.42)"
            dot = "#818CF8"
            label = "Unscored"
        else:
            style = RISK_STYLES.get(normalized.capitalize(), RISK_STYLES["Low"])
            bg, fg, br, dot, label = (
                style.badge_bg,
                style.badge_text,
                style.badge_border,
                style.color,
                style.label,
            )
    else:
        bg = "rgba(99, 102, 241, 0.18)"
        fg = "#A5B4FC"
        br = "rgba(99, 102, 241, 0.42)"
        dot = "#818CF8"
        label = "Unscored"

    return (
        f'<span class="aura-badge" style="background:{bg};'
        f'color:{fg};border:1px solid {br};white-space:nowrap;">'
        f'<span style="width:6px;height:6px;border-radius:9999px;background:{dot};display:inline-block;"></span>'
        f"{label}</span>"
    )
