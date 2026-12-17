from __future__ import annotations

from datetime import datetime, timezone
import logging

from fastapi import HTTPException, status
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.cache import cache_delete, cache_get_json, cache_set_json
from app.config import get_settings
from app.database import verify_database_connection
from app.models import Admin, PortalServerConfig, ServerControlAuditLog
from app.schemas import (
    PortalAvailabilityResponse,
    ServerActionResponse,
    ServerAuditLogItem,
    ServerStatusResponse,
)

logger = logging.getLogger(__name__)
settings = get_settings()

PORTAL_STATUS_CACHE_KEY = "portal:availability:v1"

STUDENT_PORTAL_MAINTENANCE_MESSAGE = (
    "The Student Portal is currently unavailable. Please contact the administrator or try again later."
)
SERVER_STARTED_MESSAGE = (
    "Server started successfully. Student Portal is now available."
)
SERVER_STOPPED_MESSAGE = (
    "Server stopped successfully. Student Portal access has been disabled."
)


def _is_db_service_protected() -> tuple[bool, str | None]:
    app_sid = settings.RAILWAY_SERVICE_ID.strip()
    pg_sid = settings.RAILWAY_POSTGRES_SERVICE_ID.strip()
    if app_sid and pg_sid and app_sid == pg_sid:
        return (
            False,
            "Blocked for safety: RAILWAY_SERVICE_ID matches RAILWAY_POSTGRES_SERVICE_ID.",
        )
    return True, None


def get_or_create_portal_config(
    db: Session, *, lock: bool = False
) -> PortalServerConfig:
    """Fetch singleton PortalServerConfig row (id=1), creating it cleanly if absent."""
    stmt = select(PortalServerConfig).where(PortalServerConfig.id == 1)
    if lock:
        stmt = stmt.with_for_update()
    cfg = db.execute(stmt).scalars().first()
    if cfg is None:
        cfg = PortalServerConfig(id=1, portal_status="RUNNING")
        db.add(cfg)
        db.commit()
        db.refresh(cfg)
        if lock:
            cfg = (
                db.execute(
                    select(PortalServerConfig)
                    .where(PortalServerConfig.id == 1)
                    .with_for_update()
                )
                .scalars()
                .one()
            )
    return cfg


def invalidate_portal_availability_cache() -> None:
    cache_delete(PORTAL_STATUS_CACHE_KEY)


def get_portal_availability(db: Session) -> PortalAvailabilityResponse:
    cached = cache_get_json(PORTAL_STATUS_CACHE_KEY)
    if isinstance(cached, dict) and "portal_status" in cached:
        return PortalAvailabilityResponse(**cached)

    cfg = get_or_create_portal_config(db)
    portal_status = (cfg.portal_status or "RUNNING").upper()
    available = portal_status == "RUNNING"
    result = PortalAvailabilityResponse(
        portal_status=portal_status,
        available=available,
        message=None if available else STUDENT_PORTAL_MAINTENANCE_MESSAGE,
    )
    cache_set_json(
        PORTAL_STATUS_CACHE_KEY,
        result.model_dump(),
        settings.CACHE_PORTAL_STATUS_TTL_SECONDS,
    )
    return result


def ensure_student_portal_available(db: Session) -> None:
    availability = get_portal_availability(db)
    if not availability.available:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=STUDENT_PORTAL_MAINTENANCE_MESSAGE,
        )


def _record_audit(
    db: Session,
    admin: Admin,
    action: str,
    status_val: str,
    details: str,
) -> None:
    db.add(
        ServerControlAuditLog(
            admin_id=admin.id,
            admin_username=admin.username,
            action=action,
            status=status_val,
            details=details,
        )
    )


def get_server_status(db: Session) -> ServerStatusResponse:
    db_check = verify_database_connection()
    health_status = (
        "Healthy (PostgreSQL Connected)"
        if db_check["connected"]
        else "Degraded (Database Error)"
    )

    cfg = get_or_create_portal_config(db)
    portal_status = (cfg.portal_status or "RUNNING").upper()
    db_protected, _ = _is_db_service_protected()

    logs = (
        db.query(ServerControlAuditLog)
        .order_by(desc(ServerControlAuditLog.created_at), desc(ServerControlAuditLog.id))
        .limit(20)
        .all()
    )

    if portal_status == "RUNNING":
        message = (
            "Student Portal is RUNNING. Students can log in and submit team registrations normally."
        )
    elif portal_status == "STOPPED":
        message = (
            "Student Portal is STOPPED. Student login and team registration APIs are disabled; Admin Portal remains active."
        )
    else:
        message = f"Student Portal transition in progress ({portal_status})."

    return ServerStatusResponse(
        status=portal_status,
        portal_status=portal_status,
        health_status=health_status,
        configured=True,
        can_start=(portal_status == "STOPPED"),
        can_stop=(portal_status == "RUNNING"),
        can_start_independently=True,
        provider="Application Controller",
        environment_configured=True,
        service_configured=True,
        controller_configured=True,
        database_protected=db_protected,
        last_started_at=cfg.last_started_at,
        last_stopped_at=cfg.last_stopped_at,
        updated_at=cfg.updated_at,
        updated_by=cfg.updated_by,
        message=message,
        limitation_notice=None,
        audit_logs=[
            ServerAuditLogItem(
                id=l.id,
                admin_username=l.admin_username,
                action=l.action,
                status=l.status,
                deployment_id=l.deployment_id,
                service_id=l.service_id,
                details=l.details,
                created_at=l.created_at,
            )
            for l in logs
        ],
    )


def trigger_server_start(db: Session, admin: Admin) -> ServerActionResponse:
    cfg = get_or_create_portal_config(db, lock=True)
    current_status = (cfg.portal_status or "RUNNING").upper()
    if current_status == "RUNNING":
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Server is already running.",
        )

    now = datetime.now(timezone.utc)
    cfg.portal_status = "RUNNING"
    cfg.last_started_at = now
    cfg.updated_at = now
    cfg.updated_by = admin.username

    _record_audit(
        db,
        admin,
        "START",
        "SUCCESS",
        f"Student Portal started by administrator '{admin.username}'.",
    )
    db.commit()
    invalidate_portal_availability_cache()
    cache_delete("admin:stats:v1")

    return ServerActionResponse(
        ok=True,
        action="START",
        status="RUNNING",
        message=SERVER_STARTED_MESSAGE,
        timestamp=now,
    )


def trigger_server_stop(db: Session, admin: Admin) -> ServerActionResponse:
    cfg = get_or_create_portal_config(db, lock=True)
    current_status = (cfg.portal_status or "RUNNING").upper()
    if current_status == "STOPPED":
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Server is already stopped.",
        )

    now = datetime.now(timezone.utc)
    cfg.portal_status = "STOPPED"
    cfg.last_stopped_at = now
    cfg.updated_at = now
    cfg.updated_by = admin.username

    _record_audit(
        db,
        admin,
        "STOP",
        "SUCCESS",
        f"Student Portal stopped by administrator '{admin.username}'.",
    )
    db.commit()
    invalidate_portal_availability_cache()
    cache_delete("admin:stats:v1")

    return ServerActionResponse(
        ok=True,
        action="STOP",
        status="STOPPED",
        message=SERVER_STOPPED_MESSAGE,
        timestamp=now,
    )
