
from datetime import date
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

from app.analytics.core import Period
from app.analytics.schemas import SalesDataset


# REPORT LIMITS

MAX_REPORT_RECORDS = 500000
MAX_REPORT_DAYS = 3660


# SUPPORTED REPORT SECTIONS

ReportSection = Literal[
    "summary",
    "historical",
    "growth",
    "products",
    "categories",
]


# SUPPORTED CHART IDENTIFIERS

ChartID = Literal[
    "historical_sales",
    "revenue_comparison",
    "growth_decline",
    "cumulative_revenue",
    "product_revenue",
    "product_quantity",
    "category_distribution",
]


# REPORT CUSTOMIZATION OPTIONS

class ReportOptions(BaseModel):

    model_config = ConfigDict(extra="forbid")

    title: str = Field(
        default="Business Performance Report",
        min_length=1,
        max_length=120,
    )

    business_name: str = Field(
        default="Business",
        min_length=1,
        max_length=100,
    )

    start_date: date | None = None
    end_date: date | None = None

    period: Period = "monthly"

    sections: list[ReportSection] = Field(
        default_factory=lambda: [
            "summary",
            "historical",
            "growth",
            "products",
            "categories",
        ],
        min_length=1,
        max_length=5,
    )

    charts: list[ChartID] = Field(
        default_factory=lambda: [
            "historical_sales",
            "revenue_comparison",
            "growth_decline",
            "cumulative_revenue",
            "product_revenue",
            "category_distribution",
        ],
        max_length=7,
    )

    @field_validator("title", "business_name")
    @classmethod
    def validate_text(cls, value: str) -> str:

        value = value.strip()

        if not value:
            raise ValueError("Value cannot be blank")

        if any(ord(char) < 32 for char in value):
            raise ValueError("Control characters are not allowed")

        return value

    @field_validator("sections", "charts")
    @classmethod
    def validate_unique_items(cls, value):

        if len(value) != len(set(value)):
            raise ValueError("Duplicate selections are not allowed")

        return value

    @model_validator(mode="after")
    def validate_dates(self):

        if (
            self.start_date is not None
            and self.end_date is not None
            and self.start_date > self.end_date
        ):
            raise ValueError(
                "Start date cannot be after end date"
            )

        return self


# COMPLETE REPORT REQUEST

class ReportRequest(BaseModel):

    model_config = ConfigDict(extra="forbid")

    dataset: SalesDataset

    options: ReportOptions = Field(
        default_factory=ReportOptions
    )

    @model_validator(mode="after")
    def validate_report(self):

        if len(self.dataset.records) > MAX_REPORT_RECORDS:
            raise ValueError(
                f"Maximum {MAX_REPORT_RECORDS} records allowed"
            )

        start = (
            self.options.start_date
            or self.dataset.coverage_start
        )

        end = (
            self.options.end_date
            or self.dataset.coverage_end
        )

        if start > end:
            raise ValueError("Invalid reporting period")

        if (
            start < self.dataset.coverage_start
            or end > self.dataset.coverage_end
        ):
            raise ValueError(
                "Reporting period must be within dataset coverage"
            )

        if (end - start).days + 1 > MAX_REPORT_DAYS:
            raise ValueError("Reporting period is too large")

        return self


# INDIVIDUAL CHART EXPORT REQUEST

class ChartExportRequest(ReportRequest):

    chart_id: ChartID
