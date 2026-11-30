"""Protected APIs for business data visualization."""

from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    Query,
    Response,
)

from app.analytics.core import Period
from app.analytics.schemas import SalesDataset

from app.dependencies import get_current_user
from app.models import User

from app.visualization.historical import (
    build_historical_visualizations,
)

from app.visualization.performance import (
    build_performance_visualizations,
    build_business_overview,
)

from app.visualization.schemas import (
    HistoricalVisualizationResponse,
    PerformanceVisualizationResponse,
    DashboardVisualizationResponse,
)


# VISUALIZATION ROUTER

router = APIRouter(
    prefix="/visualization",
    tags=["Business Visualization"],
)


# AUTHENTICATED CUSTOMER

CurrentUser = Annotated[
    User,
    Depends(get_current_user),
]


# SUPPORTED AGGREGATION PERIODS

AggregationPeriod = Annotated[
    Period,
    Query(
        description="Sales aggregation period"
    ),
]


# ENDPOINT 1: HISTORICAL VISUALIZATIONS

@router.post(
    "/historical",
    response_model=HistoricalVisualizationResponse,
)
def historical_visualizations(
    dataset: SalesDataset,
    response: Response,
    current_user: CurrentUser,
    period: AggregationPeriod = "monthly",
):

    # Prevent caching of confidential business data.

    response.headers["Cache-Control"] = "no-store"

    return build_historical_visualizations(
        dataset,
        period,
    )


# ENDPOINT 2: PRODUCT AND CATEGORY VISUALIZATIONS

@router.post(
    "/performance",
    response_model=PerformanceVisualizationResponse,
)
def performance_visualizations(
    dataset: SalesDataset,
    response: Response,
    current_user: CurrentUser,
):

    response.headers["Cache-Control"] = "no-store"

    return build_performance_visualizations(
        dataset
    )


# ENDPOINT 3: COMPLETE BUSINESS DASHBOARD

@router.post(
    "/dashboard",
    response_model=DashboardVisualizationResponse,
)
def business_dashboard(
    dataset: SalesDataset,
    response: Response,
    current_user: CurrentUser,
    period: AggregationPeriod = "monthly",
):

    response.headers["Cache-Control"] = "no-store"

    # Generate historical charts.

    historical = build_historical_visualizations(
        dataset,
        period,
    )

    # Generate product and category charts.

    performance = build_performance_visualizations(
        dataset
    )

    # Generate KPI cards and historical tables.

    overview = build_business_overview(
        dataset,
        period,
    )

    # Combine chart configurations.

    charts = {
        **historical.charts,
        **performance.charts,
    }

    # Combine warnings and remove exact duplicates
    # while preserving their original order.

    warnings = list(
        dict.fromkeys(
            historical.warnings
            + performance.warnings
            + overview.warnings
        )
    )

    return DashboardVisualizationResponse(
        currency=historical.currency,

        aggregation=period,

        coverage_start=(
            dataset.coverage_start.isoformat()
        ),

        coverage_end=(
            dataset.coverage_end.isoformat()
        ),

        coverage_complete=(
            dataset.coverage_complete
        ),

        charts=charts,

        kpis=overview.kpis,

        tables=overview.tables,

        warnings=warnings,
    )