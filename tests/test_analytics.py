from decimal import Decimal
from types import SimpleNamespace

import pytest

from pydantic import ValidationError
from fastapi.testclient import TestClient

from app.analytics.schemas import SalesDataset

from app.analytics.core import (
    aggregate_sales,
    calculate_total_revenue,
    build_sales_summary
)

from app.analytics.trends import (
    compare_periods,
    calculate_mom_growth,
    calculate_yoy_growth,
    build_trend_summary
)

from app.analytics.products import (
    build_product_summary,
    build_category_summary
)


# CONTROLLED SAMPLE DATASET

@pytest.fixture
def sample():
    return {
        "currency": "INR",
        "coverage_start": "2025-01-01",
        "coverage_end": "2025-03-31",
        "coverage_complete": True,
        "records": [
            {
                "date": "2025-01-10",
                "revenue": "15000.00",
                "product": "Laptop",
                "category": "Electronics",
                "quantity": 1
            },
            {
                "date": "2025-02-15",
                "revenue": "20000.00",
                "product": "Monitor",
                "category": "Electronics",
                "quantity": 4
            },
            {
                "date": "2025-03-20",
                "revenue": "18000.00",
                "product": "Chair",
                "category": "Furniture",
                "quantity": 6
            }
        ]
    }


@pytest.fixture
def dataset(sample):
    return SalesDataset.model_validate(sample)


# DATA VALIDATION TESTS

@pytest.mark.parametrize(
    "revenue",
    ["invalid", "NaN", "Infinity", "10.123", 10.5, True]
)
def test_invalid_revenue(sample, revenue):
    sample["records"][0]["revenue"] = revenue

    with pytest.raises(ValidationError):
        SalesDataset.model_validate(sample)


def test_invalid_coverage(sample):
    sample["coverage_end"] = "2024-12-31"

    with pytest.raises(ValidationError):
        SalesDataset.model_validate(sample)


def test_date_outside_coverage(sample):
    sample["records"][0]["date"] = "2024-01-01"

    with pytest.raises(ValidationError):
        SalesDataset.model_validate(sample)


# CORE ANALYTICS TESTS

def test_total_revenue(dataset):
    assert calculate_total_revenue(dataset) == Decimal("53000.00")


def test_monthly_summary(dataset):
    result = build_sales_summary(dataset, "monthly")

    assert result["average_sales"] == Decimal("17666.67")
    assert result["complete_periods"] == 3

    assert (
        result["highest_sales_periods"][0]["period"]
        == "2025-02"
    )

    assert (
        result["lowest_sales_periods"][0]["period"]
        == "2025-01"
    )


@pytest.mark.parametrize(
    "period",
    ["daily", "weekly", "monthly", "yearly"]
)
def test_aggregation_reconciliation(dataset, period):
    result = aggregate_sales(dataset, period)

    total = sum(item["revenue"] for item in result)

    assert total == Decimal("53000.00")


def test_returns(sample):
    sample["records"].append({
        "date": "2025-03-25",
        "revenue": "-3000.00"
    })

    dataset = SalesDataset.model_validate(sample)

    assert calculate_total_revenue(dataset) == Decimal("50000.00")


def test_confirmed_zero_sales(sample):
    sample["records"] = []

    dataset = SalesDataset.model_validate(sample)
    result = build_sales_summary(dataset, "monthly")

    assert result["total_revenue"] == Decimal("0.00")
    assert result["average_sales"] == Decimal("0.00")
    assert len(result["highest_sales_periods"]) == 3
    assert len(result["lowest_sales_periods"]) == 3


def test_missing_data(sample):
    sample["coverage_complete"] = False
    sample["records"].pop(1)

    dataset = SalesDataset.model_validate(sample)
    result = build_sales_summary(dataset, "monthly")

    assert result["periods"][1]["revenue"] is None
    assert result["average_sales"] is None


def test_incomplete_month(sample):
    sample["coverage_end"] = "2025-03-25"

    dataset = SalesDataset.model_validate(sample)
    result = build_sales_summary(dataset, "monthly")

    assert result["periods"][-1]["is_complete"] is False
    assert result["average_sales"] == Decimal("17500.00")


def test_leap_year(sample):
    sample["coverage_start"] = "2024-02-01"
    sample["coverage_end"] = "2024-02-29"

    sample["records"] = [
        {
            "date": "2024-02-29",
            "revenue": "100.00"
        }
    ]

    dataset = SalesDataset.model_validate(sample)

    assert len(aggregate_sales(dataset, "daily")) == 29

    monthly = aggregate_sales(dataset, "monthly")

    assert monthly[0]["is_complete"] is True
    assert monthly[0]["revenue"] == Decimal("100.00")


# GROWTH AND TREND TESTS

def test_month_over_month(dataset):
    result = calculate_mom_growth(dataset)

    assert result[0]["growth_percent"] is None
    assert result[1]["growth_percent"] == Decimal("33.33")
    assert result[2]["growth_percent"] == Decimal("-10.00")


def test_overall_trend(dataset):
    result = build_trend_summary(dataset)

    assert (
        result["overall_trend"]["growth_percent"]
        == Decimal("20.00")
    )


@pytest.mark.parametrize(
    "baseline, current, growth, trend, reason",
    [
        ("100", "150", "50.00", "increasing", None),
        ("100", "50", "-50.00", "declining", None),
        ("100", "0", "-100.00", "declining", None),
        ("100", "100", "0.00", "stable", None),
        ("0", "100", None, "increasing", "zero_denominator"),
        ("-100", "100", None, "increasing", "negative_baseline")
    ]
)
def test_growth_edge_cases(
    baseline, current, growth, trend, reason
):
    previous_period = {
        "period": "2025-01",
        "revenue": Decimal(baseline),
        "is_complete": True
    }

    current_period = {
        "period": "2025-02",
        "revenue": Decimal(current),
        "is_complete": True
    }

    result = compare_periods(
        current_period,
        previous_period
    )

    expected = Decimal(growth) if growth is not None else None

    assert result["growth_percent"] == expected
    assert result["trend"] == trend
    assert result["reason"] == reason


def test_incomplete_period_growth(sample):
    sample["coverage_end"] = "2025-03-25"

    dataset = SalesDataset.model_validate(sample)
    result = calculate_mom_growth(dataset)

    assert result[-1]["growth_percent"] is None
    assert result[-1]["reason"] == "incomplete_period"


def test_insufficient_yoy_history(dataset):
    result = calculate_yoy_growth(dataset)

    assert all(
        item["growth_percent"] is None
        for item in result
    )


def test_year_over_year(sample):
    sample["coverage_start"] = "2024-01-01"

    sample["records"].append({
        "date": "2024-01-10",
        "revenue": "10000.00"
    })

    dataset = SalesDataset.model_validate(sample)

    result = calculate_yoy_growth(dataset)

    january = next(
        item for item in result
        if item["period"] == "2025-01"
    )

    assert january["growth_percent"] == Decimal("50.00")


# PRODUCT AND CATEGORY TESTS

def test_product_rankings(dataset):
    result = build_product_summary(dataset)

    assert result["availability"] == "complete"

    assert (
        result["revenue_rankings"]["highest_revenue"][0]["name"]
        == "Monitor"
    )

    assert (
        result["revenue_rankings"]["lowest_revenue"][0]["name"]
        == "Laptop"
    )

    assert (
        result["quantity_rankings"]["best_selling"][0]["name"]
        == "Chair"
    )


def test_category_revenue(dataset):
    result = build_category_summary(dataset)

    assert result["groups"][0]["name"] == "Electronics"
    assert result["groups"][0]["revenue"] == Decimal("35000.00")
    assert result["groups"][1]["revenue"] == Decimal("18000.00")


def test_missing_products(sample):
    del sample["records"][0]["product"]

    dataset = SalesDataset.model_validate(sample)
    result = build_product_summary(dataset)

    assert result["availability"] == "partial"
    assert result["unclassified_revenue"] == Decimal("15000.00")


def test_missing_quantity(sample):
    del sample["records"][0]["quantity"]

    dataset = SalesDataset.model_validate(sample)
    result = build_product_summary(dataset)

    assert result["quantity_rankings"]["availability"] == "unavailable"


def test_unavailable_product_data(sample):
    sample["records"] = [
        {
            "date": "2025-01-10",
            "revenue": "100.00"
        }
    ]

    dataset = SalesDataset.model_validate(sample)

    assert build_product_summary(dataset)["availability"] == "unavailable"
    assert build_category_summary(dataset)["availability"] == "unavailable"


# API TEST CONFIGURATION

ENDPOINTS = [
    "/analytics/summary",
    "/analytics/trends",
    "/analytics/products",
    "/analytics/report"
]


@pytest.fixture
def api_client():
    from app.main import app, TRUSTED_ORIGINS

    origin = sorted(TRUSTED_ORIGINS)[0]

    with TestClient(
        app,
        base_url=origin,
        headers={"Origin": origin}
    ) as client:
        yield client


@pytest.fixture
def authenticated_client(api_client):
    from app.main import app
    from app.dependencies import get_current_user

    original_overrides = app.dependency_overrides.copy()

    app.dependency_overrides[get_current_user] = (
        lambda: SimpleNamespace(
            id=1,
            username="analytics_test_user"
        )
    )

    try:
        yield api_client

    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(original_overrides)


# API SECURITY AND RESPONSE TESTS

@pytest.mark.parametrize("endpoint", ENDPOINTS)
def test_unauthenticated_access(api_client, sample, endpoint):
    response = api_client.post(endpoint, json=sample)

    assert response.status_code == 401


@pytest.mark.parametrize("endpoint", ENDPOINTS)
def test_authenticated_access(
    authenticated_client, sample, endpoint
):
    response = authenticated_client.post(
        endpoint,
        json=sample
    )

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"

    result = response.json()

    assert result["currency"] == "INR"

    if endpoint == "/analytics/report":
        assert (
            result["sales_analysis"]["total_revenue"]
            == "53000.00"
        )

        assert (
            result["product_analysis"]["total_revenue"]
            == "53000.00"
        )

    else:
        assert result["total_revenue"] == "53000.00"


def test_api_financial_precision(authenticated_client, sample):
    response = authenticated_client.post(
        "/analytics/trends",
        json=sample
    )

    assert response.status_code == 200

    result = response.json()

    assert result["average_sales"] == "17666.67"
    assert result["month_over_month"][1]["growth_percent"] == "33.33"


def test_invalid_api_payload(authenticated_client, sample):
    sample["records"][0]["revenue"] = "invalid"

    response = authenticated_client.post(
        "/analytics/summary",
        json=sample
    )

    assert response.status_code == 422


def test_invalid_aggregation(authenticated_client, sample):
    response = authenticated_client.post(
        "/analytics/summary?period=invalid",
        json=sample
    )

    assert response.status_code == 422


def test_csrf_protection(authenticated_client, sample):
    response = authenticated_client.post(
        "/analytics/summary",
        json=sample,
        headers={"Origin": "https://untrusted.example"}
    )

    assert response.status_code == 403


def test_request_data_isolation(authenticated_client, sample):
    from app.main import app
    from app.dependencies import get_current_user

    first = authenticated_client.post(
        "/analytics/summary",
        json=sample
    )

    assert first.status_code == 200
    assert first.json()["total_revenue"] == "53000.00"

    app.dependency_overrides[get_current_user] = (
        lambda: SimpleNamespace(
            id=2,
            username="second_test_user"
        )
    )

    sample["records"] = [
        {
            "date": "2025-01-10",
            "revenue": "100.00"
        }
    ]

    second = authenticated_client.post(
        "/analytics/summary",
        json=sample
    )

    assert second.status_code == 200
    assert second.json()["total_revenue"] == "100.00"