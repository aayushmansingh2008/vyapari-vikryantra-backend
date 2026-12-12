
from datetime import date
from decimal import Decimal
from io import BytesIO
import re

from openpyxl import Workbook
from openpyxl.chart import (
    BarChart,
    LineChart,
    DoughnutChart,
    Reference,
)
from openpyxl.styles import (
    Font,
    PatternFill,
    Alignment,
)
from openpyxl.formatting.rule import CellIsRule
from openpyxl.utils import get_column_letter

from app.reports.service import ReportData


# DESIGN CONSTANTS

NAVY = "142B49"
BLUE = "2563EB"
WHITE = "FFFFFF"
LIGHT = "F1F5F9"
SLATE = "475569"
GREEN = "15803D"
RED = "DC2626"

PERCENT_FORMAT = "[$-en-IN]#,##,##0.00%;[Red][$-en-IN]-#,##,##0.00%"
DATE_FORMAT = "dd mmm yyyy"
INTEGER_FORMAT = "[$-en-IN]#,##,##0"

HEADER_ROW = 8
DATA_START = HEADER_ROW + 1

MAX_CHART_POINTS = 30

INVALID_XML = re.compile(
    r"[\x00-\x08\x0B\x0C\x0E-\x1F]"
)


# SAFE EXCEL CELL VALUES

def write_cell(
    worksheet,
    row,
    column,
    value,
    number_format=None,
):

    cell = worksheet.cell(
        row=row,
        column=column,
    )

    if isinstance(value, str):

        value = INVALID_XML.sub("", value)

        cell.value = value[:32767]

        # Prevent spreadsheet formula injection.
        cell.data_type = "s"

    elif isinstance(value, Decimal):

        if not value.is_finite():
            raise ValueError("Invalid numerical value")

        digits = len(
            value.normalize().as_tuple().digits
        )

        if digits > 15:
            raise ValueError(
                "Value exceeds Excel numerical precision"
            )

        cell.value = float(value)

    elif (
        isinstance(value, int)
        and not isinstance(value, bool)
    ):

        if len(str(abs(value))) > 15:
            raise ValueError(
                "Integer exceeds Excel numerical precision"
            )

        cell.value = value

    else:

        cell.value = value

    if number_format:
        cell.number_format = number_format

    return cell


def currency_format(currency):

    return (
        f'[$-en-IN]"{currency}" #,##,##0.00;'
        f'[Red][$-en-IN]"{currency}" -#,##,##0.00'
    )


def excel_percentage(value):

    if value is None:
        return None

    return Decimal(str(value)) / Decimal("100")


# WORKSHEET DESIGN

def create_sheet(
    workbook,
    report,
    name,
    columns,
):

    sheet = workbook.create_sheet(name)

    sheet.sheet_view.showGridLines = False
    sheet.sheet_properties.pageSetUpPr.fitToPage = True
    sheet.sheet_properties.tabColor = BLUE

    last_column = len(columns)

    sheet.merge_cells(
        start_row=1,
        start_column=1,
        end_row=1,
        end_column=last_column,
    )

    title = write_cell(
        sheet,
        1,
        1,
        report.options.title,
    )

    title.font = Font(
        name="Calibri",
        size=19,
        bold=True,
        color=WHITE,
    )

    for cell in sheet[1][:last_column]:

        cell.fill = PatternFill(
            "solid",
            fgColor=NAVY,
        )

    sheet.row_dimensions[1].height = 34

    metadata = [
        (
            "Business",
            report.options.business_name,
        ),
        (
            "Reporting start",
            report.dataset.coverage_start,
        ),
        (
            "Reporting end",
            report.dataset.coverage_end,
        ),
        (
            "Aggregation",
            report.options.period.capitalize(),
        ),
        (
            "Generated (UTC)",
            report.generated_at.strftime(
                "%d %b %Y, %H:%M"
            ),
        ),
    ]

    for row_number, (label, value) in enumerate(
        metadata,
        start=2,
    ):

        label_cell = write_cell(
            sheet,
            row_number,
            1,
            label,
        )

        label_cell.font = Font(
            bold=True,
            color=SLATE,
        )

        write_cell(
            sheet,
            row_number,
            2,
            value,
            DATE_FORMAT
            if isinstance(value, date)
            else None,
        )

    for index, (label, width) in enumerate(
        columns,
        start=1,
    ):

        cell = write_cell(
            sheet,
            HEADER_ROW,
            index,
            label,
        )

        cell.font = Font(
            bold=True,
            color=WHITE,
        )

        cell.fill = PatternFill(
            "solid",
            fgColor=NAVY,
        )

        cell.alignment = Alignment(
            vertical="center",
            wrap_text=True,
        )

        sheet.column_dimensions[
            get_column_letter(index)
        ].width = width

    sheet.row_dimensions[HEADER_ROW].height = 30

    sheet.freeze_panes = f"B{DATA_START}"

    return sheet


# WRITE FORMATTED TABLES

def write_table(
    sheet,
    rows,
    formats=None,
):

    formats = formats or {}

    for row_index, values in enumerate(
        rows,
        start=DATA_START,
    ):

        for column_index, value in enumerate(
            values,
            start=1,
        ):

            cell = write_cell(
                sheet,
                row_index,
                column_index,
                value,
                formats.get(column_index),
            )

            cell.font = Font(
                name="Calibri",
                size=11,
                color=NAVY,
            )

            cell.alignment = Alignment(
                vertical="center",
                wrap_text=True,
            )

            if row_index % 2 == 1:

                cell.fill = PatternFill(
                    "solid",
                    fgColor=LIGHT,
                )

        sheet.row_dimensions[row_index].height = 23

    if rows:

        last_row = DATA_START + len(rows) - 1

        last_column = get_column_letter(
            len(rows[0])
        )

        sheet.auto_filter.ref = (
            f"A{HEADER_ROW}:"
            f"{last_column}{last_row}"
        )

    else:

        write_cell(
            sheet,
            DATA_START,
            1,
            "No data available",
        )


# CONDITIONAL GROWTH FORMATTING

def format_growth(
    sheet,
    column,
    row_count,
):

    if row_count == 0:
        return

    last_row = DATA_START + row_count - 1

    cell_range = (
        f"{column}{DATA_START}:"
        f"{column}{last_row}"
    )

    sheet.conditional_formatting.add(
        cell_range,
        CellIsRule(
            operator="greaterThan",
            formula=["0"],
            font=Font(color=GREEN),
            fill=PatternFill(
                "solid",
                fgColor="DCFCE7",
            ),
        ),
    )

    sheet.conditional_formatting.add(
        cell_range,
        CellIsRule(
            operator="lessThan",
            formula=["0"],
            font=Font(color=RED),
            fill=PatternFill(
                "solid",
                fgColor="FEE2E2",
            ),
        ),
    )


# REUSABLE NATIVE EXCEL CHARTS

def add_chart(
    sheet,
    title,
    chart_type,
    category_column,
    value_column,
    row_count,
    anchor,
    y_title=None,
    limit=None,
):

    if row_count == 0:
        return

    count = (
        min(row_count, limit)
        if limit is not None
        else row_count
    )

    last_row = DATA_START + count - 1

    values = [
        sheet.cell(row, value_column).value
        for row in range(
            DATA_START,
            last_row + 1,
        )
    ]

    if not any(
        isinstance(value, (int, float))
        for value in values
    ):
        return

    if chart_type == "line":

        chart = LineChart()

    elif chart_type == "bar":

        chart = BarChart()
        chart.type = "col"

    elif chart_type == "donut":

        # Donut charts cannot meaningfully
        # represent negative revenue.
        if (
            any(
                value is None or value < 0
                for value in values
            )
            or sum(values) <= 0
        ):
            return

        chart = DoughnutChart()
        chart.holeSize = 55

    else:

        raise ValueError(
            "Unsupported Excel chart type"
        )

    chart.title = title
    chart.style = 10
    chart.width = 24
    chart.height = 12

    categories = Reference(
        sheet,
        min_col=category_column,
        min_row=DATA_START,
        max_row=last_row,
    )

    data = Reference(
        sheet,
        min_col=value_column,
        min_row=HEADER_ROW,
        max_row=last_row,
    )

    chart.add_data(
        data,
        titles_from_data=True,
    )

    chart.set_categories(categories)

    if chart_type != "donut":

        chart.y_axis.title = y_title
        chart.y_axis.numFmt = next((sheet.cell(r, value_column).number_format for r in range(DATA_START, last_row + 1) if sheet.cell(r, value_column).value is not None), INTEGER_FORMAT)
        chart.legend = None
        chart.display_blanks = "gap"

        if chart_type == "line":

            series = chart.series[0]

            series.graphicalProperties.line.solidFill = BLUE

            series.marker.symbol = "circle"
            series.marker.size = 5

        else:

            chart.series[0].graphicalProperties.solidFill = BLUE

    sheet.add_chart(chart, anchor)


# EXECUTIVE SUMMARY WORKSHEET

def build_summary_sheet(workbook, report):

    sheet = create_sheet(
        workbook,
        report,
        "Executive Summary",
        [
            ("Metric", 34),
            ("Value", 26),
            ("Details", 48),
            ("Status", 18),
        ],
    )

    rows = []

    for card in report.overview.kpis.values():

        value = (
            Decimal(card.value)
            if card.value is not None
            else None
        )

        if card.unit == "percent":
            value = excel_percentage(value)

        rows.append([
            card.label,
            value,
            card.subtitle or "",
            card.status,
        ])

    write_table(sheet, rows)

    for row, card in enumerate(
        report.overview.kpis.values(),
        start=DATA_START,
    ):

        cell = sheet.cell(row, 2)

        if card.unit == "currency":

            cell.number_format = currency_format(
                report.dataset.currency
            )

        elif card.unit == "percent":

            cell.number_format = PERCENT_FORMAT

        else:

            cell.number_format = INTEGER_FORMAT

        cell.font = Font(
            bold=True,
            size=12,
            color=NAVY,
        )

    if report.warnings:

        warning_row = DATA_START + len(rows) + 2

        heading = write_cell(
            sheet,
            warning_row,
            1,
            "Data Quality Notes",
        )

        heading.font = Font(
            bold=True,
            color=NAVY,
            size=13,
        )

        for offset, warning in enumerate(
            report.warnings,
            start=1,
        ):

            row = warning_row + offset

            sheet.merge_cells(
                start_row=row,
                start_column=1,
                end_row=row,
                end_column=4,
            )

            cell = write_cell(
                sheet,
                row,
                1,
                warning,
            )

            cell.alignment = Alignment(
                wrap_text=True
            )

            sheet.row_dimensions[row].height = 40


# HISTORICAL SALES WORKSHEET

def build_historical_sheet(workbook, report):

    sheet = create_sheet(
        workbook,
        report,
        "Historical Sales",
        [
            ("Period", 20),
            ("Period Start", 20),
            ("Period End", 20),
            ("Revenue", 24),
            ("Coverage", 18),
        ],
    )

    rows = [
        [
            item["period"],
            date.fromisoformat(
                item["period_start"]
            ),
            date.fromisoformat(
                item["period_end"]
            ),
            item["revenue"],
            (
                "Complete"
                if item["is_complete"]
                else "Incomplete"
            ),
        ]
        for item in report.sales["periods"]
    ]

    write_table(
        sheet,
        rows,
        {
            2: DATE_FORMAT,
            3: DATE_FORMAT,
            4: currency_format(
                report.dataset.currency
            ),
        },
    )

    if "historical_sales" in report.charts:

        add_chart(
            sheet,
            "Historical Sales Revenue",
            "line",
            1,
            4,
            len(rows),
            "G8",
            report.dataset.currency,
        )

    if "revenue_comparison" in report.charts:

        add_chart(
            sheet,
            "Revenue by Period",
            "bar",
            1,
            4,
            len(rows),
            "G33",
            report.dataset.currency,
        )

    if "cumulative_revenue" in report.charts:

        chart = report.charts[
            "cumulative_revenue"
        ]

        if chart.status != "unavailable":

            trace = chart.data[0]

            labels = trace.get("x", [])
            values = trace.get("y", [])

            write_cell(
                sheet,
                HEADER_ROW,
                18,
                "Period",
            )

            write_cell(
                sheet,
                HEADER_ROW,
                19,
                "Cumulative Revenue",
            )

            for row, (label, value) in enumerate(
                zip(labels, values),
                start=DATA_START,
            ):

                write_cell(
                    sheet,
                    row,
                    18,
                    str(label),
                )

                write_cell(
                    sheet,
                    row,
                    19,
                    (
                        Decimal(str(value))
                        if value is not None
                        else None
                    ),
                    currency_format(
                        report.dataset.currency
                    ),
                )

            sheet.column_dimensions["R"].width = 20
            sheet.column_dimensions["S"].width = 25

            add_chart(
                sheet,
                "Cumulative Revenue",
                "line",
                18,
                19,
                len(values),
                "G58",
                report.dataset.currency,
            )


# GROWTH AND DECLINE WORKSHEET

def build_growth_sheet(workbook, report):

    sheet = create_sheet(
        workbook,
        report,
        "Growth & Decline",
        [
            ("Period", 20),
            ("Previous Period", 22),
            ("Revenue", 24),
            ("Absolute Change", 24),
            ("Growth", 18),
            ("Trend", 18),
            ("Reason", 28),
        ],
    )

    rows = [
        [
            item["period"],
            item["comparison_period"],
            item["revenue"],
            item["absolute_change"],
            excel_percentage(
                item["growth_percent"]
            ),
            item["trend"],
            item["reason"],
        ]
        for item in report.sales["period_growth"]
    ]

    money = currency_format(
        report.dataset.currency
    )

    write_table(
        sheet,
        rows,
        {
            3: money,
            4: money,
            5: PERCENT_FORMAT,
        },
    )

    format_growth(
        sheet,
        "E",
        len(rows),
    )

    if "growth_decline" in report.charts:

        add_chart(
            sheet,
            "Growth and Decline",
            "bar",
            1,
            5,
            len(rows),
            "I8",
            "Growth",
        )

        if sheet._charts:

            sheet._charts[-1].y_axis.numFmt = PERCENT_FORMAT


# PRODUCT AND CATEGORY WORKSHEETS

def build_group_sheet(
    workbook,
    report,
    group,
):

    is_product = group == "products"

    name = (
        "Product Performance"
        if is_product
        else "Category Analysis"
    )

    sheet = create_sheet(
        workbook,
        report,
        name,
        [
            (
                "Product"
                if is_product
                else "Category",
                34,
            ),
            ("Revenue", 25),
            ("Net Quantity", 20),
            ("Revenue Share", 22),
            ("Quantity Coverage", 22),
        ],
    )

    summary = report.performance[group]

    rows = [
        [
            item["name"],
            item["revenue"],
            item["net_quantity"],
            excel_percentage(
                item["revenue_share_percent"]
            ),
            (
                "Complete"
                if item["quantity_complete"]
                else "Incomplete"
            ),
        ]
        for item in summary["groups"]
    ]

    write_table(
        sheet,
        rows,
        {
            2: currency_format(
                report.dataset.currency
            ),
            3: INTEGER_FORMAT,
            4: PERCENT_FORMAT,
        },
    )

    notes_row = DATA_START + len(rows) + 2

    notes = [
        (
            "Data availability",
            summary["availability"],
        ),
        (
            "Unclassified records",
            summary["unclassified_records"],
        ),
        (
            "Unclassified revenue",
            summary["unclassified_revenue"],
        ),
    ]

    for offset, (label, value) in enumerate(notes):

        write_cell(
            sheet,
            notes_row + offset,
            1,
            label,
        )

        write_cell(
            sheet,
            notes_row + offset,
            2,
            value,
            currency_format(
                report.dataset.currency
            )
            if label == "Unclassified revenue"
            else INTEGER_FORMAT if label == "Unclassified records"
            else None,
        )

    if is_product:

        if "product_revenue" in report.charts:

            add_chart(
                sheet,
                "Product Revenue (Top 30 by Revenue)",
                "bar",
                1,
                2,
                len(rows),
                "G8",
                report.dataset.currency,
                MAX_CHART_POINTS,
            )

        if "product_quantity" in report.charts:

            add_chart(
                sheet,
                "Quantity of Top Revenue Products",
                "bar",
                1,
                3,
                len(rows),
                "G33",
                "Net Quantity",
                MAX_CHART_POINTS,
            )

    elif "category_distribution" in report.charts:

        revenues = [
            item["revenue"]
            for item in summary["groups"]
        ]

        use_donut = (
            len(rows) <= MAX_CHART_POINTS
            and summary["availability"] == "complete"
            and all(value >= 0 for value in revenues)
            and sum(revenues) > 0
        )

        add_chart(
            sheet,
            (
                "Category Revenue Distribution"
                if use_donut
                else "Category Revenue (Top 30)"
            ),
            "donut" if use_donut else "bar",
            1,
            2,
            len(rows),
            "G8",
            report.dataset.currency,
            MAX_CHART_POINTS,
        )


# MAIN EXCEL GENERATOR

def generate_excel_report(
    report: ReportData,
) -> bytes:

    workbook = Workbook()

    workbook.remove(workbook.active)

    workbook.properties.title = report.options.title
    workbook.properties.creator = "Business Analytics"

    for section in report.options.sections:

        if section == "summary":

            build_summary_sheet(
                workbook,
                report,
            )

        elif section == "historical":

            build_historical_sheet(
                workbook,
                report,
            )

        elif section == "growth":

            build_growth_sheet(
                workbook,
                report,
            )

        elif section in ("products", "categories"):

            build_group_sheet(
                workbook,
                report,
                section,
            )

    buffer = BytesIO()

    workbook.save(buffer)

    result = buffer.getvalue()

    workbook.close()
    buffer.close()

    return result