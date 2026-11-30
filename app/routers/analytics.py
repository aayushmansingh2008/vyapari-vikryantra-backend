from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse

from app.analytics.schemas import SalesDataset

from app.analytics.core import (
    Period,
    build_sales_summary
)

from app.analytics.trends import (
    build_trend_summary
)

from app.analytics.products import (
    build_product_category_summary
)

from app.dependencies import get_current_user
from app.models import User


# ANALYTICS ROUTER

router = APIRouter(
    prefix="/analytics",
    tags=["Historical Sales Analytics"]
)


# AUTHENTICATED CUSTOMER

CurrentUser = Annotated[
    User,
    Depends(get_current_user)
]


# SUPPORTED AGGREGATION PERIOD

AggregationPeriod = Annotated[
    Period,
    Query(description="Sales aggregation period")
]


# STRUCTURED JSON RESPONSE

def analytics_response(data: dict) -> JSONResponse:

    encoded_data = jsonable_encoder(
        data,
        custom_encoder={
            Decimal: lambda value: format(value, "f")
        }
    )

    return JSONResponse(
        content=encoded_data,
        headers={
            "Cache-Control": "no-store"
        }
    )


# CORE HISTORICAL SALES SUMMARY

@router.post("/summary")
def historical_sales_summary(
    dataset: SalesDataset,
    current_user: CurrentUser,
    period: AggregationPeriod = "monthly"
):

    result = build_sales_summary(
        dataset,
        period
    )

    return analytics_response(result)


# SALES GROWTH AND TREND ANALYSIS

@router.post("/trends")
def historical_sales_trends(
    dataset: SalesDataset,
    current_user: CurrentUser,
    period: AggregationPeriod = "monthly"
):

    result = build_trend_summary(
        dataset,
        period
    )

    return analytics_response(result)


# PRODUCT AND CATEGORY ANALYTICS

@router.post("/products")
def historical_product_analytics(
    dataset: SalesDataset,
    current_user: CurrentUser
):

    result = build_product_category_summary(
        dataset
    )

    return analytics_response(result)


# COMBINED HISTORICAL ANALYTICS REPORT

@router.post("/report")
def historical_analytics_report(
    dataset: SalesDataset,
    current_user: CurrentUser,
    period: AggregationPeriod = "monthly"
):

    sales_analysis = build_trend_summary(
        dataset,
        period
    )

    product_analysis = build_product_category_summary(
        dataset
    )

    result = {
        "currency": dataset.currency,
        "coverage_start": dataset.coverage_start.isoformat(),
        "coverage_end": dataset.coverage_end.isoformat(),
        "coverage_complete": dataset.coverage_complete,
        "sales_analysis": sales_analysis,
        "product_analysis": product_analysis
    }

    return analytics_response(result)