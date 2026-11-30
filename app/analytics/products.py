from decimal import Decimal, ROUND_HALF_UP, localcontext

from app.analytics.schemas import SalesDataset
from app.analytics.core import (
    ZERO,
    round_money,
    calculate_total_revenue
)


PERCENT_PRECISION = Decimal("0.01")


# CALCULATE REVENUE CONTRIBUTION

def calculate_revenue_share(
    revenue: Decimal,
    total_revenue: Decimal
) -> Decimal | None:

    if total_revenue <= 0:
        return None

    with localcontext() as context:
        context.prec = 40

        share = (
            revenue / total_revenue
        ) * Decimal("100")

        return share.quantize(
            PERCENT_PRECISION,
            rounding=ROUND_HALF_UP
        )


# GROUP SALES BY PRODUCT OR CATEGORY

def group_sales(
    dataset: SalesDataset,
    group_by: str
) -> dict:

    if group_by not in {"product", "category"}:
        raise ValueError("Unsupported grouping field")

    groups = {}

    unclassified_revenue = ZERO
    unclassified_records = 0

    total_revenue = calculate_total_revenue(dataset)

    with localcontext() as context:
        context.prec = 40

        for record in dataset.records:

            name = getattr(record, group_by)

            if name is None:

                unclassified_revenue += record.revenue
                unclassified_records += 1

                continue

            if name not in groups:

                groups[name] = {
                    "name": name,
                    "revenue": ZERO,
                    "quantity": 0,
                    "quantity_complete": True
                }

            group = groups[name]

            group["revenue"] += record.revenue

            if record.quantity is None:
                group["quantity_complete"] = False

            else:
                group["quantity"] += record.quantity

        results = []

        for group in groups.values():

            revenue = round_money(group["revenue"])

            quantity = (
                group["quantity"]
                if group["quantity_complete"]
                else None
            )

            results.append({
                "name": group["name"],
                "revenue": revenue,
                "net_quantity": quantity,
                "quantity_complete": group[
                    "quantity_complete"
                ],
                "revenue_share_percent": (
                    calculate_revenue_share(
                        revenue,
                        total_revenue
                    )
                    if dataset.coverage_complete
                    else None
                )
            })

        results.sort(
            key=lambda item: (
                -item["revenue"],
                item["name"].casefold(),
                item["name"]
            )
        )

        if not results:
            availability = "unavailable"

        elif (
            unclassified_records > 0
            or not dataset.coverage_complete
        ):
            availability = "partial"

        else:
            availability = "complete"

        return {
            "group_by": group_by,
            "availability": availability,
            "total_groups": len(results),
            "unclassified_records": unclassified_records,
            "unclassified_revenue": round_money(
                unclassified_revenue
            ),
            "classified_revenue": round_money(
                sum(
                    (item["revenue"] for item in results),
                    ZERO
                )
            ),
            "groups": results
        }


# HIGHEST AND LOWEST REVENUE GROUPS

def calculate_revenue_rankings(
    groups: list[dict]
) -> dict:

    if not groups:
        return {
            "highest_revenue": [],
            "lowest_revenue": []
        }

    highest = max(
        item["revenue"] for item in groups
    )

    lowest = min(
        item["revenue"] for item in groups
    )

    return {
        "highest_revenue": [
            item for item in groups
            if item["revenue"] == highest
        ],
        "lowest_revenue": [
            item for item in groups
            if item["revenue"] == lowest
        ]
    }


# PRODUCT RANKINGS BY NET QUANTITY

def calculate_quantity_rankings(
    groups: list[dict],
    classification_complete: bool
) -> dict:

    if not groups:

        return {
            "availability": "unavailable",
            "reason": "no_product_data",
            "best_selling": [],
            "lowest_selling": []
        }

    if (
        not classification_complete
        or any(
            item["net_quantity"] is None
            for item in groups
        )
    ):

        return {
            "availability": "unavailable",
            "reason": "incomplete_product_or_quantity_data",
            "best_selling": [],
            "lowest_selling": []
        }

    highest = max(
        item["net_quantity"] for item in groups
    )

    lowest = min(
        item["net_quantity"] for item in groups
    )

    return {
        "availability": "complete",
        "reason": None,
        "best_selling": [
            item for item in groups
            if item["net_quantity"] == highest
        ],
        "lowest_selling": [
            item for item in groups
            if item["net_quantity"] == lowest
        ]
    }


# PRODUCT PERFORMANCE ANALYTICS

def build_product_summary(
    dataset: SalesDataset
) -> dict:

    summary = group_sales(
        dataset,
        "product"
    )

    groups = summary["groups"]

    return {
        **summary,
        "revenue_rankings": calculate_revenue_rankings(
            groups
        ),
        "quantity_rankings": calculate_quantity_rankings(
            groups,
            summary["availability"] == "complete"
        )
    }


# CATEGORY PERFORMANCE ANALYTICS

def build_category_summary(
    dataset: SalesDataset
) -> dict:

    summary = group_sales(
        dataset,
        "category"
    )

    return {
        **summary,
        "revenue_rankings": calculate_revenue_rankings(
            summary["groups"]
        )
    }


# COMBINED PRODUCT AND CATEGORY REPORT

def build_product_category_summary(
    dataset: SalesDataset
) -> dict:

    return {
        "currency": dataset.currency,
        "coverage_complete": dataset.coverage_complete,
        "total_revenue": calculate_total_revenue(dataset),
        "products": build_product_summary(dataset),
        "categories": build_category_summary(dataset)
    }