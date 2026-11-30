from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


# COMMON CHART RESPONSE

class ChartResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    chart_id: str
    title: str

    chart_type: Literal["line", "bar", "donut"]

    status: Literal["ok", "partial", "unavailable"]

    message: str | None = None

    data: list[dict[str, Any]] = Field(
        default_factory=list
    )

    layout: dict[str, Any]
    config: dict[str, Any]


# HISTORICAL VISUALIZATION RESPONSE

class HistoricalVisualizationResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    currency: str

    aggregation: Literal[
        "daily", "weekly", "monthly", "yearly"
    ]

    coverage_start: str
    coverage_end: str
    coverage_complete: bool

    charts: dict[str, ChartResponse]

    warnings: list[str] = Field(
        default_factory=list
    )


# BUSINESS KPI CARD

class KPICard(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kpi_id: str
    label: str

    value: str | None

    display_value: str

    unit: Literal["currency", "percent", "count"]

    status: Literal["ok", "partial", "unavailable"]

    direction: Literal[
        "positive", "negative", "neutral", "unavailable"
    ] = "neutral"

    color: str

    subtitle: str | None = None

    related_periods: list[str] = Field(
        default_factory=list
    )


# HISTORICAL TABLE COLUMN

class TableColumn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    key: str
    label: str

    format: Literal[
        "text", "currency", "percent", "integer"
    ]


# STRUCTURED BUSINESS TABLE

class BusinessTable(BaseModel):
    model_config = ConfigDict(extra="forbid")

    table_id: str
    title: str

    columns: list[TableColumn]

    rows: list[dict[str, Any]] = Field(
        default_factory=list
    )

    status: Literal["ok", "partial", "unavailable"]

    message: str | None = None


# PRODUCT AND CATEGORY VISUALIZATION RESPONSE

class PerformanceVisualizationResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    currency: str
    coverage_complete: bool

    charts: dict[str, ChartResponse]

    warnings: list[str] = Field(
        default_factory=list
    )


# KPI AND HISTORICAL TABLE RESPONSE

class BusinessOverviewResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    currency: str

    aggregation: Literal[
        "daily", "weekly", "monthly", "yearly"
    ]

    coverage_complete: bool

    kpis: dict[str, KPICard]

    tables: dict[str, BusinessTable]

    warnings: list[str] = Field(
        default_factory=list
    )

# COMPLETE VISUALIZATION DASHBOARD RESPONSE

class DashboardVisualizationResponse(BaseModel):

    model_config = ConfigDict(extra="forbid")

    currency: str

    aggregation: Literal[
        "daily", "weekly", "monthly", "yearly"
    ]

    coverage_start: str
    coverage_end: str
    coverage_complete: bool

    charts: dict[str, ChartResponse]

    kpis: dict[str, KPICard]

    tables: dict[str, BusinessTable]

    warnings: list[str] = Field(
        default_factory=list
    )