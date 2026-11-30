from decimal import Decimal

from app.reports.schemas import ReportRequest
from app.reports.service import prepare_report_data
from app.reports.pdf import generate_pdf_report
from app.reports.charts import render_chart


def sample_request():

    return ReportRequest(
        dataset={
            "currency": "INR",
            "coverage_start": "2026-01-01",
            "coverage_end": "2026-03-31",
            "coverage_complete": True,
            "records": [
                {
                    "date": "2026-01-15",
                    "revenue": "130000.00",
                    "product": "Laptop",
                    "category": "Electronics",
                    "quantity": 2,
                },
                {
                    "date": "2026-02-15",
                    "revenue": "170000.00",
                    "product": "Laptop",
                    "category": "Electronics",
                    "quantity": 3,
                },
                {
                    "date": "2026-03-15",
                    "revenue": "180000.00",
                    "product": "Furniture",
                    "category": "Office",
                    "quantity": 5,
                },
            ],
        },
        options={
            "business_name": "Demo Business",
            "title": "Quarterly Business Report",
            "period": "monthly",
        },
    )


def test_report_revenue():

    report = prepare_report_data(
        sample_request()
    )

    assert (
        report.sales["total_revenue"]
        == Decimal("480000.00")
    )


def test_report_date_filter():

    request = sample_request()

    request.options.start_date = (
        request.dataset.records[1].date
    )

    report = prepare_report_data(request)

    assert (
        report.sales["total_revenue"]
        == Decimal("350000.00")
    )


def test_report_charts():

    report = prepare_report_data(
        sample_request()
    )

    assert len(report.charts) == 6

    assert "historical_sales" in report.charts


def test_chart_png():

    report = prepare_report_data(
        sample_request()
    )

    result = render_chart(
        report.charts["historical_sales"],
        "png",
    )

    assert result.startswith(
        b"\x89PNG\r\n\x1a\n"
    )


def test_chart_pdf():

    report = prepare_report_data(
        sample_request()
    )

    result = render_chart(
        report.charts["historical_sales"],
        "pdf",
    )

    assert result.startswith(b"%PDF")


def test_pdf_without_charts():

    request = sample_request()

    request.options.charts = []

    report = prepare_report_data(request)

    result = generate_pdf_report(report)

    assert result.startswith(b"%PDF")
    assert result.rstrip().endswith(b"%%EOF")


def test_complete_pdf():

    report = prepare_report_data(
        sample_request()
    )

    result = generate_pdf_report(report)

    assert result.startswith(b"%PDF")
    assert result.rstrip().endswith(b"%%EOF")
    assert len(result) > 10000


def test_empty_dataset():

    request = sample_request()

    request.dataset.records = []
    request.options.charts = []

    report = prepare_report_data(request)

    result = generate_pdf_report(report)

    assert result.startswith(b"%PDF")


def test_custom_sections():

    request = sample_request()

    request.options.sections = ["summary"]
    request.options.charts = []

    report = prepare_report_data(request)

    result = generate_pdf_report(report)

    assert result.startswith(b"%PDF")


from io import BytesIO

from openpyxl import load_workbook

from app.reports.excel import (
    generate_excel_report,
    write_cell,
    excel_percentage,
)


def sample_workbook():

    report = prepare_report_data(
        sample_request()
    )

    result = generate_excel_report(report)

    return load_workbook(
        BytesIO(result)
    )


def test_excel_file_integrity():

    report = prepare_report_data(
        sample_request()
    )

    result = generate_excel_report(report)

    assert result.startswith(b"PK")

    workbook = load_workbook(
        BytesIO(result)
    )

    assert len(workbook.sheetnames) == 5

    workbook.close()


def test_excel_worksheet_names():

    workbook = sample_workbook()

    assert workbook.sheetnames == [
        "Executive Summary",
        "Historical Sales",
        "Growth & Decline",
        "Product Performance",
        "Category Analysis",
    ]

    workbook.close()


def test_excel_historical_revenue():

    workbook = sample_workbook()

    sheet = workbook["Historical Sales"]

    revenues = [
        sheet.cell(row, 4).value
        for row in range(9, 12)
    ]

    assert revenues == [
        130000,
        170000,
        180000,
    ]

    assert sum(revenues) == 480000

    assert sheet["D9"].data_type == "n"

    workbook.close()


def test_excel_growth_percentages():

    workbook = sample_workbook()

    sheet = workbook["Growth & Decline"]

    assert sheet["E9"].value is None

    assert abs(
        sheet["E10"].value - 0.3077
    ) < 0.000001

    assert "%" in sheet["E10"].number_format

    workbook.close()


def test_excel_native_charts():

    workbook = sample_workbook()

    assert len(
        workbook["Historical Sales"]._charts
    ) == 3

    assert len(
        workbook["Growth & Decline"]._charts
    ) == 1

    assert len(
        workbook["Product Performance"]._charts
    ) >= 1

    assert len(
        workbook["Category Analysis"]._charts
    ) >= 1

    workbook.close()


def test_excel_freeze_panes_and_filters():

    workbook = sample_workbook()

    sheet = workbook["Historical Sales"]

    assert sheet.freeze_panes == "B9"

    assert sheet.auto_filter.ref == "A8:E11"

    workbook.close()


def test_excel_custom_sections():

    request = sample_request()

    request.options.sections = ["summary"]

    report = prepare_report_data(request)

    workbook = load_workbook(
        BytesIO(
            generate_excel_report(report)
        )
    )

    assert workbook.sheetnames == [
        "Executive Summary"
    ]

    workbook.close()


def test_excel_without_charts():

    request = sample_request()

    request.options.charts = []

    report = prepare_report_data(request)

    workbook = load_workbook(
        BytesIO(
            generate_excel_report(report)
        )
    )

    assert all(
        len(sheet._charts) == 0
        for sheet in workbook.worksheets
    )

    workbook.close()


def test_excel_formula_injection():

    from openpyxl import Workbook

    workbook = Workbook()

    sheet = workbook.active

    write_cell(
        sheet,
        1,
        1,
        "=1+1",
    )

    buffer = BytesIO()

    workbook.save(buffer)

    reopened = load_workbook(
        BytesIO(buffer.getvalue())
    )

    assert reopened.active["A1"].value == "=1+1"

    assert reopened.active["A1"].data_type == "s"

    workbook.close()
    reopened.close()


def test_excel_empty_dataset():

    request = sample_request()

    request.dataset.records = []

    report = prepare_report_data(request)

    result = generate_excel_report(report)

    assert result.startswith(b"PK")


def test_excel_percentage_conversion():

    assert excel_percentage(
        Decimal("38.46")
    ) == Decimal("0.3846")

    assert excel_percentage(None) is None


import pytest

from fastapi.testclient import TestClient

from app.main import app
from app.dependencies import get_current_user

from app.reports.predictions import (
    PredictionExportData,
    prediction_label,
    build_forecast_chart,
    add_prediction_excel_sheet,
    add_prediction_pdf_section,
)

from app.reports.pdf import create_styles


REPORT_HEADERS = {
    "Origin": "http://127.0.0.1:8000"
}


@pytest.fixture
def report_client():

    with TestClient(app) as client:

        yield client


@pytest.fixture
def authorized_report_client():

    previous = app.dependency_overrides.copy()

    app.dependency_overrides[
        get_current_user
    ] = lambda: object()

    try:

        with TestClient(app) as client:

            yield client

    finally:

        app.dependency_overrides.clear()

        app.dependency_overrides.update(
            previous
        )


# AUTHENTICATION TESTS

@pytest.mark.parametrize(
    "endpoint",
    [
        "/reports/pdf",
        "/reports/excel",
        "/reports/chart/png",
        "/reports/chart/pdf",
    ],
)
def test_report_requires_authentication(
    report_client,
    endpoint,
):

    payload = sample_request().model_dump(
        mode="json"
    )

    if "/chart/" in endpoint:

        payload["chart_id"] = (
            "historical_sales"
        )

    response = report_client.post(
        endpoint,
        json=payload,
        headers=REPORT_HEADERS,
    )

    assert response.status_code == 401


# FILE DOWNLOAD TESTS

@pytest.mark.parametrize(
    "endpoint,mime,signature",
    [
        (
            "/reports/pdf",
            "application/pdf",
            b"%PDF",
        ),
        (
            "/reports/excel",
            (
                "application/vnd.openxmlformats-"
                "officedocument.spreadsheetml.sheet"
            ),
            b"PK",
        ),
        (
            "/reports/chart/png",
            "image/png",
            b"\x89PNG",
        ),
        (
            "/reports/chart/pdf",
            "application/pdf",
            b"%PDF",
        ),
    ],
)
def test_report_download(
    authorized_report_client,
    endpoint,
    mime,
    signature,
):

    request = sample_request()

    request.options.charts = []

    payload = request.model_dump(
        mode="json"
    )

    if "/chart/" in endpoint:

        payload["chart_id"] = (
            "historical_sales"
        )

    response = authorized_report_client.post(
        endpoint,
        json=payload,
        headers=REPORT_HEADERS,
    )

    assert response.status_code == 200

    assert response.headers[
        "content-type"
    ] == mime

    assert response.content.startswith(
        signature
    )

    assert "attachment" in response.headers[
        "content-disposition"
    ]

    assert response.headers[
        "cache-control"
    ] == "no-store"


def test_report_invalid_chart(
    authorized_report_client,
):

    payload = sample_request().model_dump(
        mode="json"
    )

    payload["chart_id"] = "invalid_chart"

    response = authorized_report_client.post(
        "/reports/chart/png",
        json=payload,
        headers=REPORT_HEADERS,
    )

    assert response.status_code == 422


def test_report_untrusted_origin(
    authorized_report_client,
):

    response = authorized_report_client.post(
        "/reports/pdf",
        json=sample_request().model_dump(
            mode="json"
        ),
        headers={
            "Origin": "https://untrusted.example"
        },
    )

    assert response.status_code == 403


def test_report_oversized_request(
    authorized_report_client,
):

    response = authorized_report_client.post(
        "/reports/pdf",
        content=b"x" * (
            16 * 1024 * 1024 + 1
        ),
        headers={
            **REPORT_HEADERS,
            "Content-Type": "application/json",
        },
    )

    assert response.status_code == 413


def test_report_unavailable_chart(
    authorized_report_client,
):

    request = sample_request()

    request.dataset.records = []

    payload = request.model_dump(
        mode="json"
    )

    payload["chart_id"] = "growth_decline"

    response = authorized_report_client.post(
        "/reports/chart/png",
        json=payload,
        headers=REPORT_HEADERS,
    )

    assert response.status_code == 422


# MOCK FORECAST FIXTURE

def mock_prediction_data():

    return PredictionExportData(
        currency="INR",
        model_name="Mock Test Model",
        is_mock=True,
        historical=[
            {
                "date": "2026-03-01",
                "predicted_revenue": "180000.00",
            },
        ],
        forecasts=[
            {
                "date": "2026-04-01",
                "predicted_revenue": "190000.00",
            },
            {
                "date": "2026-05-01",
                "predicted_revenue": "200000.00",
            },
        ],
    )


def test_prediction_mock_label():

    data = mock_prediction_data()

    assert "MOCK DATA" in prediction_label(data)


def test_prediction_chart():

    data = mock_prediction_data()

    chart = build_forecast_chart(data)

    assert len(chart.data) == 2

    assert "MOCK DATA" in chart.title

    assert chart.data[1]["y"] == [
        190000.0,
        200000.0,
    ]


def test_prediction_excel_component():

    from openpyxl import Workbook

    workbook = Workbook()

    sheet = add_prediction_excel_sheet(
        workbook,
        mock_prediction_data(),
    )

    assert "MOCK DATA" in sheet["A1"].value

    assert sheet["B5"].value == 180000

    assert sheet["C6"].value == 190000

    assert len(sheet._charts) == 1

    buffer = BytesIO()

    workbook.save(buffer)

    reopened = load_workbook(
        BytesIO(buffer.getvalue())
    )

    assert "Sales Forecast" in reopened.sheetnames

    workbook.close()
    reopened.close()


def test_prediction_pdf_component():

    from reportlab.platypus import SimpleDocTemplate

    story = []

    add_prediction_pdf_section(
        story,
        mock_prediction_data(),
        create_styles(),
    )

    buffer = BytesIO()

    document = SimpleDocTemplate(buffer)

    document.build(story)

    assert buffer.getvalue().startswith(
        b"%PDF"
    )

