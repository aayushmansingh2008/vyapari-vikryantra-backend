from datetime import date as Date
from decimal import Decimal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)


# INDIVIDUAL SALES RECORD

class SalesRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    date: Date

    revenue: Decimal = Field(
        max_digits=18,
        decimal_places=2,
        allow_inf_nan=False
    )

    product: str | None = Field(
        default=None,
        min_length=1,
        max_length=200
    )

    category: str | None = Field(
        default=None,
        min_length=1,
        max_length=200
    )

    quantity: int | None = Field(
        default=None,
        strict=True
    )

    @field_validator("product", "category", mode="before")
    @classmethod
    def validate_text(cls, value):
        if isinstance(value, str):
            value = value.strip()

            if not value:
                raise ValueError("Value cannot be blank")

        return value

    @field_validator("revenue", mode="before")
    @classmethod
    def validate_revenue(cls, value):
        if isinstance(value, (float, bool)):
            raise ValueError(
                "Revenue must be a decimal string, "
                "integer or Decimal"
            )

        return value


# STANDARDIZED SALES DATASET

class SalesDataset(BaseModel):
    model_config = ConfigDict(extra="forbid")

    currency: str = Field(
        pattern=r"^[A-Z]{3}$"
    )

    coverage_start: Date
    coverage_end: Date
    coverage_complete: bool = Field(strict=True)

    records: list[SalesRecord]

    @field_validator("currency", mode="before")
    @classmethod
    def normalize_currency(cls, value):
        if isinstance(value, str):
            return value.strip().upper()

        return value

    @model_validator(mode="after")
    def validate_dataset(self):
        if self.coverage_start > self.coverage_end:
            raise ValueError(
                "Coverage start cannot be after coverage end"
            )

        for record in self.records:
            if not (
                self.coverage_start
                <= record.date
                <= self.coverage_end
            ):
                raise ValueError(
                    f"Record date {record.date} "
                    "is outside dataset coverage"
                )

        return self