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
FACULTY_SELECTION_MAINTENANCE_MESSAGE = (
    "Faculty Selection Server is currently stopped. Faculty selection and team allocation operations are unavailable."
)
FACULTY_SERVER_STARTED_MESSAGE = (
    "Faculty Selection Server started successfully. Faculty selection is now available."
)
FACULTY_SERVER_STOPPED_MESSAGE = (
    "Faculty Selection Server stopped successfully. Faculty selection has been disabled."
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
        cfg = PortalServerConfig(
            id=1,
            portal_status="RUNNING",
            faculty_selection_status="RUNNING",
        )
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
    if (
        isinstance(cached, dict)
        and "portal_status" in cached
        and "faculty_selection_status" in cached
    ):
        return PortalAvailabilityResponse(**cached)

    cfg = get_or_create_portal_config(db)
    portal_status = (cfg.portal_status or "RUNNING").upper()
    available = portal_status == "RUNNING"
    faculty_status = (cfg.faculty_selection_status or "RUNNING").upper()
    faculty_available = faculty_status == "RUNNING"
    result = PortalAvailabilityResponse(
        portal_status=portal_status,
        available=available,
        message=None if available else STUDENT_PORTAL_MAINTENANCE_MESSAGE,
        team_selection_status=portal_status,
        faculty_selection_status=faculty_status,
        faculty_selection_available=faculty_available,
        faculty_selection_message=(
            None if faculty_available else FACULTY_SELECTION_MAINTENANCE_MESSAGE
        ),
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


def ensure_faculty_selection_available(db: Session) -> None:
    availability = get_portal_availability(db)
    if not availability.faculty_selection_available:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=FACULTY_SELECTION_MAINTENANCE_MESSAGE,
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
    faculty_status = (cfg.faculty_selection_status or "RUNNING").upper()
    db_protected, _ = _is_db_service_protected()

    logs = (
        db.query(ServerControlAuditLog)
        .order_by(desc(ServerControlAuditLog.created_at), desc(ServerControlAuditLog.id))
        .limit(20)
        .all()
    )

    if portal_status == "RUNNING":
        message = (
            "Team Selection Server is RUNNING. Students can log in and submit team registrations normally."
        )
    elif portal_status == "STOPPED":
        message = (
            "Team Selection Server is STOPPED. Student login and team registration APIs are disabled; Admin Portal remains active."
        )
    else:
        message = f"Team Selection Server transition in progress ({portal_status})."

    if faculty_status == "RUNNING":
        faculty_message = (
            "Faculty Selection Server is RUNNING. Faculty selection and team allocation operations are enabled."
        )
    elif faculty_status == "STOPPED":
        faculty_message = (
            "Faculty Selection Server is STOPPED. Faculty selection and team allocation operations are disabled."
        )
    else:
        faculty_message = f"Faculty Selection Server transition in progress ({faculty_status})."

    return ServerStatusResponse(
        status=portal_status,
        portal_status=portal_status,
        team_selection_status=portal_status,
        faculty_selection_status=faculty_status,
        health_status=health_status,
        configured=True,
        can_start=(portal_status == "STOPPED"),
        can_stop=(portal_status == "RUNNING"),
        faculty_can_start=(faculty_status == "STOPPED"),
        faculty_can_stop=(faculty_status == "RUNNING"),
        can_start_independently=True,
        provider="Application Controller",
        environment_configured=True,
        service_configured=True,
        controller_configured=True,
        database_protected=db_protected,
        last_started_at=cfg.last_started_at,
        last_stopped_at=cfg.last_stopped_at,
        faculty_last_started_at=cfg.faculty_last_started_at,
        faculty_last_stopped_at=cfg.faculty_last_stopped_at,
        updated_at=cfg.updated_at,
        updated_by=cfg.updated_by,
        message=message,
        faculty_message=faculty_message,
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


def _toggle_server_target(
    db: Session,
    admin: Admin,
    *,
    target: str,
    target_status: str,
) -> ServerActionResponse:
    """Start or stop either 'team_selection' or 'faculty_selection' independently."""
    cfg = get_or_create_portal_config(db, lock=True)
    is_faculty = target == "faculty_selection"
    current_status = (
        (cfg.faculty_selection_status if is_faculty else cfg.portal_status) or "RUNNING"
    ).upper()
    label = "Faculty Selection Server" if is_faculty else "Team Selection Server"

    if current_status == target_status:
        db.rollback()
        verb = "running" if target_status == "RUNNING" else "stopped"
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"{label} is already {verb}.",
        )

    now = datetime.now(timezone.utc)
    if is_faculty:
        cfg.faculty_selection_status = target_status
        if target_status == "RUNNING":
            cfg.faculty_last_started_at = now
            response_msg = FACULTY_SERVER_STARTED_MESSAGE
        else:
            cfg.faculty_last_stopped_at = now
            response_msg = FACULTY_SERVER_STOPPED_MESSAGE
    else:
        cfg.portal_status = target_status
        if target_status == "RUNNING":
            cfg.last_started_at = now
            response_msg = SERVER_STARTED_MESSAGE
        else:
            cfg.last_stopped_at = now
            response_msg = SERVER_STOPPED_MESSAGE

    audit_action = "START" if target_status == "RUNNING" else "STOP"

    cfg.updated_at = now
    cfg.updated_by = admin.username

    action_word = "started" if target_status == "RUNNING" else "stopped"
    _record_audit(
        db,
        admin,
        audit_action,
        "SUCCESS",
        f"{label} {action_word} by administrator '{admin.username}'.",
    )
    db.commit()
    invalidate_portal_availability_cache()
    cache_delete("admin:stats:v1")

    return ServerActionResponse(
        ok=True,
        action="START" if target_status == "RUNNING" else "STOP",
        status=target_status,
        message=response_msg,
        server_target=target,
        team_selection_status=(cfg.portal_status or "RUNNING").upper(),
        faculty_selection_status=(cfg.faculty_selection_status or "RUNNING").upper(),
        timestamp=now,
    )


def trigger_server_start(db: Session, admin: Admin) -> ServerActionResponse:
    return _toggle_server_target(
        db, admin, target="team_selection", target_status="RUNNING"
    )


def trigger_server_stop(db: Session, admin: Admin) -> ServerActionResponse:
    return _toggle_server_target(
        db, admin, target="team_selection", target_status="STOPPED"
    )


def trigger_faculty_server_start(db: Session, admin: Admin) -> ServerActionResponse:
    return _toggle_server_target(
        db, admin, target="faculty_selection", target_status="RUNNING"
    )


def trigger_faculty_server_stop(db: Session, admin: Admin) -> ServerActionResponse:
    return _toggle_server_target(
        db, admin, target="faculty_selection", target_status="STOPPED"
    )
