
from app.number_format import indian_number
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import (
    ParagraphStyle,
    getSampleStyleSheet,
)
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    LongTable,
    TableStyle,
    Image,
    KeepTogether,
)

from app.reports.service import ReportData
from app.reports.charts import render_chart


# REPORT DESIGN

NAVY = colors.HexColor("#142B49")
BLUE = colors.HexColor("#2563EB")
SLATE = colors.HexColor("#475569")
LIGHT = colors.HexColor("#F1F5F9")
BORDER = colors.HexColor("#CBD5E1")

PAGE_WIDTH, PAGE_HEIGHT = A4

MARGIN = 42
CONTENT_WIDTH = PAGE_WIDTH - (2 * MARGIN) - 12


def create_styles():

    styles = getSampleStyleSheet()

    styles.add(
        ParagraphStyle(
            name="ReportTitle",
            fontName="Helvetica-Bold",
            fontSize=23,
            leading=28,
            textColor=NAVY,
            spaceAfter=12,
        )
    )

    styles.add(
        ParagraphStyle(
            name="ReportHeading",
            fontName="Helvetica-Bold",
            fontSize=15,
            leading=19,
            textColor=NAVY,
            spaceBefore=16,
            spaceAfter=10,
            keepWithNext=True,
        )
    )

    styles.add(
        ParagraphStyle(
            name="ReportBody",
            fontName="Helvetica",
            fontSize=10,
            leading=15,
            textColor=SLATE,
            spaceAfter=6,
        )
    )

    styles.add(
        ParagraphStyle(
            name="TableCell",
            fontName="Helvetica",
            fontSize=8,
            leading=11,
            textColor=NAVY,
            alignment=TA_LEFT,
            splitLongWords=True,
        )
    )

    styles.add(
        ParagraphStyle(
            name="TableHeader",
            parent=styles["TableCell"],
            fontName="Helvetica-Bold",
            textColor=colors.white,
        )
    )

    return styles


# SAFE TEXT FORMATTING

def safe_text(value):

    if value is None:
        return "N/A"

    text = str(value)

    text = "".join(
        char
        for char in text
        if ord(char) >= 32
    )

    return escape(text)


def money(value, currency):

    if value is None:
        return "N/A"

    return f"{currency} {indian_number(value)}"


def percentage(value):

    if value is None:
        return "N/A"

    return f"{indian_number(value)}%"


# REUSABLE TABLE COMPONENT

def create_table(
    headers,
    rows,
    styles,
    widths=None,
):

    content = [
        [
            Paragraph(
                safe_text(header),
                styles["TableHeader"],
            )
            for header in headers
        ]
    ]

    for row in rows:

        content.append([
            Paragraph(
                safe_text(value),
                styles["TableCell"],
            )
            for value in row
        ])

    if widths is None:

        widths = [
            CONTENT_WIDTH / len(headers)
        ] * len(headers)

    table = LongTable(
        content,
        colWidths=widths,
        repeatRows=1,
        hAlign="LEFT",
    )

    table.setStyle(
        TableStyle([
            (
                "BACKGROUND",
                (0, 0),
                (-1, 0),
                NAVY,
            ),
            (
                "ROWBACKGROUNDS",
                (0, 1),
                (-1, -1),
                [colors.white, LIGHT],
            ),
            (
                "VALIGN",
                (0, 0),
                (-1, -1),
                "TOP",
            ),
            (
                "TOPPADDING",
                (0, 0),
                (-1, -1),
                8,
            ),
            (
                "BOTTOMPADDING",
                (0, 0),
                (-1, -1),
                8,
            ),
            (
                "LINEBELOW",
                (0, 0),
                (-1, 0),
                1,
                BLUE,
            ),
        ])
    )

    return table


# EXECUTIVE SUMMARY

def add_summary(story, report, styles):

    story.append(
        Paragraph(
            "Executive Summary",
            styles["ReportHeading"],
        )
    )

    rows = []

    for card in report.overview.kpis.values():

        rows.append([
            card.label,
            card.display_value,
            card.subtitle or "",
            card.status,
        ])

    story.append(
        create_table(
            ["Metric", "Value", "Details", "Status"],
            rows,
            styles,
            [
                CONTENT_WIDTH * 0.28,
                CONTENT_WIDTH * 0.24,
                CONTENT_WIDTH * 0.32,
                CONTENT_WIDTH * 0.16,
            ],
        )
    )


# HISTORICAL SALES

def add_historical(story, report, styles):

    story.append(
        Paragraph(
            "Historical Sales Analysis",
            styles["ReportHeading"],
        )
    )

    rows = []

    for item in report.sales["periods"]:

        rows.append([
            item["period"],
            money(
                item["revenue"],
                report.dataset.currency,
            ),
            (
                "Complete"
                if item["is_complete"]
                else "Incomplete"
            ),
        ])

    if not rows:

        story.append(
            Paragraph(
                "No historical periods available.",
                styles["ReportBody"],
            )
        )

        return

    story.append(
        create_table(
            ["Period", "Revenue", "Coverage"],
            rows,
            styles,
        )
    )


# GROWTH AND DECLINE

def add_growth(story, report, styles):

    story.append(
        Paragraph(
            "Growth and Decline Analysis",
            styles["ReportHeading"],
        )
    )

    table = report.overview.tables[
        "historical_comparison"
    ]

    if table.message:

        story.append(
            Paragraph(
                safe_text(table.message),
                styles["ReportBody"],
            )
        )

    if not table.rows:

        story.append(
            Paragraph(
                "Growth data is unavailable.",
                styles["ReportBody"],
            )
        )

        return

    headers = [
        column.label
        for column in table.columns
    ]

    rows = []

    for row in table.rows:

        values = []

        for column in table.columns:

            value = row.get(column.key)

            if value is None:
                value = "N/A"

            elif column.format == "currency":
                value = (
                    money(value, report.dataset.currency)
                )

            elif column.format == "percent":
                value = percentage(value)

            elif column.format == "integer":
                value = indian_number(value, 0)

            values.append(value)

        rows.append(values)

    story.append(
        create_table(
            headers,
            rows,
            styles,
        )
    )


# PRODUCT AND CATEGORY ANALYSIS

def add_group_analysis(
    story,
    report,
    styles,
    group,
):

    title = (
        "Product Performance"
        if group == "products"
        else "Category Analysis"
    )

    story.append(
        Paragraph(
            title,
            styles["ReportHeading"],
        )
    )

    summary = report.performance[group]

    story.append(
        Paragraph(
            safe_text(
                f"Data availability: "
                f"{summary['availability']}. "
                f"Unclassified records: "
                f"{indian_number(summary['unclassified_records'], 0)}."
            ),
            styles["ReportBody"],
        )
    )

    rows = []

    for item in summary["groups"]:

        rows.append([
            item["name"],
            money(
                item["revenue"],
                report.dataset.currency,
            ),
            indian_number(item["net_quantity"], 0),
            percentage(
                item["revenue_share_percent"]
            ),
        ])

    if not rows:

        story.append(
            Paragraph(
                "No classified data available.",
                styles["ReportBody"],
            )
        )

        return

    story.append(
        create_table(
            [
                "Name",
                "Revenue",
                "Net quantity",
                "Revenue share",
            ],
            rows,
            styles,
            [
                CONTENT_WIDTH * 0.34,
                CONTENT_WIDTH * 0.28,
                CONTENT_WIDTH * 0.18,
                CONTENT_WIDTH * 0.20,
            ],
        )
    )


# EMBEDDED CHARTS

def add_charts(story, report, styles):

    if not report.charts:
        return

    story.append(
        Paragraph(
            "Business Visualizations",
            styles["ReportHeading"],
        )
    )

    for chart in report.charts.values():

        elements = [
            Paragraph(
                safe_text(chart.title),
                styles["ReportHeading"],
            )
        ]

        if chart.message:

            elements.append(
                Paragraph(
                    safe_text(chart.message),
                    styles["ReportBody"],
                )
            )

        if chart.status != "unavailable":

            image_bytes = render_chart(
                chart,
                "png",
            )

            elements.append(
                Image(
                    BytesIO(image_bytes),
                    width=CONTENT_WIDTH,
                    height=CONTENT_WIDTH * 650 / 1100,
                )
            )

        else:

            elements.append(
                Paragraph(
                    "Chart unavailable.",
                    styles["ReportBody"],
                )
            )

        elements.append(Spacer(1, 12))

        story.append(
            KeepTogether(elements)
        )


# PAGE HEADER AND FOOTER

def draw_page(canvas, document):

    canvas.saveState()

    canvas.setStrokeColor(BORDER)

    canvas.line(
        MARGIN,
        38,
        PAGE_WIDTH - MARGIN,
        38,
    )

    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(SLATE)

    canvas.drawString(
        MARGIN,
        24,
        "Confidential | Business Analytics",
    )

    canvas.drawRightString(
        PAGE_WIDTH - MARGIN,
        24,
        f"Page {document.page}",
    )

    canvas.restoreState()


# MAIN PDF GENERATOR

def generate_pdf_report(
    report: ReportData,
) -> bytes:

    buffer = BytesIO()

    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=MARGIN,
        rightMargin=MARGIN,
        topMargin=MARGIN,
        bottomMargin=55,
        title=report.options.title,
        author=report.options.business_name,
    )

    styles = create_styles()
    story = []

    story.append(
        Paragraph(
            safe_text(report.options.title),
            styles["ReportTitle"],
        )
    )

    story.append(
        Paragraph(
            safe_text(report.options.business_name),
            styles["ReportHeading"],
        )
    )

    metadata = [
        (
            f"Reporting period: "
            f"{report.dataset.coverage_start} to "
            f"{report.dataset.coverage_end}"
        ),
        (
            f"Aggregation: "
            f"{report.options.period.capitalize()}"
        ),
        f"Currency: {report.dataset.currency}",
        (
            f"Generated: "
            f"{report.generated_at:%d %b %Y, %H:%M} UTC"
        ),
    ]

    for line in metadata:

        story.append(
            Paragraph(
                safe_text(line),
                styles["ReportBody"],
            )
        )

    if report.warnings:

        story.append(
            Paragraph(
                "Data Quality Notes",
                styles["ReportHeading"],
            )
        )

        for warning in report.warnings:

            story.append(
                Paragraph(
                    safe_text(warning),
                    styles["ReportBody"],
                )
            )

    for section in report.options.sections:

        if section == "summary":
            add_summary(story, report, styles)

        elif section == "historical":
            add_historical(story, report, styles)

        elif section == "growth":
            add_growth(story, report, styles)

        elif section in ("products", "categories"):
            add_group_analysis(
                story,
                report,
                styles,
                section,
            )

    add_charts(story, report, styles)

    document.build(
        story,
        onFirstPage=draw_page,
        onLaterPages=draw_page,
    )

    result = buffer.getvalue()

    buffer.close()

    return result