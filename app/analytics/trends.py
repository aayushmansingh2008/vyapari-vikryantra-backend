from decimal import Decimal, ROUND_HALF_UP, localcontext

from app.analytics.schemas import SalesDataset

from app.analytics.core import (
    Period,
    aggregate_sales,
    build_sales_summary,
    round_money
)


PERCENT_PRECISION = Decimal("0.01")


# COMPARE TWO SALES PERIODS

def compare_periods(
    current: dict,
    previous: dict | None
) -> dict:

    result = {
        "comparison_period": (
            previous["period"]
            if previous is not None
            else None
        ),
        "absolute_change": None,
        "growth_percent": None,
        "trend": "unavailable",
        "reason": None
    }

    if previous is None:
        result["reason"] = "insufficient_history"
        return result

    current_revenue = current["revenue"]
    previous_revenue = previous["revenue"]

    if (
        current_revenue is None
        or previous_revenue is None
    ):
        result["reason"] = "missing_data"
        return result

    if (
        not current["is_complete"]
        or not previous["is_complete"]
    ):
        result["reason"] = "incomplete_period"
        return result

    with localcontext() as context:
        context.prec = 40

        change = current_revenue - previous_revenue

        result["absolute_change"] = round_money(change)

        if change > 0:
            result["trend"] = "increasing"

        elif change < 0:
            result["trend"] = "declining"

        else:
            result["trend"] = "stable"

        if previous_revenue == 0:
            result["reason"] = "zero_denominator"
            return result

        if previous_revenue < 0:
            result["reason"] = "negative_baseline"
            return result

        growth = (
            change / previous_revenue
        ) * Decimal("100")

        result["growth_percent"] = growth.quantize(
            PERCENT_PRECISION,
            rounding=ROUND_HALF_UP
        )

    return result


# CONSECUTIVE PERIOD COMPARISONS

def calculate_period_growth(
    periods: list[dict]
) -> list[dict]:

    results = []

    for index, current in enumerate(periods):

        previous = (
            periods[index - 1]
            if index > 0
            else None
        )

        comparison = compare_periods(
            current,
            previous
        )

        results.append({
            **current,
            **comparison
        })

    return results


# MONTH-OVER-MONTH ANALYSIS

def calculate_mom_growth(
    dataset: SalesDataset
) -> list[dict]:

    monthly_periods = aggregate_sales(
        dataset,
        "monthly"
    )

    return calculate_period_growth(
        monthly_periods
    )


# YEAR-OVER-YEAR MONTHLY ANALYSIS

def calculate_yoy_growth(
    dataset: SalesDataset
) -> list[dict]:

    monthly_periods = aggregate_sales(
        dataset,
        "monthly"
    )

    period_lookup = {
        item["period"]: item
        for item in monthly_periods
    }

    results = []

    for current in monthly_periods:

        year, month = current["period"].split("-")

        previous_label = (
            f"{int(year) - 1:04d}-{month}"
        )

        previous = period_lookup.get(
            previous_label
        )

        comparison = compare_periods(
            current,
            previous
        )

        results.append({
            **current,
            **comparison
        })

    return results


# OVERALL HISTORICAL TREND

def calculate_overall_trend(
    periods: list[dict]
) -> dict:

    complete_periods = [
        item
        for item in periods
        if item["is_complete"]
        and item["revenue"] is not None
    ]

    if len(complete_periods) < 2:

        return {
            "start_period": None,
            "end_period": None,
            "absolute_change": None,
            "growth_percent": None,
            "trend": "unavailable",
            "reason": "insufficient_history"
        }

    first = complete_periods[0]
    last = complete_periods[-1]

    comparison = compare_periods(
        last,
        first
    )

    return {
        "start_period": first["period"],
        "end_period": last["period"],
        "absolute_change": comparison["absolute_change"],
        "growth_percent": comparison["growth_percent"],
        "trend": comparison["trend"],
        "reason": comparison["reason"]
    }


# COMBINED HISTORICAL TREND REPORT

def build_trend_summary(
    dataset: SalesDataset,
    period: Period = "monthly"
) -> dict:

    summary = build_sales_summary(
        dataset,
        period
    )

    periods = summary["periods"]

    return {
        **summary,
        "period_growth": calculate_period_growth(
            periods
        ),
        "month_over_month": calculate_mom_growth(
            dataset
        ),
        "year_over_year": calculate_yoy_growth(
            dataset
        ),
        "overall_trend": calculate_overall_trend(
            periods
        )
    }