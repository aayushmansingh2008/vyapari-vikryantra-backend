"""Authenticated HTTP adapter for the existing, unchanged ML pipeline."""
import logging
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import BoundedSemaphore
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import JSONResponse, FileResponse

from app.dependencies import get_current_user
from app.models import User
from app.ml.forecast import run_forecast
from app.ml.integration import company_metadata, validate_financial_output

router = APIRouter(prefix="/forecast", tags=["ML Forecasting"])
CurrentUser = Annotated[User, Depends(get_current_user)]
logger = logging.getLogger(__name__)
_slots = BoundedSemaphore(1)
MAX_FILE_BYTES = 15 * 1024 * 1024


def save_upload(upload: UploadFile, directory: Path, name: str, allowed: set[str]) -> str:
    suffix = Path(upload.filename or "").suffix.lower()
    if suffix not in allowed:
        raise HTTPException(422, detail=f"{name} file must be one of: {', '.join(sorted(allowed))}")
    destination = directory / f"{name}{suffix}"
    size = 0
    with destination.open("wb") as output:
        while chunk := upload.file.read(1024 * 1024):
            size += len(chunk)
            if size > MAX_FILE_BYTES:
                raise HTTPException(413, detail=f"{name} file exceeds 15 MB")
            output.write(chunk)
    if not size:
        raise HTTPException(422, detail=f"{name} file is empty")
    return str(destination)


@router.get("/workspace", include_in_schema=False)
def forecast_workspace():
    return FileResponse(Path(__file__).with_name("forecast_workspace.html"), media_type="text/html", headers={"Cache-Control": "no-store"})


@router.post("/run")
def forecast(
    current_user: CurrentUser,
    sales: Annotated[UploadFile, File(description="Historical sales dataset")],
    source_type: Annotated[Literal["standard", "tally"], Form()] = "standard",
    stock: Annotated[UploadFile | None, File(description="Optional stock and pricing dataset")] = None,
    company_name: Annotated[str | None, Form(max_length=100)] = None,
    gstin: Annotated[str | None, Form(max_length=15)] = None,
    contact_number: Annotated[str | None, Form(max_length=32)] = None,
    email: Annotated[str | None, Form(max_length=100)] = None,
    address: Annotated[str | None, Form(max_length=150)] = None,
):
    try:
        meta = company_metadata(dict(company_name=company_name, gstin=gstin, contact_number=contact_number, email=email, address=address))
    except ValueError as exc:
        raise HTTPException(422, detail=str(exc)) from None
    if not _slots.acquire(blocking=False):
        raise HTTPException(503, detail="Forecasting is busy. Retry shortly.", headers={"Retry-After": "5"})
    try:
        with TemporaryDirectory(prefix="forecast_") as temp:
            directory = Path(temp)
            allowed = {".xlsx", ".xls"} if source_type == "tally" else {".csv", ".xlsx", ".xls"}
            sales_path = save_upload(sales, directory, "sales", allowed)
            stock_path = save_upload(stock, directory, "stock", {".csv", ".xlsx", ".xls"}) if stock is not None else None
            result = run_forecast(sales_path, stock_path, source_type, user_meta={"username": current_user.username, **meta})
            try:
                validate_financial_output(result)
            except ValueError as exc:
                raise HTTPException(422, detail=str(exc)) from None
            return JSONResponse(content=result, headers={"Cache-Control": "no-store"})
    except HTTPException:
        raise
    except ValueError as exc:
        if str(exc) == "No matching sales and stock item IDs":
            raise HTTPException(422, detail="No stock item IDs match the forecast. Use the same IDs as the sales file (including Store ID when applicable).") from None
        logger.warning("Forecast input could not be processed", exc_info=True)
        raise HTTPException(422, detail="Unable to process dataset. Check the required columns, matching item IDs and at least 13 weekly periods.") from None
    except (KeyError, IndexError, TypeError):
        logger.warning("Forecast input or model output could not be processed", exc_info=True)
        raise HTTPException(422, detail="Unable to process dataset. Check the required columns, matching item IDs and at least 13 weekly periods.") from None
    except Exception:
        logger.exception("Forecast execution failed")
        raise HTTPException(500, detail="Forecast execution failed. Check backend logs.") from None
    finally:
        _slots.release()


# Export a forecast response as supplied, without rerunning the model.
from fastapi import Response
from app.routers.reports import download_response, execute_export, MEDIA_TYPES
from app.reports.forecast_exports import ForecastExport, generate_forecast_pdf, generate_forecast_excel


@router.post('/export/pdf', response_class=Response, responses={200: {'content': {'application/pdf': {}}}})
def export_forecast_pdf(request: ForecastExport, current_user: CurrentUser):
    return execute_export(lambda: download_response(generate_forecast_pdf(request, current_user.username), 'forecast_report.pdf', 'pdf'))


@router.post('/export/excel', response_class=Response, responses={200: {'content': {MEDIA_TYPES['xlsx']: {}}}})
def export_forecast_excel(request: ForecastExport, current_user: CurrentUser):
    return execute_export(lambda: download_response(generate_forecast_excel(request, current_user.username), 'forecast_report.xlsx', 'xlsx'))
