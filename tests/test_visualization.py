from decimal import Decimal
import json

import pytest

from app.analytics.core import build_sales_summary
from app.analytics.schemas import SalesDataset
from app.analytics.trends import calculate_period_growth
from app.analytics.products import build_product_category_summary

from app.visualization.historical import (
    build_historical_visualizations,
)

from app.visualization.styles import COLORS


# CONTROLLED TEST DATASET

@pytest.fixture
def dataset():

    return SalesDataset.model_validate({
        "currency": "INR",
        "coverage_start": "2025-01-01",
        "coverage_end": "2025-03-31",
        "coverage_complete": True,

        "records": [
            {
                "date": "2025-03-20",
                "revenue": "18000.00",
            },
            {
                "date": "2025-01-10",
                "revenue": "15000.00",
            },
            {
                "date": "2025-02-15",
                "revenue": "20000.00",
            },
        ],
    })


def charts(dataset, period="monthly"):

    return build_historical_visualizations(
        dataset,
        period,
    ).charts


# TEST ALL FOUR AGGREGATION PERIODS

@pytest.mark.parametrize(
    "period",
    ["daily", "weekly", "monthly", "yearly"],
)
def test_matches_engine(dataset, period):

    summary = build_sales_summary(dataset, period)

    rows = summary["periods"]

    result = charts(dataset, period)

    for key in (
        "historical_sales",
        "revenue_comparison",
    ):

        trace = result[key].data[0]

        assert trace["x"] == [
            r["period"] for r in rows
        ]

        assert trace["y"] == [
            float(r["revenue"])
            if r["revenue"] is not None
            else None
            for r in rows
        ]

        assert [
            r[0] for r in trace["customdata"]
        ] == [
            str(r["revenue"])
            if r["revenue"] is not None
            else None
            for r in rows
        ]

    growth = calculate_period_growth(rows)

    assert result["growth_decline"].data[0]["y"] == [
        float(r["growth_percent"])
        if r["growth_percent"] is not None
        else None
        for r in growth
    ]

    final_total = result[
        "cumulative_revenue"
    ].data[0]["customdata"][-1][0]

    assert Decimal(final_total) == summary["total_revenue"]


# TEST KNOWN EXPECTED VALUES

def test_sample_values(dataset):

    result = charts(dataset)

    assert result["historical_sales"].data[0]["y"] == [
        15000, 20000, 18000
    ]

    assert result["growth_decline"].data[0]["y"] == [
        None, 33.33, -10
    ]

    assert result["cumulative_revenue"].data[0]["y"] == [
        15000, 35000, 53000
    ]

    assert result[
        "revenue_comparison"
    ].data[0]["marker"]["color"] == [
        COLORS["low"],
        COLORS["high"],
        COLORS["revenue"],
    ]

    assert result[
        "growth_decline"
    ].data[0]["marker"]["color"] == [
        COLORS["neutral"],
        COLORS["positive"],
        COLORS["negative"],
    ]


# DATASET HELPER

def make_dataset(dataset, records, complete=True):

    return SalesDataset.model_validate({
        **dataset.model_dump(),
        "records": records,
        "coverage_complete": complete,
    })


# TEST EMPTY DATASET WITH COMPLETE COVERAGE

def test_empty_complete(dataset):

    result = charts(
        make_dataset(dataset, [])
    )

    assert result["historical_sales"].data[0]["y"] == [
        0, 0, 0
    ]

    assert result["growth_decline"].status == "unavailable"

    assert result["cumulative_revenue"].data[0]["y"] == [
        0, 0, 0
    ]


# TEST EMPTY DATASET WITH INCOMPLETE COVERAGE

def test_empty_incomplete(dataset):

    result = charts(
        make_dataset(dataset, [], False)
    )

    assert all(
        c.status == "unavailable"
        for c in result.values()
    )

    assert result["historical_sales"].data[0]["y"] == [
        None, None, None
    ]


# TEST MISSING HISTORICAL PERIOD

def test_missing_period(dataset):

    result = charts(
        make_dataset(
            dataset,
            [
                dataset.records[0],
                dataset.records[1],
            ],
            False,
        )
    )

    assert result["historical_sales"].data[0]["y"] == [
        15000, None, 18000
    ]

    assert result[
        "historical_sales"
    ].data[0]["connectgaps"] is False

    assert result["cumulative_revenue"].data[0]["y"] == [
        15000, None, 33000
    ]

    assert "Recorded" in result["cumulative_revenue"].title

    assert result["growth_decline"].status == "unavailable"


# TEST ZERO AND NEGATIVE BASELINES

def test_zero_and_negative_baselines(dataset):

    result = charts(
        make_dataset(dataset, [
            {
                "date": "2025-01-01",
                "revenue": "0",
            },
            {
                "date": "2025-02-01",
                "revenue": "-100",
            },
            {
                "date": "2025-03-01",
                "revenue": "50",
            },
        ])
    )

    trace = result["growth_decline"].data[0]

    assert trace["y"] == [
        None, None, None
    ]

    assert "zero" in trace["customdata"][1][1]

    assert "negative" in trace["customdata"][2][1]

    assert result["cumulative_revenue"].data[0]["y"] == [
        0, -100, -50
    ]


# TEST STABLE REVENUE

def test_stable_growth(dataset):

    result = charts(
        make_dataset(dataset, [
            {
                "date": "2025-01-01",
                "revenue": "10",
            },
            {
                "date": "2025-02-01",
                "revenue": "10",
            },
            {
                "date": "2025-03-01",
                "revenue": "10",
            },
        ])
    )

    assert result["growth_decline"].data[0]["y"] == [
        None, 0, 0
    ]

    assert result[
        "growth_decline"
    ].data[0]["marker"]["color"] == [
        COLORS["neutral"]
    ] * 3


# TEST INCOMPLETE PERIOD BOUNDARIES

def test_partial_boundary(dataset):

    adjusted = SalesDataset.model_validate({
        **dataset.model_dump(),
        "coverage_start": "2025-01-05",
    })

    result = charts(adjusted)

    assert result["historical_sales"].status == "partial"

    assert result[
        "historical_sales"
    ].data[0]["marker"]["symbol"][0] == "circle-open"

    assert result["growth_decline"].data[0]["y"] == [
        None, None, -10
    ]


# TEST LARGE FINANCIAL VALUES

def test_exact_large_money(dataset):

    result = charts(
        make_dataset(dataset, [{
            "date": "2025-01-01",
            "revenue": "9999999999999999.99",
        }])
    )

    assert result[
        "historical_sales"
    ].data[0]["customdata"][0][0] == (
        "9999999999999999.99"
    )

    assert result[
        "cumulative_revenue"
    ].data[0]["customdata"][-1][0] == (
        "9999999999999999.99"
    )


# TEST JSON SERIALIZATION AND CHART CONFIGURATION

def test_json_and_rendering_config(dataset):

    payload = build_historical_visualizations(
        dataset
    ).model_dump(mode="json")

    json.dumps(payload, allow_nan=False)

    assert payload["currency"] == "INR"

    for chart in payload["charts"].values():

        assert chart["config"]["responsive"] is True

        assert chart["layout"]["xaxis"]["type"] == "category"

        assert chart["layout"]["yaxis"]["rangemode"] == "tozero"

        assert chart["data"][0]["type"] in {
            "scatter",
            "bar",
        }

        from app.analytics.products import (
    build_product_category_summary,
)

from app.analytics.trends import (
    calculate_overall_trend,
)

from app.visualization.performance import (
    build_performance_visualizations,
    build_business_overview,
)


# CONTROLLED PRODUCT AND CATEGORY DATASET

@pytest.fixture
def performance_dataset():

    return SalesDataset.model_validate({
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
                "quantity": 1,
            },
            {
                "date": "2025-02-15",
                "revenue": "20000.00",
                "product": "Monitor",
                "category": "Electronics",
                "quantity": 4,
            },
            {
                "date": "2025-03-20",
                "revenue": "18000.00",
                "product": "Chair",
                "category": "Furniture",
                "quantity": 6,
            },
        ],
    })


# HELPER FUNCTION

def performance_charts(dataset):

    return build_performance_visualizations(
        dataset
    ).charts


# TEST 1: PRODUCT REVENUE ACCURACY

def test_product_revenue_chart(
    performance_dataset,
):

    result = performance_charts(
        performance_dataset
    )

    trace = result["product_revenue"].data[0]

    assert trace["y"] == [
        "Monitor",
        "Chair",
        "Laptop",
    ]

    assert trace["x"] == [
        20000,
        18000,
        15000,
    ]

    assert trace["marker"]["color"] == [
        COLORS["high"],
        COLORS["revenue"],
        COLORS["low"],
    ]

    assert trace["orientation"] == "h"


# TEST 2: PRODUCT QUANTITY RANKINGS

def test_product_quantity_chart(
    performance_dataset,
):

    result = performance_charts(
        performance_dataset
    )

    trace = result["product_quantity"].data[0]

    assert trace["y"] == [
        "Chair",
        "Monitor",
        "Laptop",
    ]

    assert trace["x"] == [6, 4, 1]

    assert trace["customdata"][0][2] == (
        "Best-selling"
    )

    assert trace["customdata"][-1][2] == (
        "Lowest-selling"
    )


# TEST 3: CATEGORY DONUT ACCURACY

def test_category_donut(
    performance_dataset,
):

    result = performance_charts(
        performance_dataset
    )

    chart = result["category_distribution"]

    assert chart.chart_type == "donut"

    assert chart.status == "ok"

    trace = chart.data[0]

    assert trace["type"] == "pie"

    assert trace["labels"] == [
        "Electronics",
        "Furniture",
    ]

    assert trace["values"] == [
        35000,
        18000,
    ]

    assert trace["text"] == [
        "66.04%",
        "33.96%",
    ]

    assert trace["hole"] == 0.65


# TEST 4: NEGATIVE CATEGORY REVENUE

def test_negative_category_fallback(
    performance_dataset,
):

    adjusted = make_dataset(
        performance_dataset,
        [
            {
                "date": "2025-01-10",
                "revenue": "1000",
                "category": "Electronics",
            },
            {
                "date": "2025-02-10",
                "revenue": "-200",
                "category": "Furniture",
            },
        ],
    )

    chart = performance_charts(
        adjusted
    )["category_distribution"]

    assert chart.chart_type == "bar"

    assert chart.data[0]["x"] == [
        1000,
        -200,
    ]


# TEST 5: ZERO CATEGORY TOTAL

def test_zero_category_fallback(
    performance_dataset,
):

    adjusted = make_dataset(
        performance_dataset,
        [{
            "date": "2025-01-10",
            "revenue": "0",
            "category": "Electronics",
        }],
    )

    chart = performance_charts(
        adjusted
    )["category_distribution"]

    assert chart.chart_type == "bar"

    assert chart.data[0]["x"] == [0]


# TEST 6: INCOMPLETE CATEGORY CLASSIFICATION

def test_partial_category_data(
    performance_dataset,
):

    adjusted = make_dataset(
        performance_dataset,
        [
            {
                "date": "2025-01-10",
                "revenue": "100",
                "category": "Electronics",
            },
            {
                "date": "2025-02-10",
                "revenue": "50",
            },
        ],
    )

    chart = performance_charts(
        adjusted
    )["category_distribution"]

    assert chart.chart_type == "bar"

    assert chart.status == "partial"

    assert "unclassified" in chart.message

    assert chart.data[0]["x"] == [100]


# TEST 7: MISSING QUANTITY INFORMATION

def test_missing_quantity(
    performance_dataset,
):

    adjusted = make_dataset(
        performance_dataset,
        [{
            "date": "2025-01-10",
            "revenue": "100",
            "product": "Laptop",
        }],
    )

    result = performance_charts(
        adjusted
    )

    assert result["product_revenue"].status == "ok"

    assert result["product_quantity"].status == (
        "unavailable"
    )

    assert result["product_quantity"].data == []


# TEST 8: EMPTY PRODUCT AND CATEGORY DATA

def test_empty_performance(
    performance_dataset,
):

    adjusted = make_dataset(
        performance_dataset,
        [],
    )

    result = performance_charts(
        adjusted
    )

    assert all(
        chart.status == "unavailable"
        for chart in result.values()
    )

    assert all(
        chart.data == []
        for chart in result.values()
    )


# TEST 9: INCOMPLETE HISTORICAL COVERAGE

def test_incomplete_performance_coverage(
    performance_dataset,
):

    adjusted = make_dataset(
        performance_dataset,

        performance_dataset.records,

        False,
    )

    result = build_performance_visualizations(
        adjusted
    )

    assert result.coverage_complete is False

    assert result.charts[
        "product_revenue"
    ].status == "partial"

    assert result.charts[
        "product_quantity"
    ].status == "unavailable"

    assert result.charts[
        "category_distribution"
    ].chart_type == "bar"

    assert result.warnings


# TEST 10: ALL FIVE KPI VALUES

def test_business_kpis(
    performance_dataset,
):

    result = build_business_overview(
        performance_dataset
    )

    kpis = result.kpis

    assert len(kpis) == 5

    assert kpis["total_revenue"].value == (
        "53000.00"
    )

    assert kpis["average_sales"].value == (
        "17666.67"
    )

    assert kpis["highest_sales"].value == (
        "20000.00"
    )

    assert kpis["highest_sales"].related_periods == [
        "2025-02",
    ]

    assert kpis["lowest_sales"].value == (
        "15000.00"
    )

    assert kpis["lowest_sales"].related_periods == [
        "2025-01",
    ]

    assert kpis["overall_growth"].value == (
        "20.00"
    )

    assert kpis[
        "overall_growth"
    ].display_value == "+20.00%"

    assert kpis[
        "overall_growth"
    ].direction == "positive"


# TEST 11: HISTORICAL COMPARISON TABLE

def test_historical_comparison_table(
    performance_dataset,
):

    result = build_business_overview(
        performance_dataset
    )

    table = result.tables[
        "historical_comparison"
    ]

    rows = table.rows

    assert len(rows) == 3

    assert [
        row["period"]
        for row in rows
    ] == [
        "2025-01",
        "2025-02",
        "2025-03",
    ]

    assert [
        row["revenue"]
        for row in rows
    ] == [
        "15000.00",
        "20000.00",
        "18000.00",
    ]

    assert [
        row["growth_percent"]
        for row in rows
    ] == [
        None,
        "33.33",
        "-10.00",
    ]

    assert rows[0]["growth_display"] == "N/A"

    assert rows[1]["growth_color"] == (
        COLORS["positive"]
    )

    assert rows[2]["growth_color"] == (
        COLORS["negative"]
    )


# TEST 12: KPI ACCURACY AGAINST ANALYTICS

def test_kpis_match_existing_engine(
    performance_dataset,
):

    for period in [
        "daily",
        "weekly",
        "monthly",
        "yearly",
    ]:

        summary = build_sales_summary(
            performance_dataset,
            period,
        )

        trend = calculate_overall_trend(
            summary["periods"]
        )

        result = build_business_overview(
            performance_dataset,
            period,
        )

        assert Decimal(
            result.kpis["total_revenue"].value
        ) == summary["total_revenue"]

        average = result.kpis[
            "average_sales"
        ].value

        expected_average = summary["average_sales"]

        assert (
            Decimal(average)
            if average is not None
            else None
        ) == expected_average

        growth = result.kpis[
            "overall_growth"
        ].value

        assert (
            Decimal(growth)
            if growth is not None
            else None
        ) == trend["growth_percent"]


# TEST 13: TIED HIGHEST AND LOWEST PERIODS

def test_kpi_tied_periods(
    performance_dataset,
):

    adjusted = make_dataset(
        performance_dataset,
        [
            {
                "date": "2025-01-10",
                "revenue": "100",
            },
            {
                "date": "2025-02-10",
                "revenue": "100",
            },
            {
                "date": "2025-03-10",
                "revenue": "100",
            },
        ],
    )

    kpis = build_business_overview(
        adjusted
    ).kpis

    assert kpis[
        "highest_sales"
    ].related_periods == [
        "2025-01",
        "2025-02",
        "2025-03",
    ]

    assert kpis[
        "lowest_sales"
    ].related_periods == [
        "2025-01",
        "2025-02",
        "2025-03",
    ]

    assert kpis[
        "overall_growth"
    ].value == "0.00"

    assert kpis[
        "overall_growth"
    ].direction == "neutral"


# TEST 14: EMPTY INCOMPLETE OVERVIEW

def test_unavailable_business_overview(
    performance_dataset,
):

    adjusted = make_dataset(
        performance_dataset,
        [],
        False,
    )

    result = build_business_overview(
        adjusted
    )

    assert all(
        card.status == "unavailable"
        for card in result.kpis.values()
    )

    assert all(
        card.value is None
        for card in result.kpis.values()
    )

    assert result.tables[
        "historical_comparison"
    ].status == "unavailable"


# TEST 15: SERIALIZATION AND REVENUE ACCURACY

def test_performance_json_accuracy(
    performance_dataset,
):

    summary = build_product_category_summary(
        performance_dataset
    )

    performance = build_performance_visualizations(
        performance_dataset
    )

    overview = build_business_overview(
        performance_dataset
    )

    product_trace = performance.charts[
        "product_revenue"
    ].data[0]

    category_trace = performance.charts[
        "category_distribution"
    ].data[0]

    product_total = sum(
        Decimal(row[0])

        for row in product_trace["customdata"]
    )

    category_total = sum(
        Decimal(row[0])

        for row in category_trace["customdata"]
    )

    assert product_total == summary["total_revenue"]

    assert category_total == summary["total_revenue"]

    assert Decimal(
        overview.kpis["total_revenue"].value
    ) == summary["total_revenue"]

    json.dumps(
        performance.model_dump(mode="json"),
        allow_nan=False,
    )

    json.dumps(
        overview.model_dump(mode="json"),
        allow_nan=False,
    )

    for chart in performance.charts.values():

        assert chart.config["responsive"] is True

# VISUALIZATION API INTEGRATION TESTS

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.database import Base, get_db
from app.models import UserSession
from app.rate_limit import limiter
from app.main import app, TRUSTED_ORIGINS


VISUALIZATION_ENDPOINTS = [
    "/visualization/historical",
    "/visualization/performance",
    "/visualization/dashboard",
]


# ISOLATED TEST DATABASE AND API CLIENT

@pytest.fixture
def visualization_api(tmp_path):

    database_file = (
        tmp_path / "test_visualization_api.db"
    )

    engine = create_engine(
        f"sqlite:///{database_file}",

        connect_args={
            "check_same_thread": False
        },
    )

    Base.metadata.create_all(bind=engine)

    TestingSession = sessionmaker(
        bind=engine,

        expire_on_commit=False,
    )

    def override_get_db():

        with TestingSession() as db:

            yield db

    original_overrides = (
        app.dependency_overrides.copy()
    )

    previous_limiter_state = limiter.enabled

    app.dependency_overrides[get_db] = (
        override_get_db
    )

    # Disable shared rate limiting during these
    # isolated functional tests only.

    limiter.enabled = False

    origin = sorted(TRUSTED_ORIGINS)[0]

    try:

        with TestClient(
            app,

            base_url=origin,

            headers={
                "Origin": origin
            },
        ) as api:

            yield api, TestingSession

    finally:

        app.dependency_overrides.clear()

        app.dependency_overrides.update(
            original_overrides
        )

        limiter.enabled = previous_limiter_state

        engine.dispose()


# HELPER: REGISTER AND LOGIN A REAL TEST CUSTOMER

def login_visualization_customer(
    api,
    username="visualization_customer",
):

    credentials = {
        "username": username,
        "password": "SecureTest123!",
    }

    registration = api.post(
        "/auth/register",
        json=credentials,
    )

    assert registration.status_code == 201

    login = api.post(
        "/auth/login",
        json=credentials,
    )

    assert login.status_code == 200

    assert "session_token" in api.cookies


# AUTHENTICATED API CLIENT

@pytest.fixture
def authenticated_visualization_api(
    visualization_api,
):

    api, _ = visualization_api

    login_visualization_customer(api)

    return api


# TEST 1-3: REJECT UNAUTHENTICATED REQUESTS

@pytest.mark.parametrize(
    "endpoint",
    VISUALIZATION_ENDPOINTS,
)
def test_visualization_unauthenticated(
    visualization_api,
    performance_dataset,
    endpoint,
):

    api, _ = visualization_api

    response = api.post(
        endpoint,

        json=performance_dataset.model_dump(
            mode="json"
        ),
    )

    assert response.status_code == 401


# TEST 4-6: ALLOW AUTHENTICATED REQUESTS

@pytest.mark.parametrize(
    "endpoint",
    VISUALIZATION_ENDPOINTS,
)
def test_visualization_authenticated(
    authenticated_visualization_api,
    performance_dataset,
    endpoint,
):

    response = (
        authenticated_visualization_api.post(
            endpoint,

            json=performance_dataset.model_dump(
                mode="json"
            ),
        )
    )

    assert response.status_code == 200

    assert response.headers[
        "cache-control"
    ] == "no-store"

    result = response.json()

    assert result["currency"] == "INR"

    assert result["coverage_complete"] is True

    expected_counts = {
        "/visualization/historical": 4,
        "/visualization/performance": 3,
        "/visualization/dashboard": 7,
    }

    assert len(result["charts"]) == (
        expected_counts[endpoint]
    )

    for chart in result["charts"].values():

        assert chart["config"]["responsive"]

        assert "data" in chart

        assert "layout" in chart


# TEST 7: COMPLETE DASHBOARD RESPONSE

def test_complete_dashboard_api(
    authenticated_visualization_api,
    performance_dataset,
):

    response = (
        authenticated_visualization_api.post(
            "/visualization/dashboard",

            json=performance_dataset.model_dump(
                mode="json"
            ),
        )
    )

    assert response.status_code == 200

    result = response.json()

    assert set(result["charts"]) == {
        "historical_sales",
        "revenue_comparison",
        "growth_decline",
        "cumulative_revenue",
        "product_revenue",
        "product_quantity",
        "category_distribution",
    }

    assert len(result["kpis"]) == 5

    assert result["kpis"][
        "total_revenue"
    ]["value"] == "53000.00"

    assert result["kpis"][
        "average_sales"
    ]["value"] == "17666.67"

    assert result["kpis"][
        "overall_growth"
    ]["value"] == "20.00"

    assert len(
        result["tables"][
            "historical_comparison"
        ]["rows"]
    ) == 3

    assert result["charts"][
        "cumulative_revenue"
    ]["data"][0]["y"][-1] == 53000

    assert result["aggregation"] == "monthly"


# TEST 8-11: ALL AGGREGATION PERIODS

@pytest.mark.parametrize(
    "period",
    ["daily", "weekly", "monthly", "yearly"],
)
def test_dashboard_aggregation(
    authenticated_visualization_api,
    performance_dataset,
    period,
):

    response = (
        authenticated_visualization_api.post(
            "/visualization/dashboard",

            params={
                "period": period
            },

            json=performance_dataset.model_dump(
                mode="json"
            ),
        )
    )

    assert response.status_code == 200

    result = response.json()

    assert result["aggregation"] == period

    expected = build_historical_visualizations(
        performance_dataset,
        period,
    )

    assert result["charts"][
        "historical_sales"
    ] == expected.charts[
        "historical_sales"
    ].model_dump(mode="json")

    assert result["kpis"][
        "total_revenue"
    ]["value"] == "53000.00"


# TEST 12-14: INVALID DATASET REJECTION

@pytest.mark.parametrize(
    "endpoint",
    VISUALIZATION_ENDPOINTS,
)
def test_visualization_invalid_data(
    authenticated_visualization_api,
    performance_dataset,
    endpoint,
):

    payload = performance_dataset.model_dump(
        mode="json"
    )

    payload["records"][0]["revenue"] = "invalid"

    response = (
        authenticated_visualization_api.post(
            endpoint,

            json=payload,
        )
    )

    assert response.status_code == 422


# TEST 15-16: INVALID AGGREGATION REJECTION

@pytest.mark.parametrize(
    "endpoint",
    [
        "/visualization/historical",
        "/visualization/dashboard",
    ],
)
def test_visualization_invalid_period(
    authenticated_visualization_api,
    performance_dataset,
    endpoint,
):

    response = (
        authenticated_visualization_api.post(
            endpoint,

            params={
                "period": "invalid"
            },

            json=performance_dataset.model_dump(
                mode="json"
            ),
        )
    )

    assert response.status_code == 422


# TEST 17-19: CSRF PROTECTION

@pytest.mark.parametrize(
    "endpoint",
    VISUALIZATION_ENDPOINTS,
)
def test_visualization_csrf(
    authenticated_visualization_api,
    performance_dataset,
    endpoint,
):

    response = (
        authenticated_visualization_api.post(
            endpoint,

            json=performance_dataset.model_dump(
                mode="json"
            ),

            headers={
                "Origin": "https://untrusted.example"
            },
        )
    )

    assert response.status_code == 403


# TEST 20: LOGOUT INVALIDATES DASHBOARD ACCESS

def test_dashboard_after_logout(
    authenticated_visualization_api,
    performance_dataset,
):

    api = authenticated_visualization_api

    logout = api.post("/auth/logout")

    assert logout.status_code == 200

    response = api.post(
        "/visualization/dashboard",

        json=performance_dataset.model_dump(
            mode="json"
        ),
    )

    assert response.status_code == 401


# TEST 21: EXPIRED SESSION REJECTION

def test_dashboard_expired_session(
    visualization_api,
    performance_dataset,
):

    api, TestingSession = visualization_api

    login_visualization_customer(api)

    with TestingSession() as db:

        session = db.scalar(
            select(UserSession)
        )

        assert session is not None

        session.expires_at = (
            datetime.now(timezone.utc)
            - timedelta(hours=1)
        )

        db.commit()

    response = api.post(
        "/visualization/dashboard",

        json=performance_dataset.model_dump(
            mode="json"
        ),
    )

    assert response.status_code == 401


# TEST 22: REQUEST DATA ISOLATION

def test_dashboard_customer_isolation(
    visualization_api,
    performance_dataset,
):

    api, _ = visualization_api

    login_visualization_customer(
        api,
        "visual_customer_one",
    )

    first = api.post(
        "/visualization/dashboard",

        json=performance_dataset.model_dump(
            mode="json"
        ),
    )

    assert first.status_code == 200

    assert first.json()["kpis"][
        "total_revenue"
    ]["value"] == "53000.00"

    assert api.post(
        "/auth/logout"
    ).status_code == 200

    login_visualization_customer(
        api,
        "visual_customer_two",
    )

    second_dataset = make_dataset(
        performance_dataset,
        [{
            "date": "2025-01-10",
            "revenue": "100.00",
            "product": "Keyboard",
            "category": "Accessories",
            "quantity": 1,
        }],
    )

    second = api.post(
        "/visualization/dashboard",

        json=second_dataset.model_dump(
            mode="json"
        ),
    )

    assert second.status_code == 200

    result = second.json()

    assert result["kpis"][
        "total_revenue"
    ]["value"] == "100.00"

    assert result["charts"][
        "product_revenue"
    ]["data"][0]["y"] == ["Keyboard"]

    assert result["charts"][
        "cumulative_revenue"
    ]["data"][0]["y"][-1] == 100