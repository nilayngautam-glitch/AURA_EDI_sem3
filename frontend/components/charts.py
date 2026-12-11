"""Plotly chart components matching Stitch dark theme."""
import plotly.graph_objects as go
from frontend.config.settings import RISK_STYLES
from frontend.models.dashboard_models import RiskDistribution

CARD_BG = "#161C28"


def build_churn_donut_chart(distribution: RiskDistribution) -> go.Figure:
    labels = ["Low (<0.20)", "Medium (0.20-0.37)", "High (0.38-0.69)", "Critical (>=0.70)"]
    values = [distribution.LOW, distribution.MEDIUM, distribution.HIGH, distribution.CRITICAL]
    colors = [
        RISK_STYLES["Low"].color,
        RISK_STYLES["Medium"].color,
        RISK_STYLES["High"].color,
        RISK_STYLES["Critical"].color,
    ]
    total = distribution.total

    fig = go.Figure(
        data=[
            go.Pie(
                labels=labels,
                values=values,
                hole=0.73,
                sort=False,
                marker=dict(colors=colors, line=dict(color=CARD_BG, width=2.5)),
                textinfo="none",
                hovertemplate="<b>%{label}</b><br>Accounts: %{value:,}<br>Share: %{percent}<extra></extra>",
            )
        ]
    )
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(t=6, b=6, l=6, r=6),
        height=225,
        showlegend=False,
        annotations=[
            dict(
                text=f"<b>{total:,}</b><br><span style='font-size:11px;color:#8D90A0;letter-spacing:1px'>TOTAL</span>",
                x=0.5,
                y=0.5,
                font=dict(size=24, color="#FFFFFF", family="Inter"),
                showarrow=False,
            )
        ],
    )
    return fig


def build_trend_line_chart(dates: list[str], critical: list[int], high: list[int], medium: list[int]) -> go.Figure:
    max_val = max([0, *critical, *high, *medium])
    y_top = max(4, int(max_val * 1.25) + 1)
    mode = "lines+markers" if len(dates) <= 10 else "lines"

    fig = go.Figure()
    for name, series, color in (
        ("Medium", medium, RISK_STYLES["Medium"].color),
        ("High", high, RISK_STYLES["High"].color),
        ("Critical", critical, RISK_STYLES["Critical"].color),
    ):
        fig.add_trace(
            go.Scatter(
                x=dates,
                y=series,
                mode=mode,
                name=name,
                line=dict(color=color, width=2.5, shape="spline", smoothing=0.65),
                marker=dict(size=5, color=color, line=dict(color=CARD_BG, width=1)),
                hovertemplate=f"{name}: %{{y:,}}<extra></extra>",
            )
        )

    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(t=14, b=26, l=38, r=14),
        height=225,
        showlegend=False,
        hovermode="x unified",
        hoverlabel=dict(bgcolor="#111622", bordercolor="#2C3242", font=dict(color="#F1F5F9", size=12)),
        xaxis=dict(
            type="category",
            showgrid=False,
            color="#8D90A0",
            tickfont=dict(size=11.5),
            nticks=6,
            fixedrange=True,
        ),
        yaxis=dict(
            gridcolor="rgba(44, 50, 66, 0.70)",
            griddash="dot",
            color="#8D90A0",
            zeroline=False,
            rangemode="tozero",
            range=[0, y_top],
            tickformat=",d",
            nticks=5,
            tickfont=dict(size=11.5),
            fixedrange=True,
        ),
    )
    return fig


def build_revenue_at_risk_chart(segments: list[dict]) -> go.Figure:
    names = [s.get("segment", "Unspecified") for s in segments]
    mrr_vals = [float(s.get("mrr", 0) or 0) for s in segments]
    risk_vals = [float(s.get("revenue_at_risk", 0) or 0) for s in segments]

    max_risk = max(risk_vals, default=0.0)
    y_top = max_risk * 1.28 if max_risk > 0 else 1000.0

    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=names,
            y=risk_vals,
            name="Exposure Pillar",
            width=0.14,
            marker=dict(
                color="rgba(148, 163, 184, 0.14)",
                line=dict(width=0),
            ),
            hoverinfo="skip",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=names,
            y=risk_vals,
            customdata=mrr_vals,
            name="Revenue at Risk",
            mode="lines+markers",
            fill="tozeroy",
            fillcolor="rgba(34, 211, 238, 0.16)",
            line=dict(color="#22D3EE", width=2.6, shape="spline", smoothing=0.45),
            marker=dict(color=CARD_BG, size=9, line=dict(color="#22D3EE", width=2.4)),
            hovertemplate=(
                "<b>%{x}</b><br>"
                "Revenue at Risk: $%{y:,.0f}<br>"
                "Total MRR: $%{customdata:,.0f}<extra></extra>"
            ),
        )
    )

    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(t=14, b=24, l=54, r=16),
        height=220,
        showlegend=False,
        hovermode="x unified",
        hoverlabel=dict(bgcolor="#111622", bordercolor="#2C3242", font=dict(color="#F1F5F9", size=12)),
        xaxis=dict(showgrid=False, color="#8D90A0", tickfont=dict(size=12), fixedrange=True),
        yaxis=dict(
            gridcolor="rgba(44, 50, 66, 0.70)",
            griddash="dot",
            color="#8D90A0",
            tickprefix="$",
            zeroline=False,
            rangemode="tozero",
            range=[0, y_top],
            nticks=5,
            tickfont=dict(size=11.5),
            fixedrange=True,
        ),
    )
    return fig
