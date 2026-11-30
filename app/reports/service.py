from dataclasses import dataclass
from datetime import datetime, timezone

from app.analytics.schemas import SalesDataset
from app.analytics.trends import build_trend_summary
from app.analytics.products import (
    build_product_category_summary,
)
from app.visualization.historical import (
    build_historical_visualizations,
)
from app.visualization.performance import (
    build_performance_visualizations,
    build_business_overview,
)
from app.visualization.schemas import (
    BusinessOverviewResponse,
    ChartResponse,
)
from app.reports.schemas import (
    ReportOptions,
    ReportRequest,
)


@dataclass
class ReportData:

    dataset: SalesDataset
    options: ReportOptions
    generated_at: datetime

    sales: dict
    performance: dict
    overview: BusinessOverviewResponse

    charts: dict[str, ChartResponse]
    warnings: list[str]


def filter_dataset(
    request: ReportRequest,
) -> SalesDataset:

    source = request.dataset

    start = (
        request.options.start_date
        or source.coverage_start
    )

    end = (
        request.options.end_date
        or source.coverage_end
    )

    records = [
        record
        for record in source.records
        if start <= record.date <= end
    ]

    return SalesDataset(
        currency=source.currency,
        coverage_start=start,
        coverage_end=end,
        coverage_complete=source.coverage_complete,
        records=records,
    )


def prepare_report_data(
    request: ReportRequest,
) -> ReportData:

    dataset = filter_dataset(request)
    options = request.options

    sales = build_trend_summary(
        dataset,
        options.period,
    )

    performance = build_product_category_summary(
        dataset
    )

    overview = build_business_overview(
        dataset,
        options.period,
    )

    historical = build_historical_visualizations(
        dataset,
        options.period,
    )

    product_charts = build_performance_visualizations(
        dataset
    )

    available_charts = {
        **historical.charts,
        **product_charts.charts,
    }

    selected_charts = {
        chart_id: available_charts[chart_id]
        for chart_id in options.charts
    }

    warnings = list(
        dict.fromkeys(
            overview.warnings
            + historical.warnings
            + product_charts.warnings
        )
    )

    return ReportData(
        dataset=dataset,
        options=options,
        generated_at=datetime.now(timezone.utc),
        sales=sales,
        performance=performance,
        overview=overview,
        charts=selected_charts,
        warnings=warnings,
    )