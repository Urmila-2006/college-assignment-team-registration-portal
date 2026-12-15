"""College SMTP email delivery, connectivity testing, and individual team delivery tracking."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from email.message import EmailMessage
from email.utils import formataddr
import html
import logging
import os
from pathlib import Path
import re
import socket
import ssl
from typing import Callable

import aiosmtplib
from dotenv import load_dotenv
from sqlalchemy.orm import Session, joinedload

from app.models import EmailLog, Team, TeamMember

load_dotenv(Path(__file__).resolve().parents[2] / ".env")
load_dotenv()

logger = logging.getLogger(__name__)

EMAIL_SUBJECT = "Assignment Team Members"
VALID_EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


def _parse_bool_env(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    val = raw.strip().lower()
    if val in ("1", "true", "yes", "on"):
        return True
    if val in ("0", "false", "no", "off"):
        return False
    raise ValueError(f"Environment variable {name} must be true or false.")


def _get_smtp_credentials() -> tuple[str, str]:
    username = (os.getenv("SMTP_USERNAME") or "").strip()
    password = os.getenv("SMTP_PASSWORD") or ""
    return username, password


def validate_smtp_config(raise_on_error: bool = True) -> dict:
    """Read and validate SMTP_* variables from environment without returning secrets."""
    host = (os.getenv("SMTP_HOST") or "").strip()
    port_raw = (os.getenv("SMTP_PORT") or "587").strip()
    username, password = _get_smtp_credentials()
    from_email = (os.getenv("SMTP_FROM_EMAIL") or "").strip()
    from_name = (os.getenv("SMTP_FROM_NAME") or "Assignment Team Registration Portal").strip()

    try:
        use_tls = _parse_bool_env("SMTP_USE_TLS", True)
        use_ssl = _parse_bool_env("SMTP_USE_SSL", False)
    except ValueError as exc:
        if raise_on_error:
            raise RuntimeError(str(exc)) from exc
        return {
            "configured": False,
            "error": str(exc),
            "host": host or None,
            "port": None,
            "use_tls": True,
            "use_ssl": False,
        }

    try:
        port = int(port_raw)
        if not (1 <= port <= 65535):
            raise ValueError
    except ValueError as exc:
        msg = "SMTP_PORT must be a valid integer between 1 and 65535 (use 587 for Gmail STARTTLS)."
        if raise_on_error:
            raise RuntimeError(msg) from exc
        return {
            "configured": False,
            "error": msg,
            "host": host or None,
            "port": None,
            "use_tls": use_tls,
            "use_ssl": use_ssl,
        }

    missing = []
    if not host:
        missing.append("SMTP_HOST")
    if not username:
        missing.append("SMTP_USERNAME")
    if not password:
        missing.append("SMTP_PASSWORD")
    if not from_email:
        missing.append("SMTP_FROM_EMAIL")

    if missing:
        msg = (
            f"Missing required SMTP environment variable(s): {', '.join(missing)}. "
            "Configure them in backend/.env or Railway Backend Variables."
        )
        if raise_on_error:
            raise RuntimeError(msg)
        return {
            "configured": False,
            "error": msg,
            "host": host or None,
            "port": port,
            "use_tls": use_tls,
            "use_ssl": use_ssl,
        }

    if use_tls and use_ssl:
        msg = "SMTP_USE_TLS and SMTP_USE_SSL cannot both be true. For Gmail port 587, set SMTP_USE_TLS=true and SMTP_USE_SSL=false."
        if raise_on_error:
            raise RuntimeError(msg)
        return {
            "configured": False,
            "error": msg,
            "host": host,
            "port": port,
            "use_tls": use_tls,
            "use_ssl": use_ssl,
        }

    timeout_raw = (os.getenv("SMTP_TIMEOUT_SECONDS") or "15").strip()
    try:
        timeout = max(5, int(timeout_raw))
    except ValueError:
        timeout = 15

    return {
        "configured": True,
        "error": None,
        "host": host,
        "port": port,
        "from_email": from_email,
        "from_name": from_name,
        "use_tls": use_tls,
        "use_ssl": use_ssl,
        "timeout": timeout,
    }


def build_team_confirmation_text(team: Team, recipient: TeamMember) -> str:
    members_sorted = sorted(team.members, key=lambda m: m.member_order)
    leader_member = next(
        (m for m in members_sorted if m.is_leader),
        members_sorted[0] if members_sorted else None,
    )
    leader_name = leader_member.student_name if leader_member else ""

    table_lines = [
        "| S.No | Student Name | Registration Number | Mobile Number | Email Address |",
        "|---|---|---|---|---|",
    ]
    for idx, m in enumerate(members_sorted, start=1):
        table_lines.append(
            f"| {idx} | {m.student_name} | {m.registration_number} | {m.mobile_number} | {m.email} |"
        )
    table_block = "\n".join(table_lines)

    return (
        f"Dear {recipient.student_name},\n\n"
        "Congratulations! You have successfully registered for your assignment group.\n\n"
        "Team Registration Details:\n"
        f"Team Number: {team.team_number}\n"
        f"Group: {team.group_name}\n"
        f"Team Leader Name: {leader_name}\n"
        f"Team Size: {team.team_size}\n\n"
        "Complete Team Details:\n\n"
        f"{table_block}\n\n"
        "Regards,\n"
        "Assignment Team Registration Portal\n"
        "College Administration\n"
    )


def build_team_confirmation_html(team: Team, recipient: TeamMember) -> str:
    members_sorted = sorted(team.members, key=lambda m: m.member_order)
    leader_member = next(
        (m for m in members_sorted if m.is_leader),
        members_sorted[0] if members_sorted else None,
    )
    leader_name = leader_member.student_name if leader_member else ""

    rows_html = []
    for idx, m in enumerate(members_sorted, start=1):
        rows_html.append(
            "<tr>"
            f"<td style='padding:8px;border:1px solid #cbd5e1;text-align:center;'>{idx}</td>"
            f"<td style='padding:8px;border:1px solid #cbd5e1;'>{html.escape(m.student_name)}</td>"
            f"<td style='padding:8px;border:1px solid #cbd5e1;font-family:monospace;'>{html.escape(m.registration_number)}</td>"
            f"<td style='padding:8px;border:1px solid #cbd5e1;'>{html.escape(m.mobile_number)}</td>"
            f"<td style='padding:8px;border:1px solid #cbd5e1;'>{html.escape(m.email)}</td>"
            "</tr>"
        )

    return (
        "<div style='font-family:Segoe UI,Arial,sans-serif;color:#010D47;line-height:1.5;'>"
        f"<p>Dear <strong>{html.escape(recipient.student_name)}</strong>,</p>"
        "<p>Congratulations! You have successfully registered for your assignment group.</p>"
        "<p><strong>Team Registration Details:</strong><br/>"
        f"Team Number: <strong>{html.escape(team.team_number)}</strong><br/>"
        f"Group: <strong>{html.escape(team.group_name)}</strong><br/>"
        f"Team Leader Name: <strong>{html.escape(leader_name)}</strong><br/>"
        f"Team Size: <strong>{team.team_size}</strong></p>"
        "<p><strong>Complete Team Details:</strong></p>"
        "<table style='border-collapse:collapse;width:100%;max-width:720px;font-size:13px;'>"
        "<thead><tr style='background:#010D47;color:#ffffff;'>"
        "<th style='padding:8px;border:1px solid #010D47;'>S.No</th>"
        "<th style='padding:8px;border:1px solid #010D47;text-align:left;'>Student Name</th>"
        "<th style='padding:8px;border:1px solid #010D47;text-align:left;'>Registration Number</th>"
        "<th style='padding:8px;border:1px solid #010D47;text-align:left;'>Mobile Number</th>"
        "<th style='padding:8px;border:1px solid #010D47;text-align:left;'>Email Address</th>"
        "</tr></thead>"
        f"<tbody>{''.join(rows_html)}</tbody>"
        "</table>"
        "<p style='margin-top:20px;'>Regards,<br/>"
        "Assignment Team Registration Portal<br/>"
        "College Administration</p>"
        "</div>"
    )


def build_individual_email_message(
    team: Team, recipient: TeamMember, from_header: str
) -> EmailMessage:
    msg = EmailMessage()
    msg["Subject"] = EMAIL_SUBJECT
    msg["From"] = from_header
    # Strictly single recipient in To header; never set Cc or Bcc.
    msg["To"] = recipient.email.strip()
    msg.set_content(build_team_confirmation_text(team, recipient))
    msg.add_alternative(build_team_confirmation_html(team, recipient), subtype="html")
    return msg


def _resolve_from_header() -> str:
    cfg = validate_smtp_config(raise_on_error=False)
    username, _ = _get_smtp_credentials()
    from_email = cfg.get("from_email") or username or "noreply@college.edu"
    from_name = cfg.get("from_name") or "Assignment Team Registration Portal"
    return formataddr((from_name, from_email))


def _format_smtp_error(exc: Exception, host: str, port: int) -> str:
    if isinstance(exc, aiosmtplib.SMTPAuthenticationError):
        return (
            f"SMTP authentication failed for {host}:{port} (code {exc.code}). "
            "Verify SMTP_USERNAME and your Gmail App Password in SMTP_PASSWORD."
        )
    if isinstance(exc, aiosmtplib.SMTPConnectError):
        reason = str(exc).strip()
        base = f"Unable to connect to SMTP server {host}:{port}"
        if reason:
            base = f"{base} ({reason[:180]})"
        return (
            f"{base}. Note: Railway Free/Trial plans block outbound SMTP ports 465/587; "
            "verify your Railway plan/egress or try port 587 STARTTLS."
        )
    if isinstance(exc, aiosmtplib.SMTPRecipientsRefused):
        return "Recipient email address was rejected by the SMTP server."
    if isinstance(exc, aiosmtplib.SMTPException):
        return f"SMTP error ({type(exc).__name__}): {str(exc)[:300]}"
    if isinstance(exc, (TimeoutError, OSError)):
        return f"SMTP network/timeout error connecting to {host}:{port}: {type(exc).__name__} ({str(exc)[:180]})"
    if isinstance(exc, RuntimeError):
        return str(exc)
    return f"SMTP error ({type(exc).__name__}): {str(exc)[:300]}"


def _open_ipv4_socket(host: str, port: int, timeout: int) -> socket.socket | None:
    """Resolve IPv4 explicitly to avoid broken container IPv6 routes."""
    try:
        infos = socket.getaddrinfo(host, port, socket.AF_INET, socket.SOCK_STREAM)
    except OSError:
        return None
    for family, socktype, proto, _, sockaddr in infos:
        sock = None
        try:
            sock = socket.socket(family, socktype, proto)
            sock.settimeout(timeout)
            sock.connect(sockaddr)
            sock.setblocking(False)
            return sock
        except OSError:
            if sock is not None:
                try:
                    sock.close()
                except OSError:
                    pass
    return None


async def _aiosmtplib_send(msg: EmailMessage) -> None:
    cfg = validate_smtp_config(raise_on_error=True)
    username, password = _get_smtp_credentials()
    ssl_ctx = ssl.create_default_context()
    sock = await asyncio.to_thread(
        _open_ipv4_socket, cfg["host"], cfg["port"], cfg["timeout"]
    )
    if sock is not None:
        await aiosmtplib.send(
            msg,
            hostname=cfg["host"],
            port=None,
            sock=sock,
            username=username,
            password=password,
            start_tls=cfg["use_tls"],
            use_tls=cfg["use_ssl"],
            timeout=cfg["timeout"],
            tls_context=ssl_ctx,
        )
        return

    await aiosmtplib.send(
        msg,
        hostname=cfg["host"],
        port=cfg["port"],
        username=username,
        password=password,
        start_tls=cfg["use_tls"],
        use_tls=cfg["use_ssl"],
        timeout=cfg["timeout"],
        tls_context=ssl_ctx,
    )


def _smtp_send(msg: EmailMessage) -> None:
    cfg = validate_smtp_config(raise_on_error=True)
    host = cfg["host"]
    port = cfg["port"]
    recipient_addr = msg["To"]
    try:
        asyncio.run(_aiosmtplib_send(msg))
    except Exception as exc:
        err_msg = _format_smtp_error(exc, host, port)
        logger.error(
            "Failed sending email to %s via %s:%s: %s",
            recipient_addr,
            host,
            port,
            err_msg,
        )
        raise RuntimeError(err_msg) from exc


async def async_test_smtp_connection(
    recipient_email: str | None = None,
    send_fn: Callable[[EmailMessage], None] | None = None,
) -> dict:
    cfg = validate_smtp_config(raise_on_error=False)
    host = cfg.get("host")
    port = cfg.get("port") or 587
    use_tls = bool(cfg.get("use_tls", True))
    use_ssl = bool(cfg.get("use_ssl", False))

    target_email = recipient_email.strip().lower() if recipient_email else None
    if target_email and not VALID_EMAIL_RE.match(target_email):
        return {
            "ok": False,
            "message": "Enter a valid test recipient email address.",
            "host": host,
            "port": port,
            "use_tls": use_tls,
            "use_ssl": use_ssl,
            "test_email_sent": False,
            "recipient_email": target_email,
        }

    if not cfg.get("configured"):
        return {
            "ok": False,
            "message": cfg.get("error") or "SMTP configuration is incomplete.",
            "host": host,
            "port": port,
            "use_tls": use_tls,
            "use_ssl": use_ssl,
            "test_email_sent": False,
            "recipient_email": target_email,
        }

    try:
        if target_email:
            msg = EmailMessage()
            msg["Subject"] = "SMTP Test - College Team Registration Portal"
            msg["From"] = _resolve_from_header()
            msg["To"] = target_email
            msg.set_content(
                "This is a test email from the College Team Registration Portal.\n\n"
                f"SMTP Host: {host}\nPort: {port}\nSTARTTLS: {use_tls}\nSSL: {use_ssl}\n\n"
                "SMTP authentication and delivery are working."
            )
            if send_fn is not None:
                send_fn(msg)
            else:
                await _aiosmtplib_send(msg)
            logger.info("SMTP test email sent to %s via %s:%s", target_email, host, port)
            return {
                "ok": True,
                "message": f"SMTP test email was sent successfully to {target_email} via {host}:{port}.",
                "host": host,
                "port": port,
                "use_tls": use_tls,
                "use_ssl": use_ssl,
                "test_email_sent": True,
                "recipient_email": target_email,
            }

        username, password = _get_smtp_credentials()
        ssl_ctx = ssl.create_default_context()
        sock = await asyncio.to_thread(
            _open_ipv4_socket, cfg["host"], cfg["port"], cfg["timeout"]
        )
        client_kwargs = {
            "hostname": cfg["host"],
            "port": None if sock is not None else cfg["port"],
            "sock": sock,
            "start_tls": cfg["use_tls"],
            "use_tls": cfg["use_ssl"],
            "timeout": cfg["timeout"],
            "tls_context": ssl_ctx,
        }
        async with aiosmtplib.SMTP(**client_kwargs) as client:
            await client.login(username, password)
            await client.noop()
        logger.info("SMTP connectivity test succeeded for %s:%s", host, port)
        return {
            "ok": True,
            "message": f"SMTP connection and authentication succeeded for {host}:{port}.",
            "host": host,
            "port": port,
            "use_tls": use_tls,
            "use_ssl": use_ssl,
            "test_email_sent": False,
            "recipient_email": None,
        }
    except Exception as exc:
        err_msg = _format_smtp_error(exc, host or "unconfigured", port)
        logger.error("SMTP test failed for %s:%s: %s", host or "unconfigured", port, err_msg)
        return {
            "ok": False,
            "message": err_msg,
            "host": host,
            "port": port,
            "use_tls": use_tls,
            "use_ssl": use_ssl,
            "test_email_sent": False,
            "recipient_email": target_email,
        }


def test_smtp_connection(
    recipient_email: str | None = None,
    send_fn: Callable[[EmailMessage], None] | None = None,
) -> dict:
    return asyncio.run(
        async_test_smtp_connection(recipient_email=recipient_email, send_fn=send_fn)
    )


def ensure_team_email_logs(db: Session, team: Team) -> list[EmailLog]:
    existing_by_email = {
        log.recipient_email.strip().lower(): log
        for log in db.query(EmailLog).filter(EmailLog.team_id == team.id).all()
    }
    members_sorted = sorted(team.members, key=lambda m: m.member_order)
    seen_emails: set[str] = set()
    logs: list[EmailLog] = []

    for member in members_sorted:
        addr = member.email.strip().lower()
        if addr in seen_emails:
            continue
        seen_emails.add(addr)

        if addr in existing_by_email:
            logs.append(existing_by_email[addr])
        else:
            log = EmailLog(
                team_id=team.id,
                team_member_id=member.id,
                recipient_name=member.student_name,
                recipient_email=addr,
                subject=EMAIL_SUBJECT,
                status="PENDING",
                attempts=0,
            )
            db.add(log)
            existing_by_email[addr] = log
            logs.append(log)

    db.commit()
    return logs


def send_team_confirmation_emails(
    db: Session,
    team_id: int,
    send_fn: Callable[[EmailMessage], None] | None = None,
) -> dict:
    team = (
        db.query(Team)
        .options(joinedload(Team.members), joinedload(Team.email_logs))
        .populate_existing()
        .filter(Team.id == team_id)
        .first()
    )
    if team is None:
        raise ValueError(f"Team {team_id} not found.")

    from_header = _resolve_from_header()
    logs = ensure_team_email_logs(db, team)
    log_ids = [log.id for log in logs]
    members_by_id = {m.id: m for m in team.members}
    members_by_email = {m.email.strip().lower(): m for m in team.members}
    sender = send_fn or _smtp_send

    attempted_now = 0
    sent_now = 0
    failed_now = 0
    skipped_already_sent = 0
    abort_transport_error: str | None = None

    for log_id in log_ids:
        log = db.query(EmailLog).filter(EmailLog.id == log_id).one()
        if log.status == "SENT":
            skipped_already_sent += 1
            continue

        attempted_now += 1
        if abort_transport_error is not None:
            log.status = "FAILED"
            log.attempts += 1
            log.error_message = abort_transport_error[:500]
            db.commit()
            failed_now += 1
            continue

        recipient = members_by_id.get(log.team_member_id) or members_by_email.get(
            log.recipient_email.lower()
        )
        if recipient is None:
            log.status = "FAILED"
            log.attempts += 1
            log.error_message = "Associated team member record not found."
            db.commit()
            failed_now += 1
            continue

        addr = log.recipient_email.strip()
        if not VALID_EMAIL_RE.match(addr):
            log.status = "FAILED"
            log.attempts += 1
            log.error_message = "Invalid recipient email address."
            db.commit()
            failed_now += 1
            continue

        msg = build_individual_email_message(team, recipient, from_header)
        try:
            sender(msg)
        except Exception as exc:
            err_text = str(exc)[:500]
            log.status = "FAILED"
            log.attempts += 1
            log.error_message = err_text
            db.commit()
            failed_now += 1
            if send_fn is None and (
                "Unable to connect to SMTP server" in err_text
                or "SMTP network/timeout error" in err_text
                or "SMTP authentication failed" in err_text
            ):
                abort_transport_error = err_text
        else:
            log.status = "SENT"
            log.attempts += 1
            log.error_message = None
            log.sent_at = datetime.now(timezone.utc)
            db.commit()
            sent_now += 1

    all_logs = (
        db.query(EmailLog)
        .filter(EmailLog.team_id == team.id)
        .order_by(EmailLog.id.asc())
        .all()
    )
    return {
        "team_id": team.id,
        "team_number": team.team_number,
        "total_recipients": len(all_logs),
        "attempted_now": attempted_now,
        "sent_now": sent_now,
        "failed_now": failed_now,
        "skipped_already_sent": skipped_already_sent,
        "total_sent": sum(1 for l in all_logs if l.status == "SENT"),
        "total_failed": sum(1 for l in all_logs if l.status == "FAILED"),
        "total_pending": sum(1 for l in all_logs if l.status == "PENDING"),
    }


def retry_all_failed_emails(
    db: Session,
    send_fn: Callable[[EmailMessage], None] | None = None,
) -> dict:
    team_ids = [
        row[0]
        for row in db.query(EmailLog.team_id)
        .filter(EmailLog.status.in_(("FAILED", "PENDING")))
        .distinct()
        .all()
    ]
    teams_processed = 0
    sent_now = 0
    failed_now = 0
    skipped_already_sent = 0

    for tid in team_ids:
        res = send_team_confirmation_emails(db, tid, send_fn=send_fn)
        teams_processed += 1
        sent_now += res["sent_now"]
        failed_now += res["failed_now"]
        skipped_already_sent += res["skipped_already_sent"]

    return {
        "teams_processed": teams_processed,
        "sent_now": sent_now,
        "failed_now": failed_now,
        "skipped_already_sent": skipped_already_sent,
    }


def send_all_registered_team_emails(
    db: Session,
    send_fn: Callable[[EmailMessage], None] | None = None,
) -> dict:
    """Admin-triggered bulk send across all registered teams, skipping already-SENT recipients."""
    team_ids = [
        row[0] for row in db.query(Team.id).order_by(Team.team_number.asc()).all()
    ]
    teams_processed = 0
    sent_now = 0
    failed_now = 0
    skipped_already_sent = 0

    for tid in team_ids:
        res = send_team_confirmation_emails(db, tid, send_fn=send_fn)
        teams_processed += 1
        sent_now += res["sent_now"]
        failed_now += res["failed_now"]
        skipped_already_sent += res["skipped_already_sent"]

    return {
        "teams_processed": teams_processed,
        "sent_now": sent_now,
        "failed_now": failed_now,
        "skipped_already_sent": skipped_already_sent,
    }
