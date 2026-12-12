
from app.number_format import indian_number, indian_ticks
from datetime import date
from decimal import Decimal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)

from reportlab.platypus import (
    Paragraph,
    Spacer,
)

from app.visualization.schemas import ChartResponse

from app.reports.pdf import (
    create_table,
    money,
    safe_text,
)

from app.reports.excel import (
    write_cell,
    currency_format,
    DATE_FORMAT,
)

from openpyxl.chart import (
    LineChart,
    Reference,
)

from openpyxl.styles import (
    Font,
    PatternFill,
)


# TEMPORARY PREDICTION DATA CONTRACT

class ForecastPoint(BaseModel):

    model_config = ConfigDict(
        extra="forbid"
    )

    date: date

    predicted_revenue: Decimal = Field(
        max_digits=15,
        decimal_places=2,
        allow_inf_nan=False,
    )


class PredictionExportData(BaseModel):

    model_config = ConfigDict(
        extra="forbid"
    )

    currency: str = Field(
        pattern=r"^[A-Z]{3}$"
    )

    model_name: str = Field(
        min_length=1,
        max_length=100,
    )

    is_mock: bool = True

    historical: list[ForecastPoint] = Field(
        default_factory=list,
        max_length=1000,
    )

    forecasts: list[ForecastPoint] = Field(
        min_length=1,
        max_length=1000,
    )

    @model_validator(mode="after")
    def validate_forecasts(self):

        for points in (
            self.historical,
            self.forecasts,
        ):

            dates = [
                point.date
                for point in points
            ]

            if dates != sorted(set(dates)):

                raise ValueError(
                    "Dates must be unique "
                    "and chronological"
                )

        if self.historical:

            if (
                self.forecasts[0].date
                <= self.historical[-1].date
            ):

                raise ValueError(
                    "Forecasts must follow "
                    "historical data"
                )

        return self


# CLEAR DATA LABEL

def prediction_label(
    data: PredictionExportData,
):

    if data.is_mock:

        return (
            "MOCK DATA - Demonstration Only"
        )

    return "Model Forecast"


# SHARED FORECAST TABLE

def forecast_rows(
    data: PredictionExportData,
):

    return [
        (
            point.date,
            point.predicted_revenue,
        )
        for point in data.forecasts
    ]


# REUSABLE FORECAST CHART

def build_forecast_chart(
    data: PredictionExportData,
) -> ChartResponse:

    traces = []

    if data.historical:

        traces.append({
            "type": "scatter",
            "mode": "lines+markers",
            "name": "Historical",
            "x": [
                point.date.isoformat()
                for point in data.historical
            ],
            "y": [
                float(point.predicted_revenue)
                for point in data.historical
            ],
            "line": {
                "color": "#2563EB"
            },
        })

    traces.append({
        "type": "scatter",
        "mode": "lines+markers",
        "name": "Forecast",
        "x": [
            point.date.isoformat()
            for point in data.forecasts
        ],
        "y": [
            float(point.predicted_revenue)
            for point in data.forecasts
        ],
        "line": {
            "color": "#16A34A",
            "dash": "dash",
        },
    })

    title = (
        f"Sales Forecast | "
        f"{prediction_label(data)}"
    )

    indian_ticks_axis = {"title": data.currency}
    indian_ticks(indian_ticks_axis, [p.predicted_revenue for p in data.historical + data.forecasts])

    for trace in traces:
        trace["text"] = [indian_number(v) for v in trace["y"]]
        trace["hovertemplate"] = "%{x}<br>%{text}<extra>%{fullData.name}</extra>"

    return ChartResponse(
        chart_id="sales_forecast",
        title=title,
        chart_type="line",
        status="ok",
        message=prediction_label(data),
        data=traces,
        layout={
            "title": title,
            "xaxis": {
                "title": "Date"
            },
            "yaxis": indian_ticks_axis,
            "template": "plotly_white",
        },
        config={
            "displaylogo": False
        },
    )


# REUSABLE PDF FORECAST SECTION

def add_prediction_pdf_section(
    story,
    data,
    styles,
):

    story.append(
        Paragraph(
            "Sales Forecast",
            styles["ReportHeading"],
        )
    )

    story.append(
        Paragraph(
            safe_text(
                prediction_label(data)
            ),
            styles["ReportBody"],
        )
    )

    story.append(
        Paragraph(
            safe_text(
                f"Model: {data.model_name}"
            ),
            styles["ReportBody"],
        )
    )

    rows = [
        [
            forecast_date.isoformat(),
            money(value, data.currency),
        ]
        for forecast_date, value
        in forecast_rows(data)
    ]

    story.append(
        create_table(
            ["Forecast Date", "Predicted Revenue"],
            rows,
            styles,
        )
    )

    story.append(Spacer(1, 12))


# REUSABLE EXCEL FORECAST WORKSHEET

def add_prediction_excel_sheet(
    workbook,
    data,
):

    sheet = workbook.create_sheet(
        "Sales Forecast"
    )

    write_cell(
        sheet,
        1,
        1,
        prediction_label(data),
    )

    write_cell(
        sheet,
        2,
        1,
        data.model_name,
    )

    headers = [
        "Date",
        "Historical Revenue",
        "Predicted Revenue",
    ]

    for column, label in enumerate(
        headers,
        start=1,
    ):

        cell = write_cell(
            sheet,
            4,
            column,
            label,
        )

        cell.font = Font(
            bold=True,
            color="FFFFFF",
        )

        cell.fill = PatternFill(
            "solid",
            fgColor="142B49",
        )

    row = 5

    for point in data.historical:

        write_cell(
            sheet,
            row,
            1,
            point.date,
            DATE_FORMAT,
        )

        write_cell(
            sheet,
            row,
            2,
            point.predicted_revenue,
            currency_format(data.currency),
        )

        row += 1

    for point in data.forecasts:

        write_cell(
            sheet,
            row,
            1,
            point.date,
            DATE_FORMAT,
        )

        write_cell(
            sheet,
            row,
            3,
            point.predicted_revenue,
            currency_format(data.currency),
        )

        row += 1

    sheet.column_dimensions["A"].width = 25
    sheet.column_dimensions["B"].width = 25
    sheet.column_dimensions["C"].width = 25

    sheet.freeze_panes = "B5"

    sheet.auto_filter.ref = (
        f"A4:C{row - 1}"
    )

    chart = LineChart()

    chart.title = (
        f"Sales Forecast - "
        f"{prediction_label(data)}"
    )

    chart.width = 25
    chart.height = 13

    chart.add_data(
        Reference(
            sheet,
            min_col=2,
            max_col=3,
            min_row=4,
            max_row=row - 1,
        ),
        titles_from_data=True,
    )

    chart.set_categories(
        Reference(
            sheet,
            min_col=1,
            min_row=5,
            max_row=row - 1,
        )
    )

    chart.display_blanks = "gap"
    chart.y_axis.numFmt = currency_format(data.currency)

    chart.series[0].graphicalProperties.line.solidFill = (
        "2563EB"
    )

    chart.series[1].graphicalProperties.line.solidFill = (
        "16A34A"
    )

    chart.series[1].graphicalProperties.line.prstDash = (
        "dash"
    )

    sheet.add_chart(
        chart,
        "E4",
    )

    return sheet