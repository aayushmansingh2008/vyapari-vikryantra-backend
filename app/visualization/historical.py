"""Historical chart configurations derived from the analytics engine."""

from app.number_format import indian_number, indian_ticks
from decimal import Decimal, localcontext

from app.analytics.core import (
    Period,
    build_sales_summary,
    round_money,
)

from app.analytics.schemas import SalesDataset
from app.analytics.trends import calculate_period_growth

from app.visualization.schemas import (
    ChartResponse,
    HistoricalVisualizationResponse,
)

from app.visualization.styles import (
    COLORS,
    base_layout,
    chart_config,
    exact,
    number,
)


# GROWTH UNAVAILABILITY MESSAGES

GROWTH_REASONS = {
    "insufficient_history": "Insufficient history",
    "missing_data": "Missing sales data",
    "incomplete_period": "Incomplete period",
    "zero_denominator": "Previous revenue was zero",
    "negative_baseline": "Previous revenue was negative",
}


# PERIOD STATUS

def _period_note(row: dict) -> str:

    if row["revenue"] is None:
        return "Revenue unavailable"

    if not row["is_complete"]:
        return "Incomplete period: recorded revenue"

    if not row["has_records"]:
        return "Confirmed zero revenue: no sales records"

    return "Complete period"


# COMMON CHART BUILDER

def _chart(
    chart_id,
    title,
    kind,
    labels,
    values,
    traces,
    *,
    y_title,
    currency=None,
    percentage=False,
    partial=False,
    message=None,
    unavailable_note="No values available for this chart."
):

    available = any(
        value is not None for value in values
    )

    layout = base_layout(
        title,
        y_title,
        labels,
        currency=currency,
        percentage=percentage,
    )

    if currency or percentage:
        indian_ticks(layout["yaxis"], values)

    if not available:
        status = "unavailable"
        message = unavailable_note

    elif partial:
        status = "partial"

    else:
        status = "ok"

    if message:

        layout["annotations"] = [{
            "text": message,
            "xref": "paper",
            "yref": "paper",
            "x": 0,
            "y": 1.06,
            "xanchor": "left",
            "showarrow": False,
            "font": {
                "size": 11,
                "color": COLORS["neutral"],
            },
        }]

        if not available:
            layout["annotations"][0].update(
                x=0.5,
                y=0.5,
                xanchor="center",
            )

    return ChartResponse(
        chart_id=chart_id,
        title=title,
        chart_type=kind,
        status=status,
        message=message,
        data=traces,
        layout=layout,
        config=chart_config(),
    )


# MAIN HISTORICAL VISUALIZATION FUNCTION

def build_historical_visualizations(
    dataset: SalesDataset,
    period: Period = "monthly"
) -> HistoricalVisualizationResponse:

    # REUSE EXISTING ANALYTICS ENGINE

    summary = build_sales_summary(dataset, period)

    rows = summary["periods"]

    growth = calculate_period_growth(rows)

    labels = [
        row["period"] for row in rows
    ]

    revenue = [
        row["revenue"] for row in rows
    ]

    currency = summary["currency"]

    partial = any(
        not row["is_complete"]
        or row["revenue"] is None
        for row in rows
    )

    warning = (
        "Incomplete coverage: showing recorded revenue."
        if partial else None
    )

    revenue_metadata = [
        [
            exact(row["revenue"]),
            _period_note(row),
            indian_number(row["revenue"]),
        ]
        for row in rows
    ]

    revenue_hover = (
        "%{x}<br>Revenue: "
        + currency
        + " %{customdata[2]}"
        + "<br>%{customdata[1]}"
        + "<extra></extra>"
    )


    # CHART 1: HISTORICAL SALES LINE CHART

    line = _chart(
        "historical_sales",
        "Historical sales revenue",
        "line",
        labels,
        revenue,
        [{
            "type": "scatter",
            "mode": "lines+markers",
            "name": "Revenue",

            "x": labels,
            "y": [number(v) for v in revenue],

            "customdata": revenue_metadata,

            "line": {
                "color": COLORS["revenue"],
                "width": 3,
            },

            "marker": {
                "size": 7,
                "symbol": [
                    "circle"
                    if row["is_complete"]
                    else "circle-open"
                    for row in rows
                ],
            },

            "connectgaps": False,
            "hovertemplate": revenue_hover,
        }],
        y_title="Revenue",
        currency=currency,
        partial=partial,
        message=warning,
    )


    # CHART 2: REVENUE COMPARISON BAR CHART

    highest = {
        row["period"]
        for row in summary["highest_sales_periods"]
    }

    lowest = {
        row["period"]
        for row in summary["lowest_sales_periods"]
    }

    bar_colors = []
    bar_metadata = []

    for row in rows:

        label = row["period"]

        if not row["is_complete"]:

            color = COLORS["neutral"]
            rank = "Incomplete period"

        elif label in highest and label in lowest:

            color = COLORS["revenue"]
            rank = "Highest and lowest (tie)"

        elif label in highest:

            color = COLORS["high"]
            rank = "Highest complete period"

        elif label in lowest:

            color = COLORS["low"]
            rank = "Lowest complete period"

        else:

            color = COLORS["revenue"]
            rank = "Complete period"

        bar_colors.append(color)

        bar_metadata.append([
            exact(row["revenue"]),
            _period_note(row),
            rank,
            indian_number(row["revenue"]),
        ])

    bars = _chart(
        "revenue_comparison",
        "Revenue comparison",
        "bar",
        labels,
        revenue,
        [{
            "type": "bar",
            "name": "Revenue",

            "x": labels,
            "y": [number(v) for v in revenue],

            "customdata": bar_metadata,

            "marker": {
                "color": bar_colors,
            },

            "hovertemplate": revenue_hover.replace("customdata[2]", "customdata[3]").replace(
                "<extra>",
                "<br>%{customdata[2]}<extra>",
            ),
        }],
        y_title="Revenue",
        currency=currency,
        partial=partial,
        message=warning,
    )

    # ADD REVENUE COMPARISON LEGEND

    if highest or lowest:

        bars.layout["showlegend"] = True

        legend_items = [
            (COLORS["high"], "Highest"),
            (COLORS["low"], "Lowest"),
            (COLORS["revenue"], "Other / tied"),
            (COLORS["neutral"], "Incomplete"),
        ]

        for color, name in legend_items:

            if color in bar_colors:

                bars.data.append({
                    "type": "bar",
                    "name": name,
                    "x": [None],
                    "y": [None],
                    "marker": {
                        "color": color,
                    },
                    "hoverinfo": "skip",
                })

        bars.data[0]["showlegend"] = False

        bars.layout["legend"]["itemclick"] = False
        bars.layout["legend"]["itemdoubleclick"] = False
        bars.layout["legend"]["y"] = -0.30

        bars.layout["margin"]["b"] = 115


    # CHART 3: GROWTH AND DECLINE

    percentages = [
        row["growth_percent"]
        for row in growth
    ]

    growth_colors = []
    growth_labels = []
    growth_metadata = []

    for row, value in zip(growth, percentages):

        if value is None:

            direction = (
                "Unavailable: "
                + GROWTH_REASONS.get(
                    row["reason"],
                    "Not available",
                )
            )

            color = COLORS["neutral"]
            label = "N/A"

        elif value > 0:

            direction = "Growth"
            color = COLORS["positive"]
            label = f"+{indian_number(value)}%"

        elif value < 0:

            direction = "Decline"
            color = COLORS["negative"]
            label = f"{indian_number(value)}%"

        else:

            direction = "No change"
            color = COLORS["neutral"]
            label = "0.00%"

        growth_colors.append(color)
        growth_labels.append(label)

        growth_metadata.append([
            exact(value),
            direction,
            row["comparison_period"] or "N/A",
            indian_number(value),
        ])

    growth_chart = _chart(
        "growth_decline",
        "Period-over-period growth",
        "bar",
        labels,
        percentages,
        [{
            "type": "bar",
            "name": "Revenue growth",

            "x": labels,
            "y": [number(v) for v in percentages],

            "marker": {
                "color": growth_colors,
            },

            "customdata": growth_metadata,

            "text": [
                label if value is not None else ""
                for label, value
                in zip(growth_labels, percentages)
            ],

            "textposition": "outside",
            "cliponaxis": False,

            "hovertemplate": (
                "%{x}"
                "<br>%{customdata[1]}: %{customdata[3]}%"
                "<br>Compared with: %{customdata[2]}"
                "<extra></extra>"
            ),
        }],
        y_title="Growth (%)",
        percentage=True,

        partial=any(
            v is None for v in percentages
        ),

        message=(
            "N/A = growth unavailable."
            if any(v is None for v in percentages)
            else None
        ),

        unavailable_note=(
            "Growth unavailable: no valid period comparisons."
        ),
    )

    # DISPLAY ZERO AND UNAVAILABLE GROWTH LABELS

    if (
        growth_chart.status != "unavailable"
        and len(labels) <= 24
    ):

        for label, value, meta in zip(
            labels,
            percentages,
            growth_metadata,
        ):

            if value is None or value == 0:

                growth_chart.layout.setdefault(
                    "annotations", []
                ).append({
                    "x": label,
                    "xref": "x",

                    "y": (
                        0.03 if value is None else 0
                    ),

                    "yref": (
                        "paper" if value is None else "y"
                    ),

                    "text": (
                        "N/A" if value is None else "0.00%"
                    ),

                    "hovertext": meta[1],
                    "showarrow": False,
                    "yshift": 10,

                    "font": {
                        "size": 10,
                        "color": COLORS["neutral"],
                    },
                })

    # KEEP PERIOD LABELS READABLE

    if growth_chart.status != "unavailable":

        growth_chart.layout["xaxis"]["tickmode"] = (
            "array" if len(labels) <= 24 else "auto"
        )

        if len(labels) <= 24:

            growth_chart.layout["xaxis"]["tickvals"] = labels

            growth_chart.layout["xaxis"]["ticktext"] = [
                label + (" (N/A)" if value is None else "")
                for label, value
                in zip(labels, percentages)
            ]


    # CHART 4: CUMULATIVE REVENUE

    cumulative = []

    with localcontext() as context:

        context.prec = 40

        running = Decimal("0.00")

        for value in revenue:

            if value is None:

                cumulative.append(None)

            else:

                running += value

                cumulative.append(
                    round_money(running)
                )

    cumulative_name = (
        "Recorded cumulative revenue"
        if partial
        else "Cumulative revenue"
    )

    cumulative_chart = _chart(
        "cumulative_revenue",
        cumulative_name,
        "line",
        labels,
        cumulative,
        [{
            "type": "scatter",
            "mode": "lines+markers",
            "name": cumulative_name,

            "x": labels,
            "y": [number(v) for v in cumulative],

            "customdata": [
                [exact(v), _period_note(row), indian_number(v)]
                for v, row in zip(cumulative, rows)
            ],

            "line": {
                "color": COLORS["cumulative"],
                "width": 3,
            },

            "marker": {
                "size": 6,
            },

            "connectgaps": False,

            "fill": (
                "none"
                if partial or any(
                    v is not None and v < 0
                    for v in cumulative
                )
                else "tozeroy"
            ),

            "fillcolor": "rgba(99,102,241,0.12)",

            "hovertemplate": (
                "%{x}<br>"
                + cumulative_name
                + ": "
                + currency
                + " %{customdata[2]}"
                + "<br>%{customdata[1]}"
                + "<extra></extra>"
            ),
        }],
        y_title=cumulative_name,
        currency=currency,
        partial=partial,

        message=(
            "Recorded subtotal only; incomplete coverage."
            if partial else None
        ),
    )


    # RETURN ALL FOUR CHARTS

    return HistoricalVisualizationResponse(
        currency=currency,
        aggregation=period,

        coverage_start=summary["coverage_start"],
        coverage_end=summary["coverage_end"],
        coverage_complete=summary["coverage_complete"],

        charts={
            chart.chart_id: chart
            for chart in (
                line,
                bars,
                growth_chart,
                cumulative_chart,
            )
        },

        warnings=[warning] if warning else [],
    )