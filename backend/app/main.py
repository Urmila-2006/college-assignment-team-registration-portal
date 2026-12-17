from contextlib import asynccontextmanager
import logging
import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

# Load environment variables from backend/.env and workspace .env at entry point
load_dotenv(Path(__file__).resolve().parents[1] / ".env")
load_dotenv()

from app.config import get_settings
from app.database import SessionLocal, get_db, verify_database_connection
from app.routers import admin, auth, students, teams
from app.schemas import PortalAvailabilityResponse
from app.seed import ensure_seed_data
from app.services.email_service import validate_smtp_config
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
    smtp_status = validate_smtp_config(raise_on_error=False)
    if not smtp_status["configured"]:
        logger.warning("SMTP configuration incomplete: %s", smtp_status["error"])
    else:
        logger.info(
            "Gmail SMTP configuration loaded for %s:%s (STARTTLS=%s, SSL=%s).",
            smtp_status["host"],
            smtp_status["port"],
            smtp_status["use_tls"],
            smtp_status["use_ssl"],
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
        if settings.AUTO_SEED_ON_STARTUP:
            try:
                with SessionLocal() as db:
                    ensure_seed_data(db)
            except Exception as exc:
                logger.error("Startup seed failed: %s", type(exc).__name__)
    yield


app = FastAPI(
    title="College Team Registration Portal API",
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


app.add_middleware(
    ProductionCORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_origin_regex=settings.CORS_ORIGIN_REGEX.strip() or None,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition"],
)

app.include_router(auth.router)
app.include_router(students.router)
app.include_router(teams.router)
app.include_router(admin.router)


@app.get("/")
def service_root():
    return {
        "service": "College Team Registration Portal API",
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


@app.get("/api/health")
def health_check():
    return _build_health_response()


@app.get("/api/portal/status", response_model=PortalAvailabilityResponse)
def public_portal_status(db: Session = Depends(get_db)):
    return get_portal_availability(db)
