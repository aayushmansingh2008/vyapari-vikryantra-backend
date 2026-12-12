"""Product, category and business overview visualizations."""

from app.number_format import indian_number, indian_ticks
from decimal import Decimal
from html import escape

from app.analytics.core import (
    Period,
    build_sales_summary,
)

from app.analytics.products import (
    build_product_category_summary,
)

from app.analytics.schemas import SalesDataset

from app.analytics.trends import (
    calculate_period_growth,
    calculate_overall_trend,
)

from app.visualization.historical import GROWTH_REASONS

from app.visualization.schemas import (
    ChartResponse,
    KPICard,
    TableColumn,
    BusinessTable,
    PerformanceVisualizationResponse,
    BusinessOverviewResponse,
)

from app.visualization.styles import (
    COLORS,
    base_layout,
    chart_config,
    exact,
    number,
)


# CATEGORY COLOUR PALETTE

CATEGORY_COLORS = [
    "#0F766E",
    "#6366F1",
    "#2563EB",
    "#B45309",
    "#9333EA",
    "#0891B2",
    "#BE185D",
    "#64748B",
]


# FINANCIAL DISPLAY FORMATTING

def _money_display(
    value: Decimal | None,
    currency: str,
) -> str:

    if value is None:
        return "N/A"

    return f"{currency} {indian_number(value)}"


def _percent_display(
    value: Decimal | None,
) -> str:

    if value is None:
        return "N/A"

    if value > 0:
        return f"+{indian_number(value)}%"

    return f"{indian_number(value)}%"


# DATA AVAILABILITY

def _status(availability: str) -> str:

    return {
        "complete": "ok",
        "partial": "partial",
        "unavailable": "unavailable",
    }[availability]


def _group_message(
    summary: dict,
    currency: str,
) -> str | None:

    if summary["availability"] == "unavailable":

        return "No classified data available."

    if summary["availability"] == "partial":

        count = summary["unclassified_records"]

        revenue = _money_display(
            summary["unclassified_revenue"],
            currency,
        )

        return (
            "Partial data: "
            f"{indian_number(count, 0)} unclassified records; "
            f"{revenue} unclassified revenue."
        )

    return None


# ADD CHART INFORMATION MESSAGE

def _annotate(
    layout: dict,
    message: str | None,
    unavailable: bool = False,
) -> None:

    if message is None:
        return

    layout.setdefault(
        "annotations", []
    ).append({
        "text": escape(message),
        "xref": "paper",
        "yref": "paper",

        "x": 0.5 if unavailable else 0,
        "y": 0.5 if unavailable else 1.06,

        "xanchor": (
            "center" if unavailable else "left"
        ),

        "showarrow": False,

        "font": {
            "size": 11,
            "color": COLORS["neutral"],
        },
    })


# RANKING COLOURS AND LABELS

def _ranking_style(
    name: str,
    highest: set[str],
    lowest: set[str],
    high_label: str,
    low_label: str,
) -> tuple[str, str]:

    if name in highest and name in lowest:

        return (
            COLORS["revenue"],
            "Highest and lowest (tie)",
        )

    if name in highest:

        return COLORS["high"], high_label

    if name in lowest:

        return COLORS["low"], low_label

    return COLORS["revenue"], "Other"


# COMMON HORIZONTAL BAR CHART

def _horizontal_chart(
    chart_id: str,
    title: str,
    groups: list[dict],
    metric: str,
    currency: str,
    status: str,
    message: str | None,
    highest: set[str],
    lowest: set[str],
    high_label: str,
    low_label: str,
) -> ChartResponse:

    is_money = metric == "revenue"

    names = [
        escape(row["name"])
        for row in groups
    ]

    values = [
        row[metric]
        for row in groups
    ]

    styles = [
        _ranking_style(
            row["name"],
            highest,
            lowest,
            high_label,
            low_label,
        )
        for row in groups
    ]

    axis_title = (
        "Revenue"
        if is_money
        else "Net quantity sold"
    )

    layout = base_layout(
        title,
        axis_title,
        [],
    )

    # CONFIGURE HORIZONTAL AXES

    layout["xaxis"] = {
        "title": {"text": axis_title},
        "type": "linear",

        "rangemode": "tozero",

        "gridcolor": COLORS["grid"],

        "zeroline": True,

        "tickformat": (
            ",.2~f" if is_money else ",d"
        ),

        "automargin": True,
    }

    if is_money:

        layout["xaxis"]["tickprefix"] = (
            currency + " "
        )

    indian_ticks(layout["xaxis"], values, integers=not is_money)

    layout["yaxis"] = {
        "title": {"text": ""},
        "type": "category",

        "categoryorder": "array",
        "categoryarray": names,

        "autorange": "reversed",

        "automargin": True,
        "showgrid": False,
    }

    layout["height"] = max(
        340,
        140 + 34 * len(groups),
    )

    layout["margin"]["l"] = 120

    layout["margin"]["r"] = 75

    # EXACT VALUES AND RANKING METADATA

    metadata = []

    for row, style in zip(groups, styles):

        value = row[metric]

        display = (
            _money_display(value, currency)
            if is_money
            else indian_number(value, 0)
        )

        metadata.append([
            str(value),
            display,
            style[1],
        ])

    traces = []

    if groups:

        traces.append({
            "type": "bar",

            "orientation": "h",

            "name": axis_title,

            "x": [
                number(value)
                if is_money
                else value
                for value in values
            ],

            "y": names,

            "marker": {
                "color": [
                    style[0]
                    for style in styles
                ],
            },

            "customdata": metadata,

            "text": [
                item[1]
                for item in metadata
            ],

            "textposition": "outside",

            "cliponaxis": False,

            "hovertemplate": (
                "%{y}"
                "<br>%{customdata[1]}"
                "<br>%{customdata[2]}"
                "<extra></extra>"
            ),

            "showlegend": False,
        })

    # ADD RANKING LEGEND

    if groups and (highest or lowest):

        legend_items = {}

        for color, label in styles:

            legend_items[label] = color

        for label, color in legend_items.items():

            traces.append({
                "type": "bar",

                "orientation": "h",

                "name": label,

                "x": [None],
                "y": [None],

                "marker": {
                    "color": color,
                },

                "hoverinfo": "skip",
                "showlegend": True,
            })

        layout["showlegend"] = True

        layout["legend"].update({
            "y": -0.25,
            "itemclick": False,
            "itemdoubleclick": False,
        })

        layout["margin"]["b"] = 105

    _annotate(
        layout,
        message,
        unavailable=(status == "unavailable"),
    )

    return ChartResponse(
        chart_id=chart_id,
        title=title,
        chart_type="bar",
        status=status,
        message=message,
        data=traces,
        layout=layout,
        config=chart_config(),
    )


# CHART 1: PRODUCT REVENUE PERFORMANCE

def _product_revenue_chart(
    summary: dict,
    currency: str,
) -> ChartResponse:

    rankings = summary["revenue_rankings"]

    highest = {
        row["name"]
        for row in rankings["highest_revenue"]
    }

    lowest = {
        row["name"]
        for row in rankings["lowest_revenue"]
    }

    high_label = (
        "Highest recorded revenue"
        if summary["availability"] == "partial"
        else "Highest revenue"
    )

    low_label = (
        "Lowest recorded revenue"
        if summary["availability"] == "partial"
        else "Lowest revenue"
    )

    return _horizontal_chart(
        chart_id="product_revenue",
        title="Product revenue performance",

        groups=summary["groups"],

        metric="revenue",
        currency=currency,

        status=_status(
            summary["availability"]
        ),

        message=_group_message(
            summary,
            currency,
        ),

        highest=highest,
        lowest=lowest,

        high_label=high_label,
        low_label=low_label,
    )


# CHART 2: BEST AND LOWEST SELLING PRODUCTS

def _product_quantity_chart(
    summary: dict,
    currency: str,
) -> ChartResponse:

    rankings = summary["quantity_rankings"]

    available = (
        rankings["availability"] == "complete"
    )

    if available:

        groups = sorted(
            summary["groups"],
            key=lambda row: (
                -row["net_quantity"],
                row["name"].casefold(),
                row["name"],
            ),
        )

        message = None

    else:

        groups = []

        message = (
            "Quantity rankings unavailable: "
            "complete product and quantity data required. "
            "Use product revenue performance instead."
        )

    return _horizontal_chart(
        chart_id="product_quantity",
        title="Product performance by net quantity",

        groups=groups,

        metric="net_quantity",
        currency=currency,

        status=(
            "ok" if available
            else "unavailable"
        ),

        message=message,

        highest={
            row["name"]
            for row in rankings["best_selling"]
        },

        lowest={
            row["name"]
            for row in rankings["lowest_selling"]
        },

        high_label="Best-selling",
        low_label="Lowest-selling",
    )


# CHART 3: CATEGORY REVENUE DISTRIBUTION

def _category_chart(
    summary: dict,
    currency: str,
) -> ChartResponse:

    groups = summary["groups"]

    total = summary["classified_revenue"]

    # A DONUT CHART REQUIRES VALID SHARES

    donut_allowed = (
        summary["availability"] == "complete"

        and bool(groups)

        and total > 0

        and all(
            row["revenue"] >= 0
            for row in groups
        )
    )

    if not donut_allowed:

        message = _group_message(
            summary,
            currency,
        )

        if groups:

            fallback = (
                "Bar chart used because revenue "
                "shares are not suitable for a donut."
            )

            message = (
                f"{message} {fallback}"
                if message else fallback
            )

        return _horizontal_chart(
            chart_id="category_distribution",

            title="Category revenue comparison",

            groups=groups,

            metric="revenue",
            currency=currency,

            status=_status(
                summary["availability"]
            ),

            message=message,

            highest=set(),
            lowest=set(),

            high_label="Highest revenue",
            low_label="Lowest revenue",
        )

    # CREATE DONUT CHART

    title = "Category revenue distribution"

    layout = base_layout(
        title,
        "",
        [],
    )

    layout.pop("xaxis", None)
    layout.pop("yaxis", None)

    layout["showlegend"] = True

    layout["height"] = 420

    layout["margin"] = {
        "l": 25,
        "r": 25,
        "t": 65,
        "b": 90,
    }

    layout["legend"] = {
        "orientation": "h",
        "x": 0.5,
        "xanchor": "center",
        "y": -0.12,

        "itemclick": False,
        "itemdoubleclick": False,
    }

    layout["annotations"] = [{
        "text": (
            "<b>"
            + escape(
                _money_display(total, currency)
            )
            + "</b><br>Total revenue"
        ),

        "x": 0.5,
        "y": 0.5,

        "xref": "paper",
        "yref": "paper",

        "showarrow": False,

        "font": {
            "size": 14,
            "color": COLORS["text"],
        },
    }]

    trace = {
        "type": "pie",

        "hole": 0.65,

        "labels": [
            escape(row["name"])
            for row in groups
        ],

        "values": [
            number(row["revenue"])
            for row in groups
        ],

        "sort": False,

        "direction": "clockwise",

        "marker": {
            "colors": [
                CATEGORY_COLORS[
                    i % len(CATEGORY_COLORS)
                ]
                for i in range(len(groups))
            ],

            "line": {
                "color": "#FFFFFF",
                "width": 2,
            },
        },

        "customdata": [
            [
                exact(row["revenue"]),

                _money_display(
                    row["revenue"],
                    currency,
                ),

                _percent_display(
                    row["revenue_share_percent"]
                ),
            ]
            for row in groups
        ],

        "text": [
            f"{indian_number(row['revenue_share_percent'])}%"
            if row["revenue_share_percent"] is not None
            else "N/A"
            for row in groups
        ],

        "textinfo": "text",

        "textposition": "auto",

        "hovertemplate": (
            "%{label}"
            "<br>Revenue: %{customdata[1]}"
            "<br>Revenue share: %{customdata[2]}"
            "<extra></extra>"
        ),
    }

    return ChartResponse(
        chart_id="category_distribution",
        title=title,

        chart_type="donut",
        status="ok",

        data=[trace],

        layout=layout,
        config=chart_config(),
    )


# PUBLIC FUNCTION: PERFORMANCE VISUALIZATIONS

def build_performance_visualizations(
    dataset: SalesDataset,
) -> PerformanceVisualizationResponse:

    summary = build_product_category_summary(
        dataset
    )

    currency = summary["currency"]

    product_summary = summary["products"]
    category_summary = summary["categories"]

    charts = [
        _product_revenue_chart(
            product_summary,
            currency,
        ),

        _product_quantity_chart(
            product_summary,
            currency,
        ),

        _category_chart(
            category_summary,
            currency,
        ),
    ]

    warnings = [
        f"{chart.title}: {chart.message}"

        for chart in charts

        if chart.message
    ]

    if not dataset.coverage_complete:

        warnings.insert(
            0,
            "Historical coverage is incomplete. "
            "Showing recorded data only.",
        )

    return PerformanceVisualizationResponse(
        currency=currency,

        coverage_complete=(
            dataset.coverage_complete
        ),

        charts={
            chart.chart_id: chart
            for chart in charts
        },

        warnings=warnings,
    )


# COMMON KPI CARD BUILDER

def _kpi(
    kpi_id: str,
    label: str,
    value: Decimal | None,
    currency: str,
    *,
    percentage: bool = False,
    partial: bool = False,
    subtitle: str | None = None,
    periods: list[str] | None = None,
) -> KPICard:

    if value is None:

        status = "unavailable"
        direction = "unavailable"
        color = COLORS["neutral"]

    else:

        status = "partial" if partial else "ok"

        if percentage and value > 0:

            direction = "positive"
            color = COLORS["positive"]

        elif percentage and value < 0:

            direction = "negative"
            color = COLORS["negative"]

        else:

            direction = "neutral"
            color = (
                COLORS["neutral"]
                if percentage
                else COLORS["revenue"]
            )

    display = (
        _percent_display(value)
        if percentage
        else _money_display(value, currency)
    )

    return KPICard(
        kpi_id=kpi_id,
        label=label,

        value=exact(value),

        display_value=display,

        unit=(
            "percent"
            if percentage
            else "currency"
        ),

        status=status,
        direction=direction,

        color=color,

        subtitle=subtitle,

        related_periods=periods or [],
    )


# HIGHEST AND LOWEST PERIOD KPIS

def _extreme_kpi(
    kpi_id: str,
    label: str,
    rows: list[dict],
    currency: str,
    partial: bool,
) -> KPICard:

    periods = [
        row["period"]
        for row in rows
    ]

    value = (
        rows[0]["revenue"]
        if rows else None
    )

    if not rows:

        subtitle = "No complete periods available"

    elif len(periods) == 1:

        subtitle = periods[0]

    else:

        subtitle = (
            f"{len(periods)} tied periods"
        )

    return _kpi(
        kpi_id,
        label,
        value,
        currency,

        partial=partial,

        subtitle=subtitle,
        periods=periods,
    )


# HISTORICAL COMPARISON TABLE

def _historical_table(
    growth_rows: list[dict],
) -> BusinessTable:

    rows = []

    for item in growth_rows:

        growth = item["growth_percent"]

        if growth is None:

            direction = "unavailable"
            color = COLORS["neutral"]

        elif growth > 0:

            direction = "positive"
            color = COLORS["positive"]

        elif growth < 0:

            direction = "negative"
            color = COLORS["negative"]

        else:

            direction = "neutral"
            color = COLORS["neutral"]

        if item["revenue"] is None:

            period_status = "Unavailable"

        elif not item["is_complete"]:

            period_status = "Incomplete"

        elif not item["has_records"]:

            period_status = "Complete - zero revenue"

        else:

            period_status = "Complete"

        rows.append({
            "period": item["period"],

            "period_start": item["period_start"],
            "period_end": item["period_end"],

            "revenue": exact(
                item["revenue"]
            ),

            "absolute_change": exact(
                item["absolute_change"]
            ),

            "growth_percent": exact(growth),

            "growth_display": (
                _percent_display(growth)
            ),

            "growth_direction": direction,
            "growth_color": color,

            "comparison_period": (
                item["comparison_period"]
            ),

            "trend": item["trend"],

            "growth_reason": item["reason"],

            "growth_note": (
                GROWTH_REASONS.get(
                    item["reason"]
                )
            ),

            "period_status": period_status,

            "is_complete": item["is_complete"],
            "has_records": item["has_records"],
        })

    available = any(
        row["revenue"] is not None
        for row in rows
    )

    partial = any(
        not row["is_complete"]
        for row in rows
    )

    if not available:

        status = "unavailable"
        message = "No historical revenue available."

    elif partial:

        status = "partial"
        message = "Some periods have incomplete coverage."

    else:

        status = "ok"
        message = None

    return BusinessTable(
        table_id="historical_comparison",

        title="Historical revenue comparison",

        columns=[
            TableColumn(
                key="period",
                label="Period",
                format="text",
            ),

            TableColumn(
                key="revenue",
                label="Revenue",
                format="currency",
            ),

            TableColumn(
                key="absolute_change",
                label="Revenue change",
                format="currency",
            ),

            TableColumn(
                key="growth_percent",
                label="Growth",
                format="percent",
            ),

            TableColumn(
                key="comparison_period",
                label="Compared with",
                format="text",
            ),

            TableColumn(
                key="period_status",
                label="Data status",
                format="text",
            ),
        ],

        rows=rows,

        status=status,
        message=message,
    )


# PUBLIC FUNCTION: BUSINESS OVERVIEW

def build_business_overview(
    dataset: SalesDataset,
    period: Period = "monthly",
) -> BusinessOverviewResponse:

    # REUSE EXISTING ANALYTICS FUNCTIONS

    summary = build_sales_summary(
        dataset,
        period,
    )

    periods = summary["periods"]

    growth_rows = calculate_period_growth(
        periods
    )

    overall = calculate_overall_trend(
        periods
    )

    currency = summary["currency"]

    partial = (
        not summary["coverage_complete"]

        or summary["incomplete_periods"] > 0
    )

    available = any(
        row["revenue"] is not None
        for row in periods
    )

    # KPI 1: TOTAL HISTORICAL REVENUE

    total = _kpi(
        "total_revenue",

        (
            "Total revenue"
            if dataset.coverage_complete
            else "Recorded revenue"
        ),

        (
            summary["total_revenue"]
            if available else None
        ),

        currency,

        partial=not dataset.coverage_complete,

        subtitle=(
            f"{summary['coverage_start']} "
            f"to {summary['coverage_end']}"
        ),
    )

    # KPI 2: AVERAGE SALES

    period_names = {
        "daily": "daily",
        "weekly": "weekly",
        "monthly": "monthly",
        "yearly": "yearly",
    }

    average = _kpi(
        "average_sales",

        f"Average {period_names[period]} revenue",

        summary["average_sales"],

        currency,

        partial=partial,

        subtitle=(
            f"{summary['complete_periods']} "
            "complete periods"
        ),
    )

    # KPI 3: HIGHEST REVENUE PERIOD

    highest = _extreme_kpi(
        "highest_sales",

        "Highest revenue period",

        summary["highest_sales_periods"],

        currency,
        partial,
    )

    # KPI 4: LOWEST REVENUE PERIOD

    lowest = _extreme_kpi(
        "lowest_sales",

        "Lowest revenue period",

        summary["lowest_sales_periods"],

        currency,
        partial,
    )

    # KPI 5: OVERALL HISTORICAL GROWTH

    comparison_periods = [
        value

        for value in [
            overall["start_period"],
            overall["end_period"],
        ]

        if value is not None
    ]

    if overall["growth_percent"] is None:

        growth_subtitle = GROWTH_REASONS.get(
            overall["reason"],
            "Growth unavailable",
        )

    else:

        growth_subtitle = (
            f"{overall['start_period']} "
            f"to {overall['end_period']}"
        )

    growth = _kpi(
        "overall_growth",

        "Overall revenue growth",

        overall["growth_percent"],

        currency,

        percentage=True,

        partial=partial,

        subtitle=growth_subtitle,

        periods=comparison_periods,
    )

    # HISTORICAL COMPARISON TABLE

    table = _historical_table(
        growth_rows
    )

    warnings = []

    if not dataset.coverage_complete:

        warnings.append(
            "Historical coverage is incomplete. "
            "Revenue represents recorded data only."
        )

    if summary["incomplete_periods"] > 0:

        warnings.append(
            "Average, extreme and growth KPIs "
            "use eligible complete periods only."
        )

    return BusinessOverviewResponse(
        currency=currency,

        aggregation=period,

        coverage_complete=(
            dataset.coverage_complete
        ),

        kpis={
            card.kpi_id: card

            for card in [
                total,
                average,
                highest,
                lowest,
                growth,
            ]
        },

        tables={
            table.table_id: table
        },

        warnings=warnings,
    )