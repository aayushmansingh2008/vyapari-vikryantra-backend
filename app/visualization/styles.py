"""Shared Plotly-compatible visual settings."""

from decimal import Decimal


# CENTRALIZED CHART COLOURS

COLORS = {
    "revenue": "#2563EB",
    "cumulative": "#6366F1",
    "positive": "#15803D",
    "negative": "#DC2626",
    "neutral": "#64748B",
    "high": "#0F766E",
    "low": "#B45309",
    "text": "#1E293B",
    "grid": "#E2E8F0",
}


# FINANCIAL VALUE FORMATTING

def exact(value: Decimal | None) -> str | None:
    return None if value is None else format(value, "f")


def number(value: Decimal | None) -> float | None:
    # Plotly uses JavaScript numbers.
    # Exact financial strings are retained separately.

    return None if value is None else float(value)


# COMMON CHART LAYOUT

def base_layout(
    title: str,
    y_title: str,
    labels: list[str],
    *,
    currency: str | None = None,
    percentage: bool = False
) -> dict:

    yaxis = {
        "title": {"text": y_title},
        "gridcolor": COLORS["grid"],
        "zeroline": True,
        "zerolinecolor": COLORS["neutral"],
        "tickformat": ",.2~f",
        "rangemode": "tozero",
        "automargin": True,
    }

    if currency:
        yaxis["tickprefix"] = currency + " "

    if percentage:
        yaxis["ticksuffix"] = "%"

    return {
        "title": {
            "text": title,
            "x": 0.03,
            "xanchor": "left",
        },

        "autosize": True,

        "paper_bgcolor": "#FFFFFF",
        "plot_bgcolor": "#FFFFFF",

        "font": {
            "family": "Inter, Segoe UI, Arial, sans-serif",
            "size": 12,
            "color": COLORS["text"],
        },

        "margin": {
            "l": 72,
            "r": 24,
            "t": 72,
            "b": 65,
        },

        "xaxis": {
            "title": {"text": "Period"},
            "type": "category",
            "categoryorder": "array",
            "categoryarray": labels,
            "automargin": True,
            "showgrid": False,
        },

        "yaxis": yaxis,

        "hovermode": "closest",

        "hoverlabel": {
            "bgcolor": "#FFFFFF",
            "font": {
                "color": COLORS["text"],
            },
        },

        "showlegend": False,

        "legend": {
            "orientation": "h",
            "y": 1.05,
        },

        "bargap": 0.3,
    }


# COMMON INTERACTIVE CONFIGURATION

def chart_config() -> dict:

    return {
        "responsive": True,
        "displaylogo": False,
        "displayModeBar": "hover",
        "scrollZoom": False,
        "modeBarButtonsToRemove": ["toImage"],
    }