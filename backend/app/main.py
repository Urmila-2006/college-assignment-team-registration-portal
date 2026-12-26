from contextlib import asynccontextmanager
import json
import logging
import os
from pathlib import Path
import time
import uuid

from anyio import to_thread
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import InterfaceError as SQLAlchemyInterfaceError
from sqlalchemy.exc import OperationalError as SQLAlchemyOperationalError
from sqlalchemy.orm import Session

# Load environment variables from backend/.env and workspace .env at entry point
load_dotenv(Path(__file__).resolve().parents[1] / ".env")
load_dotenv()

from app.config import get_settings
from app.database import (
    SessionLocal,
    dispose_engine,
    engine,
    ensure_email_schema,
    get_db,
    verify_database_connection,
)
from app.routers import admin, auth, faculty, students, teams
from app.schemas import PortalAvailabilityResponse
from app.seed import ensure_seed_data
from app.services.email_service import (
    get_effective_email_config,
    process_resend_webhook_event,
    verify_resend_webhook_signature,
)
from app.services.server_management_service import get_portal_availability

if not logging.getLogger().handlers:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    )

logger = logging.getLogger(__name__)
settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    email_cfg = get_effective_email_config()
    if not email_cfg["resend_configured"]:
        logger.warning(
            "Resend email configuration incomplete (set RESEND_API_KEY and RESEND_FROM_EMAIL)."
        )
    else:
        logger.info(
            "Resend HTTPS API email configuration loaded for sender %s.",
            email_cfg["from_email"],
        )

    if settings.is_production and settings.JWT_SECRET_KEY.startswith("dev-only-"):
        logger.warning(
            "Default JWT_SECRET_KEY is in use in production; configure a strong random secret in Railway environment variables."
        )

    db_status = verify_database_connection()
    if not db_status["connected"]:
        logger.error("Database startup check failed: %s", db_status["message"])
    elif db_status["missing_tables"]:
        logger.warning("Database schema incomplete: %s", db_status["message"])
    else:
        logger.info(db_status["message"])
        ensure_email_schema(engine)
        if settings.AUTO_SEED_ON_STARTUP:
            try:
                with SessionLocal() as db:
                    ensure_seed_data(db)
            except Exception as exc:
                logger.error("Startup seed failed: %s", type(exc).__name__)
    # Expand AnyIO worker thread pool for sync SQLAlchemy DB handlers under 450-user bursts
    try:
        limiter = to_thread.current_default_thread_limiter()
        limiter.total_tokens = max(40, int(settings.ANYIO_THREAD_TOKENS))
    except Exception:
        pass

    yield

    dispose_engine()


app = FastAPI(
    title="Assignment Team Registration API",
    version="1.0.0",
    description="Production API for college student team registration, validation, locking, and Excel reporting.",
    docs_url="/docs" if settings.ENABLE_API_DOCS else None,
    redoc_url="/redoc" if settings.ENABLE_API_DOCS else None,
    openapi_url="/openapi.json" if settings.ENABLE_API_DOCS else None,
    lifespan=lifespan,
)

class ProductionCORSMiddleware(CORSMiddleware):
    """Ensure valid CORS preflight OPTIONS requests respond with HTTP 204."""

    def preflight_response(self, request_headers):
        response = super().preflight_response(request_headers)
        if response.status_code == 200:
            headers = {
                k: v
                for k, v in response.headers.items()
                if k.lower() not in ("content-length", "content-type")
            }
            return Response(status_code=204, headers=headers)
        return response


app.add_middleware(GZipMiddleware, minimum_size=512)

app.add_middleware(
    ProductionCORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_origin_regex=settings.CORS_ORIGIN_REGEX.strip() or None,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
    expose_headers=[
        "Content-Disposition",
        "X-Request-ID",
        "X-Process-Time-Ms",
        "X-RateLimit-Limit",
        "X-RateLimit-Remaining",
        "X-RateLimit-Reset",
        "Retry-After",
    ],
)


@app.middleware("http")
async def request_context_middleware(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
    start = time.perf_counter()
    try:
        response = await call_next(request)
    except (SQLAlchemyInterfaceError, SQLAlchemyOperationalError) as exc:
        elapsed_ms = (time.perf_counter() - start) * 1000
        logger.warning(
            "Database connectivity error [%s] %s %s after %.1fms: %s",
            request_id,
            request.method,
            request.url.path,
            elapsed_ms,
            type(exc).__name__,
        )
        return JSONResponse(
            status_code=503,
            content={
                "detail": "Database connection is temporarily unavailable. Please try again in a moment.",
                "request_id": request_id,
            },
            headers={
                "X-Request-ID": request_id,
                "X-Process-Time-Ms": f"{elapsed_ms:.1f}",
                "Retry-After": "2",
            },
        )
    except Exception as exc:
        elapsed_ms = (time.perf_counter() - start) * 1000
        logger.exception(
            "Unhandled error [%s] %s %s after %.1fms: %s",
            request_id,
            request.method,
            request.url.path,
            elapsed_ms,
            type(exc).__name__,
        )
        return JSONResponse(
            status_code=500,
            content={
                "detail": "An unexpected server error occurred. Please try again.",
                "request_id": request_id,
            },
            headers={
                "X-Request-ID": request_id,
                "X-Process-Time-Ms": f"{elapsed_ms:.1f}",
            },
        )
    elapsed_ms = (time.perf_counter() - start) * 1000
    rl_headers = getattr(request.state, "rate_limit_headers", None)
    if isinstance(rl_headers, dict):
        for h_name, h_val in rl_headers.items():
            response.headers.setdefault(h_name, h_val)
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Process-Time-Ms"] = f"{elapsed_ms:.1f}"
    if response.status_code >= 500:
        logger.warning(
            "HTTP %s [%s] %s %s (%.1fms)",
            response.status_code,
            request_id,
            request.method,
            request.url.path,
            elapsed_ms,
        )
    return response


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
    logger.exception(
        "Unhandled exception [%s] %s %s: %s",
        request_id,
        request.method,
        request.url.path,
        type(exc).__name__,
    )
    return JSONResponse(
        status_code=500,
        content={
            "detail": "An unexpected server error occurred. Please try again.",
            "request_id": request_id,
        },
        headers={"X-Request-ID": request_id},
    )

app.include_router(auth.router)
app.include_router(students.router)
app.include_router(teams.router)
app.include_router(admin.router)
app.include_router(faculty.router)


@app.get("/")
def service_root():
    return {
        "service": "Assignment Team Registration API",
        "status": "ok",
        "health": "/health",
    }


def _build_health_response():
    status_info = verify_database_connection()
    if status_info["connected"] and not status_info["missing_tables"]:
        return {
            "status": "ok",
            "database": "connected",
            "target": status_info["target"],
        }
    return JSONResponse(
        status_code=503,
        content={
            "status": "degraded",
            "database": "connected" if status_info["connected"] else "disconnected",
            "target": status_info["target"],
            "missing_tables": status_info["missing_tables"],
            "detail": status_info["message"],
        },
    )


@app.get("/health")
def root_health_check():
    return _build_health_response()


@app.post("/api/webhooks/resend")
async def resend_delivery_webhook(
    request: Request,
    db: Session = Depends(get_db),
):
    raw_body = await request.body()
    ok, err_reason = verify_resend_webhook_signature(raw_body, dict(request.headers))
    if not ok:
        if err_reason == "Webhook signing secret is not configured.":
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=err_reason,
            )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=err_reason or "Invalid webhook signature.",
        )

    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid JSON webhook payload.",
        ) from exc

    if not isinstance(payload, dict):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Webhook payload must be a JSON object.",
        )

    svix_id = (request.headers.get("svix-id") or "").strip() or None
    return process_resend_webhook_event(db, payload, svix_id=svix_id)


@app.get("/api/health")
def health_check():
    return _build_health_response()


@app.get("/api/portal/status", response_model=PortalAvailabilityResponse)
def public_portal_status(db: Session = Depends(get_db)):
    return get_portal_availability(db)
