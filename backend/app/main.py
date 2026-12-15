from contextlib import asynccontextmanager
import logging
import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# Load environment variables from backend/.env and workspace .env at entry point
load_dotenv(Path(__file__).resolve().parents[1] / ".env")
load_dotenv()

from app.config import get_settings
from app.database import SessionLocal, verify_database_connection
from app.routers import admin, auth, students, teams
from app.seed import ensure_seed_data
from app.services.email_service import validate_smtp_config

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

    db_status = verify_database_connection()
    if not db_status["connected"]:
        logger.error("Database startup check failed: %s", db_status["message"])
    elif db_status["missing_tables"]:
        logger.warning("Database schema incomplete: %s", db_status["message"])
    else:
        logger.info(db_status["message"])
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
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition"],
)

app.include_router(auth.router)
app.include_router(students.router)
app.include_router(teams.router)
app.include_router(admin.router)


@app.get("/api/health")
def health_check():
    status_info = verify_database_connection()
    if status_info["connected"] and not status_info["missing_tables"]:
        return {
            "status": "ok",
            "database": "connected",
            "target": status_info["target"],
        }
    return {
        "status": "degraded",
        "database": "connected" if status_info["connected"] else "disconnected",
        "target": status_info["target"],
        "missing_tables": status_info["missing_tables"],
        "detail": status_info["message"],
    }
