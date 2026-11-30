from calendar import monthrange
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP, localcontext
from typing import Literal

from app.analytics.schemas import SalesDataset


Period = Literal["daily", "weekly", "monthly", "yearly"]

ZERO = Decimal("0.00")
MONEY_PRECISION = Decimal("0.01")

SUPPORTED_PERIODS = {
    "daily",
    "weekly",
    "monthly",
    "yearly"
}


# FINANCIAL ROUNDING

def round_money(value: Decimal) -> Decimal:
    return value.quantize(
        MONEY_PRECISION,
        rounding=ROUND_HALF_UP
    )


# TOTAL HISTORICAL REVENUE

def calculate_total_revenue(
    dataset: SalesDataset
) -> Decimal:

    with localcontext() as context:
        context.prec = 40

        total = sum(
            (record.revenue for record in dataset.records),
            ZERO
        )

        return round_money(total)


# PERIOD BOUNDARIES

def get_period_bounds(
    value: date,
    period: Period
) -> tuple[date, date]:

    if period == "daily":
        return value, value

    if period == "weekly":
        start = value - timedelta(days=value.weekday())
        end = start + timedelta(
            days=min(6, (date.max - start).days)
        )

        return start, end

    if period == "monthly":
        start = value.replace(day=1)

        last_day = monthrange(
            value.year,
            value.month
        )[1]

        end = value.replace(day=last_day)

        return start, end

    if period == "yearly":
        return (
            date(value.year, 1, 1),
            date(value.year, 12, 31)
        )

    raise ValueError("Unsupported aggregation period")


# PERIOD LABELS

def get_period_label(
    start: date,
    period: Period
) -> str:

    if period == "daily":
        return start.isoformat()

    if period == "weekly":
        iso_year, iso_week, _ = start.isocalendar()
        return f"{iso_year:04d}-W{iso_week:02d}"

    if period == "monthly":
        return f"{start.year:04d}-{start.month:02d}"

    if period == "yearly":
        return f"{start.year:04d}"

    raise ValueError("Unsupported aggregation period")


# PERIOD-WISE SALES AGGREGATION

def aggregate_sales(
    dataset: SalesDataset,
    period: Period
) -> list[dict]:

    if period not in SUPPORTED_PERIODS:
        raise ValueError("Unsupported aggregation period")

    grouped_revenue = {}

    with localcontext() as context:
        context.prec = 40

        for record in dataset.records:

            start, _ = get_period_bounds(
                record.date,
                period
            )

            grouped_revenue[start] = (
                grouped_revenue.get(start, ZERO)
                + record.revenue
            )

        results = []
        current = dataset.coverage_start

        while current <= dataset.coverage_end:

            start, end = get_period_bounds(
                current,
                period
            )

            has_records = start in grouped_revenue

            fully_covered = (
                dataset.coverage_start <= start
                and dataset.coverage_end >= end
            )

            is_complete = (
                dataset.coverage_complete
                and fully_covered
            )

            if has_records:
                revenue = round_money(
                    grouped_revenue[start]
                )

            elif dataset.coverage_complete:
                revenue = ZERO

            else:
                revenue = None

            results.append({
                "period": get_period_label(start, period),
                "period_start": start.isoformat(),
                "period_end": end.isoformat(),
                "revenue": revenue,
                "is_complete": is_complete,
                "has_records": has_records
            })

            if end >= dataset.coverage_end:
                break

            current = end + timedelta(days=1)

    return results


# AVERAGE REVENUE PER COMPLETE PERIOD

def calculate_average_sales(
    periods: list[dict]
) -> Decimal | None:

    eligible = [
        item["revenue"]
        for item in periods
        if item["is_complete"]
        and item["revenue"] is not None
    ]

    if not eligible:
        return None

    with localcontext() as context:
        context.prec = 40

        average = sum(eligible, ZERO) / len(eligible)

        return round_money(average)


# HIGHEST AND LOWEST SALES PERIODS

def calculate_sales_extremes(
    periods: list[dict]
) -> dict:

    eligible = [
        item
        for item in periods
        if item["is_complete"]
        and item["revenue"] is not None
    ]

    if not eligible:
        return {
            "highest_sales_periods": [],
            "lowest_sales_periods": []
        }

    highest = max(
        item["revenue"] for item in eligible
    )

    lowest = min(
        item["revenue"] for item in eligible
    )

    return {
        "highest_sales_periods": [
            item for item in eligible
            if item["revenue"] == highest
        ],
        "lowest_sales_periods": [
            item for item in eligible
            if item["revenue"] == lowest
        ]
    }


# COMBINED HISTORICAL SALES SUMMARY

def build_sales_summary(
    dataset: SalesDataset,
    period: Period
) -> dict:

    periods = aggregate_sales(dataset, period)

    extremes = calculate_sales_extremes(periods)

    return {
        "currency": dataset.currency,
        "aggregation": period,
        "coverage_start": dataset.coverage_start.isoformat(),
        "coverage_end": dataset.coverage_end.isoformat(),
        "coverage_complete": dataset.coverage_complete,
        "total_revenue": calculate_total_revenue(dataset),
        "average_sales": calculate_average_sales(periods),
        "complete_periods": sum(
            item["is_complete"] for item in periods
        ),
        "incomplete_periods": sum(
            not item["is_complete"] for item in periods
        ),
        "highest_sales_periods": extremes[
            "highest_sales_periods"
        ],
        "lowest_sales_periods": extremes[
            "lowest_sales_periods"
        ],
        "periods": periods
    }