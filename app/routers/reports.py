
import logging
from threading import BoundedSemaphore
from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Response,
)

from app.dependencies import get_current_user
from app.models import User

from app.reports.schemas import (
    ReportRequest,
    ChartExportRequest,
)

from app.reports.service import prepare_report_data
from app.reports.pdf import generate_pdf_report
from app.reports.excel import generate_excel_report
from app.reports.charts import render_chart


# ROUTER CONFIGURATION

router = APIRouter(
    prefix="/reports",
    tags=["Business Reports"],
)

CurrentUser = Annotated[
    User,
    Depends(get_current_user),
]

logger = logging.getLogger(__name__)


# RESOURCE LIMITS

MAX_EXPORT_BYTES = 25 * 1024 * 1024

MAX_CONCURRENT_EXPORTS = 2

MAX_PDF_GROUPS = 2000

_export_slots = BoundedSemaphore(
    MAX_CONCURRENT_EXPORTS
)


# SUPPORTED FILE TYPES

MEDIA_TYPES = {
    "pdf": "application/pdf",
    "xlsx": (
        "application/vnd.openxmlformats-"
        "officedocument.spreadsheetml.sheet"
    ),
    "png": "image/png",
}


# DOWNLOAD RESPONSE

def download_response(
    content: bytes,
    filename: str,
    file_format: str,
):

    if len(content) > MAX_EXPORT_BYTES:

        raise HTTPException(
            status_code=413,
            detail="Generated report exceeds size limit",
        )

    return Response(
        content=content,
        media_type=MEDIA_TYPES[file_format],
        headers={
            "Content-Disposition": (
                f'attachment; filename="{filename}"'
            ),
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


# SAFE EXPORT EXECUTION

def execute_export(operation):

    acquired = _export_slots.acquire(
        blocking=False
    )

    if not acquired:

        raise HTTPException(
            status_code=503,
            detail=(
                "Report generation is busy. "
                "Please try again shortly."
            ),
            headers={"Retry-After": "5"},
        )

    try:

        return operation()

    except HTTPException:

        raise

    except ValueError:

        raise HTTPException(
            status_code=422,
            detail=(
                "The supplied data cannot be "
                "exported in the requested format."
            ),
        ) from None

    except Exception:

        logger.error(
            "Report generation failed"
        )

        raise HTTPException(
            status_code=500,
            detail="Unable to generate report",
        ) from None

    finally:

        _export_slots.release()


# PDF DOWNLOAD

@router.post(
    "/pdf",
    response_class=Response,
    responses={
        200: {
            "content": {
                "application/pdf": {}
            }
        }
    },
)
def export_pdf(
    request: ReportRequest,
    current_user: CurrentUser,
):

    def operation():

        report = prepare_report_data(request)

        for section in ("products", "categories"):

            if section in report.options.sections:

                groups = report.performance[
                    section
                ]["groups"]

                if len(groups) > MAX_PDF_GROUPS:

                    raise HTTPException(
                        status_code=413,
                        detail=(
                            "Too many groups for a PDF. "
                            "Use Excel or a shorter "
                            "reporting period."
                        ),
                    )

        content = generate_pdf_report(report)

        filename = (
            f"business_report_"
            f"{report.dataset.coverage_start}_"
            f"{report.dataset.coverage_end}.pdf"
        )

        return download_response(
            content,
            filename,
            "pdf",
        )

    return execute_export(operation)


# EXCEL DOWNLOAD

@router.post(
    "/excel",
    response_class=Response,
    responses={
        200: {
            "content": {
                MEDIA_TYPES["xlsx"]: {}
            }
        }
    },
)
def export_excel(
    request: ReportRequest,
    current_user: CurrentUser,
):

    def operation():

        report = prepare_report_data(request)

        content = generate_excel_report(report)

        filename = (
            f"business_report_"
            f"{report.dataset.coverage_start}_"
            f"{report.dataset.coverage_end}.xlsx"
        )

        return download_response(
            content,
            filename,
            "xlsx",
        )

    return execute_export(operation)


# SHARED CHART EXPORT FUNCTION

def export_individual_chart(
    request: ChartExportRequest,
    file_format: str,
):

    def operation():

        options = request.options.model_copy(
            update={
                "charts": [request.chart_id]
            }
        )

        report_request = ReportRequest(
            dataset=request.dataset,
            options=options,
        )

        report = prepare_report_data(
            report_request
        )

        chart = report.charts[
            request.chart_id
        ]

        if chart.status == "unavailable":

            raise HTTPException(
                status_code=422,
                detail=(
                    "The requested chart is "
                    "unavailable for this dataset."
                ),
            )

        content = render_chart(
            chart,
            file_format,
        )

        filename = (
            f"{request.chart_id}_"
            f"{report.dataset.coverage_start}_"
            f"{report.dataset.coverage_end}."
            f"{file_format}"
        )

        return download_response(
            content,
            filename,
            file_format,
        )

    return execute_export(operation)


# INDIVIDUAL PNG CHART

@router.post(
    "/chart/png",
    response_class=Response,
    responses={
        200: {
            "content": {
                "image/png": {}
            }
        }
    },
)
def export_chart_png(
    request: ChartExportRequest,
    current_user: CurrentUser,
):

    return export_individual_chart(
        request,
        "png",
    )


# INDIVIDUAL PDF CHART

@router.post(
    "/chart/pdf",
    response_class=Response,
    responses={
        200: {
            "content": {
                "application/pdf": {}
            }
        }
    },
)
def export_chart_pdf(
    request: ChartExportRequest,
    current_user: CurrentUser,
):

    return export_individual_chart(
        request,
        "pdf",
    )
