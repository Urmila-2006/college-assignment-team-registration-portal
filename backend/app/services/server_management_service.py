from __future__ import annotations

from datetime import datetime, timezone
import json
import logging
import urllib.error
import urllib.request

from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import verify_database_connection
from app.models import Admin, ServerControlAuditLog
from app.schemas import ServerActionResponse, ServerAuditLogItem, ServerStatusResponse

logger = logging.getLogger(__name__)
settings = get_settings()

RAILWAY_GRAPHQL_URL = "https://backboard.railway.com/graphql/v2"

_STATUS_MAP = {
    "SUCCESS": "Running",
    "BUILDING": "Starting",
    "DEPLOYING": "Starting",
    "INITIALIZING": "Starting",
    "WAITING": "Starting",
    "QUEUED": "Starting",
    "REMOVING": "Stopping",
    "SLEEPING": "Stopped",
    "REMOVED": "Stopped",
    "CRASHED": "Error",
    "FAILED": "Error",
}


def _railway_graphql(query: str, variables: dict | None = None) -> dict:
    token = settings.RAILWAY_API_TOKEN.strip()
    if not token:
        raise RuntimeError("RAILWAY_API_TOKEN is not configured in backend environment.")
    body = json.dumps({"query": query, "variables": variables or {}}).encode("utf-8")
    req = urllib.request.Request(
        RAILWAY_GRAPHQL_URL,
        data=body,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {token}",
            "User-Agent": "CollegePortal-ServerControl/1.0",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        err_text = exc.read().decode("utf-8", errors="replace")[:300]
        raise RuntimeError(f"Railway API returned HTTP {exc.code}: {err_text}") from exc
    except Exception as exc:
        raise RuntimeError(f"Railway API request failed ({type(exc).__name__}).") from exc

    if payload.get("errors"):
        first_err = payload["errors"][0].get("message", "Unknown Railway API error.")
        raise RuntimeError(f"Railway API error: {first_err}")
    return payload.get("data") or {}


def _is_db_service_protected() -> tuple[bool, str | None]:
    app_sid = settings.RAILWAY_SERVICE_ID.strip()
    pg_sid = settings.RAILWAY_POSTGRES_SERVICE_ID.strip()
    if app_sid and pg_sid and app_sid == pg_sid:
        return (
            False,
            "Blocked for safety: RAILWAY_SERVICE_ID matches RAILWAY_POSTGRES_SERVICE_ID. Database service must never be targeted.",
        )
    return True, None


def _get_latest_deployment() -> tuple[str | None, str | None]:
    env_id = settings.RAILWAY_ENVIRONMENT_ID.strip()
    svc_id = settings.RAILWAY_SERVICE_ID.strip()
    query = """
    query LatestDeployment($input: DeploymentListInput!) {
      deployments(input: $input, first: 1) {
        edges {
          node {
            id
            status
          }
        }
      }
    }
    """
    data = _railway_graphql(
        query,
        {"input": {"environmentId": env_id, "serviceId": svc_id}},
    )
    edges = ((data.get("deployments") or {}).get("edges")) or []
    if not edges:
        return None, None
    node = edges[0].get("node") or {}
    return node.get("id"), node.get("status")


def _record_audit(
    db: Session,
    admin: Admin,
    action: str,
    status_val: str,
    details: str,
    deployment_id: str | None = None,
) -> None:
    svc_id = settings.RAILWAY_SERVICE_ID.strip()
    masked_svc = f"***{svc_id[-4:]}" if len(svc_id) > 4 else None
    masked_dep = f"***{deployment_id[-6:]}" if deployment_id and len(deployment_id) > 6 else deployment_id
    db.add(
        ServerControlAuditLog(
            admin_id=admin.id,
            admin_username=admin.username,
            action=action,
            status=status_val,
            deployment_id=masked_dep,
            service_id=masked_svc,
            details=details,
        )
    )
    db.commit()


def _limitation_note(configured: bool, controller_configured: bool) -> str | None:
    if not configured:
        return (
            "Remote Railway server Start/Stop is disabled because RAILWAY_API_TOKEN, "
            "RAILWAY_ENVIRONMENT_ID, and RAILWAY_SERVICE_ID are not configured in backend environment variables. "
            "To enable remote stop/start without risking PostgreSQL, configure those backend variables and deploy "
            "backend/controller_app.py as an independent controller service (SERVER_CONTROLLER_URL)."
        )
    if not controller_configured:
        return (
            "Direct Railway deploymentStop and serviceInstanceRedeploy are enabled, but no independent "
            "SERVER_CONTROLLER_URL is configured. Note: once the backend application service is stopped, this backend "
            "cannot serve its own Start endpoint—use Railway Dashboard or deploy backend/controller_app.py independently to restart."
        )
    return None


def get_server_status(db: Session) -> ServerStatusResponse:
    db_check = verify_database_connection()
    health_status = "Healthy (PostgreSQL Connected)" if db_check["connected"] else "Degraded (Database Error)"

    token_ok = bool(settings.RAILWAY_API_TOKEN.strip())
    env_ok = bool(settings.RAILWAY_ENVIRONMENT_ID.strip())
    svc_ok = bool(settings.RAILWAY_SERVICE_ID.strip())
    ctrl_ok = bool(settings.SERVER_CONTROLLER_URL.strip())
    db_protected, guard_err = _is_db_service_protected()
    configured = token_ok and env_ok and svc_ok and db_protected

    last_started = (
        db.query(ServerControlAuditLog.created_at)
        .filter(
            ServerControlAuditLog.action == "START",
            ServerControlAuditLog.status == "SUCCESS",
        )
        .order_by(desc(ServerControlAuditLog.created_at))
        .scalar()
    )
    last_stopped = (
        db.query(ServerControlAuditLog.created_at)
        .filter(
            ServerControlAuditLog.action == "STOP",
            ServerControlAuditLog.status == "SUCCESS",
        )
        .order_by(desc(ServerControlAuditLog.created_at))
        .scalar()
    )
    logs = (
        db.query(ServerControlAuditLog)
        .order_by(desc(ServerControlAuditLog.created_at), desc(ServerControlAuditLog.id))
        .limit(15)
        .all()
    )

    ui_status = "Running"
    dep_id = None
    dep_status = None
    message = "Application backend is currently online and responding to API requests."

    if not db_protected and guard_err:
        ui_status = "Error"
        message = guard_err
    elif configured:
        try:
            dep_id, dep_status = _get_latest_deployment()
            if dep_status:
                ui_status = _STATUS_MAP.get(dep_status.upper(), "Running")
                message = f"Railway backend deployment status: {dep_status}."
        except Exception as exc:
            logger.warning("Failed to fetch Railway deployment status: %s", exc)
            ui_status = "Error"
            message = str(exc)

    masked_dep = f"***{dep_id[-6:]}" if dep_id and len(dep_id) > 6 else dep_id

    return ServerStatusResponse(
        status=ui_status,
        health_status=health_status,
        configured=configured,
        can_stop=configured,
        can_start_independently=ctrl_ok and db_protected,
        environment_configured=env_ok,
        service_configured=svc_ok,
        controller_configured=ctrl_ok,
        database_protected=db_protected,
        last_started_at=last_started,
        last_stopped_at=last_stopped,
        active_deployment_id=masked_dep,
        active_deployment_status=dep_status,
        message=message,
        limitation_notice=_limitation_note(configured, ctrl_ok),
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


def trigger_server_stop(db: Session, admin: Admin) -> ServerActionResponse:
    db_protected, guard_err = _is_db_service_protected()
    if not db_protected:
        _record_audit(db, admin, "STOP", "BLOCKED", guard_err or "PostgreSQL service protected.")
        return ServerActionResponse(
            ok=False,
            action="STOP",
            status="Error",
            message=guard_err or "Target service matches PostgreSQL database service ID.",
            timestamp=datetime.now(timezone.utc),
        )

    if not (
        settings.RAILWAY_API_TOKEN.strip()
        and settings.RAILWAY_ENVIRONMENT_ID.strip()
        and settings.RAILWAY_SERVICE_ID.strip()
    ):
        msg = "Railway server stop cannot run: RAILWAY_API_TOKEN, RAILWAY_ENVIRONMENT_ID, and RAILWAY_SERVICE_ID are not configured."
        _record_audit(db, admin, "STOP", "UNCONFIGURED", msg)
        return ServerActionResponse(
            ok=False,
            action="STOP",
            status="Error",
            message=msg,
            timestamp=datetime.now(timezone.utc),
        )

    try:
        dep_id, dep_status = _get_latest_deployment()
        if not dep_id:
            msg = "No active Railway backend deployment found to stop."
            _record_audit(db, admin, "STOP", "ERROR", msg)
            return ServerActionResponse(
                ok=False,
                action="STOP",
                status="Error",
                message=msg,
                timestamp=datetime.now(timezone.utc),
            )
        if (dep_status or "").upper() in ("REMOVED", "SLEEPING"):
            msg = f"Backend deployment is already stopped (status={dep_status})."
            _record_audit(db, admin, "STOP", "ERROR", msg, deployment_id=dep_id)
            return ServerActionResponse(
                ok=False,
                action="STOP",
                status="Stopped",
                message=msg,
                timestamp=datetime.now(timezone.utc),
            )

        mutation = """
        mutation StopDeployment($id: String!) {
          deploymentStop(id: $id)
        }
        """
        _railway_graphql(mutation, {"id": dep_id})
        msg = "Stop command accepted by Railway for the backend application service (PostgreSQL untouched)."
        _record_audit(db, admin, "STOP", "SUCCESS", msg, deployment_id=dep_id)
        masked_dep = f"***{dep_id[-6:]}" if len(dep_id) > 6 else dep_id
        return ServerActionResponse(
            ok=True,
            action="STOP",
            status="Stopping",
            message=msg,
            deployment_id=masked_dep,
            timestamp=datetime.now(timezone.utc),
        )
    except Exception as exc:
        err_msg = str(exc)
        _record_audit(db, admin, "STOP", "ERROR", err_msg)
        return ServerActionResponse(
            ok=False,
            action="STOP",
            status="Error",
            message=err_msg,
            timestamp=datetime.now(timezone.utc),
        )


def trigger_server_start(db: Session, admin: Admin) -> ServerActionResponse:
    db_protected, guard_err = _is_db_service_protected()
    if not db_protected:
        _record_audit(db, admin, "START", "BLOCKED", guard_err or "PostgreSQL service protected.")
        return ServerActionResponse(
            ok=False,
            action="START",
            status="Error",
            message=guard_err or "Target service matches PostgreSQL database service ID.",
            timestamp=datetime.now(timezone.utc),
        )

    ctrl_url = settings.SERVER_CONTROLLER_URL.strip().rstrip("/")
    if ctrl_url:
        try:
            req = urllib.request.Request(
                f"{ctrl_url}/controller/start",
                data=json.dumps({"requested_by": admin.username}).encode("utf-8"),
                headers={
                    "Content-Type": "application/json",
                    "X-Controller-Secret": settings.SERVER_CONTROLLER_SECRET.strip(),
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            msg = data.get("message") or "Independent controller triggered backend start."
            _record_audit(db, admin, "START", "SUCCESS", msg)
            return ServerActionResponse(
                ok=True,
                action="START",
                status="Starting",
                message=msg,
                timestamp=datetime.now(timezone.utc),
            )
        except Exception as exc:
            err_msg = f"Independent controller call failed: {type(exc).__name__}"
            _record_audit(db, admin, "START", "ERROR", err_msg)
            return ServerActionResponse(
                ok=False,
                action="START",
                status="Error",
                message=err_msg,
                timestamp=datetime.now(timezone.utc),
            )

    if not (
        settings.RAILWAY_API_TOKEN.strip()
        and settings.RAILWAY_ENVIRONMENT_ID.strip()
        and settings.RAILWAY_SERVICE_ID.strip()
    ):
        msg = "Railway server start cannot run: RAILWAY_API_TOKEN, RAILWAY_ENVIRONMENT_ID, and RAILWAY_SERVICE_ID are not configured."
        _record_audit(db, admin, "START", "UNCONFIGURED", msg)
        return ServerActionResponse(
            ok=False,
            action="START",
            status="Error",
            message=msg,
            timestamp=datetime.now(timezone.utc),
        )

    try:
        mutation = """
        mutation RedeployBackend($environmentId: String!, $serviceId: String!) {
          serviceInstanceRedeploy(environmentId: $environmentId, serviceId: $serviceId)
        }
        """
        _railway_graphql(
            mutation,
            {
                "environmentId": settings.RAILWAY_ENVIRONMENT_ID.strip(),
                "serviceId": settings.RAILWAY_SERVICE_ID.strip(),
            },
        )
        msg = "Start/Redeploy command accepted by Railway for the backend application service (PostgreSQL untouched)."
        _record_audit(db, admin, "START", "SUCCESS", msg)
        return ServerActionResponse(
            ok=True,
            action="START",
            status="Starting",
            message=msg,
            timestamp=datetime.now(timezone.utc),
        )
    except Exception as exc:
        err_msg = str(exc)
        _record_audit(db, admin, "START", "ERROR", err_msg)
        return ServerActionResponse(
            ok=False,
            action="START",
            status="Error",
            message=err_msg,
            timestamp=datetime.now(timezone.utc),
        )
