
import os
from urllib.parse import urlsplit

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.database import Base, engine
from app.models import User, UserSession
from app.rate_limit import limiter

from app.routers import auth
from app.routers.forecast import router as forecast_router

from app.routers.analytics import (
    router as analytics_router,
)

from app.routers.visualization import (
    router as visualization_router,
)

from app.routers.reports import (
    router as reports_router,
)


# INITIALIZE DATABASE TABLES

# Existing tables and customer records are preserved.

Base.metadata.create_all(bind=engine)


# CREATE FASTAPI APPLICATION

app = FastAPI(
    title="Business Analytics API",
    version="1.0.0",
)


# LOGIN RATE LIMITING

app.state.limiter = limiter

app.add_exception_handler(
    RateLimitExceeded,
    _rate_limit_exceeded_handler,
)


# TRUSTED FRONTEND ORIGINS

TRUSTED_ORIGINS = {
    origin.strip().rstrip("/")

    for origin in os.getenv(
        "TRUSTED_ORIGINS",
        "http://127.0.0.1:8000,http://localhost:8000"
    ).split(",")

    if origin.strip()
}


# REPORT REQUEST SIZE LIMIT

MAX_REPORT_REQUEST_BYTES = 16 * 1024 * 1024


@app.middleware("http")
async def report_request_size_limit(
    request: Request,
    call_next,
):

    if (
        request.method != "POST"
        or not request.url.path.startswith(("/reports/", "/forecast/"))
    ):

        return await call_next(request)

    content_length = request.headers.get(
        "content-length"
    )

    if content_length is not None:

        try:

            length = int(content_length)

        except ValueError:

            return JSONResponse(
                status_code=400,
                content={
                    "detail": "Invalid content length"
                },
            )

        if length < 0:

            return JSONResponse(
                status_code=400,
                content={
                    "detail": "Invalid content length"
                },
            )

        if length > MAX_REPORT_REQUEST_BYTES:

            return JSONResponse(
                status_code=413,
                content={
                    "detail": "Request is too large"
                },
            )

    chunks = bytearray()

    async for chunk in request.stream():

        if (
            len(chunks) + len(chunk)
            > MAX_REPORT_REQUEST_BYTES
        ):

            return JSONResponse(
                status_code=413,
                content={
                    "detail": "Request is too large"
                },
            )

        chunks.extend(chunk)

    # Cache the validated body so downstream
    # middleware and endpoints can read it.

    request._body = bytes(chunks)

    return await call_next(request)


# CSRF ORIGIN VERIFICATION

@app.middleware("http")
async def csrf_origin_check(
    request: Request,
    call_next,
):

    if request.method in {
        "POST", "PUT", "PATCH", "DELETE"
    }:

        origin = request.headers.get("origin")

        if not origin:

            referer = request.headers.get("referer")

            if referer:

                try:

                    parsed = urlsplit(referer)

                    if (
                        parsed.scheme in {"http", "https"}
                        and parsed.netloc
                    ):

                        origin = (
                            f"{parsed.scheme}://{parsed.netloc}"
                        )

                except ValueError:

                    origin = None

        if origin not in TRUSTED_ORIGINS:

            return JSONResponse(
                status_code=403,
                content={
                    "detail": "Untrusted request origin"
                },
            )

    return await call_next(request)


# FRONTEND CORS CONFIGURATION

app.add_middleware(
    CORSMiddleware,

    allow_origins=list(TRUSTED_ORIGINS),

    allow_credentials=True,

    allow_methods=[
        "GET", "POST", "PUT", "PATCH", "DELETE"
    ],

    allow_headers=[
        "Content-Type",
        "X-CSRF-Token",
    ],

    expose_headers=[
        "Content-Disposition",
    ],
)


# REGISTER API ROUTERS

app.include_router(auth.router)

app.include_router(analytics_router)

app.include_router(visualization_router)

app.include_router(reports_router)

app.include_router(forecast_router)


# ROOT ENDPOINT

@app.get("/")
def home():

    return {
        "message": "Business Analytics Backend is running!"
    }


# HEALTH CHECK

@app.get("/health")
def health_check():

    return {
        "status": "healthy"
    }
