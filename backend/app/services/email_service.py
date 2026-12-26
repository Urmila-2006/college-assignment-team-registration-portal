"""Resend-only HTTPS API email delivery, webhook tracking, and individual team notifications."""

from __future__ import annotations

import base64
from datetime import datetime, timezone
from email.message import EmailMessage
from email.utils import formataddr, parseaddr
import hashlib
import hmac
import html
import logging
import os
from pathlib import Path
import re
import socket
import ssl
import threading
import time
from typing import Callable

from dotenv import load_dotenv
import httpx
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, joinedload

from app.config import get_settings
from app.database import SessionLocal
from app.models import EmailLog, SystemEmailSetting, Team, TeamMember

load_dotenv(Path(__file__).resolve().parents[2] / ".env")
load_dotenv()

logger = logging.getLogger(__name__)
settings = get_settings()

EMAIL_SUBJECT = "Assignment Team Members"
RESEND_API_ENDPOINT = "https://api.resend.com/emails"
VALID_EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
DISALLOWED_SENDER_DOMAINS = {"gmail.com", "googlemail.com"}
PLACEHOLDER_SENDER_DOMAINS = {
    "yourdomain.com",
    "yourdomain.edu",
    "example.com",
    "example.org",
    "example.net",
}


def _parse_sender_value(raw_from: str | None) -> tuple[str, str]:
    """Parse 'Display Name <addr@domain>' or 'addr@domain' into (name, lowercase_email)."""
    cleaned = (raw_from or "").strip()
    if not cleaned:
        return "", ""
    name, addr = parseaddr(cleaned)
    return name.strip(), addr.strip().lower()


def _extract_sender_domain(sender_email: str | None) -> str | None:
    addr = (sender_email or "").strip().lower()
    if "@" not in addr:
        return None
    return addr.rsplit("@", 1)[1].strip() or None


def validate_sender_email(sender_email: str | None) -> tuple[bool, str | None]:
    """Validate that the sender address is a valid email on a non-Gmail, non-placeholder domain."""
    addr = (sender_email or "").strip().lower()
    if not addr or not VALID_EMAIL_RE.match(addr):
        return (
            False,
            "Sender email (EMAIL_FROM) is not configured or invalid. "
            "Set EMAIL_FROM to an address on your verified Resend domain.",
        )
    domain = addr.rsplit("@", 1)[1].lower()
    if domain in DISALLOWED_SENDER_DOMAINS:
        return (
            False,
            "Gmail addresses (@gmail.com) cannot be used as the Resend sender address. "
            "Set EMAIL_FROM to an address on your verified Resend domain, and keep your Gmail address in RESEND_REPLY_TO.",
        )
    if domain in PLACEHOLDER_SENDER_DOMAINS:
        return (
            False,
            f"Sender domain '{domain}' is a placeholder. "
            "Set EMAIL_FROM to an address on your verified Resend domain.",
        )
    return True, None


def _derive_encryption_key() -> bytes:
    secret = (
        (os.getenv("EMAIL_ENCRYPTION_KEY") or settings.EMAIL_ENCRYPTION_KEY or "").strip()
        or (os.getenv("JWT_SECRET_KEY") or settings.JWT_SECRET_KEY or "").strip()
        or "dev-only-change-in-production-secret-key"
    )
    return hashlib.sha256(f"email-secret:{secret}".encode("utf-8")).digest()


def encrypt_secret(plaintext: str | None) -> str | None:
    if not plaintext:
        return None
    key = _derive_encryption_key()
    nonce = os.urandom(16)
    data = plaintext.encode("utf-8")
    stream = bytearray()
    counter = 0
    while len(stream) < len(data):
        stream.extend(
            hashlib.sha256(key + nonce + counter.to_bytes(4, "big")).digest()
        )
        counter += 1
    cipher = bytes(b ^ s for b, s in zip(data, stream))
    tag = hmac.new(key, nonce + cipher, hashlib.sha256).digest()
    return "v1:" + base64.urlsafe_b64encode(nonce + tag + cipher).decode("ascii")


def decrypt_secret(token: str | None) -> str | None:
    if not token:
        return None
    if not token.startswith("v1:"):
        return token
    try:
        raw = base64.urlsafe_b64decode(token[3:].encode("ascii"))
        if len(raw) < 48:
            return None
        nonce, tag, cipher = raw[:16], raw[16:48], raw[48:]
        key = _derive_encryption_key()
        expected = hmac.new(key, nonce + cipher, hashlib.sha256).digest()
        if not hmac.compare_digest(tag, expected):
            return None
        stream = bytearray()
        counter = 0
        while len(stream) < len(cipher):
            stream.extend(
                hashlib.sha256(key + nonce + counter.to_bytes(4, "big")).digest()
            )
            counter += 1
        return bytes(b ^ s for b, s in zip(cipher, stream)).decode("utf-8")
    except Exception:
        return None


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


def _get_or_create_system_settings(db: Session) -> SystemEmailSetting:
    row = db.query(SystemEmailSetting).filter(SystemEmailSetting.id == 1).first()
    if row is None:
        row = SystemEmailSetting(id=1)
        db.add(row)
        db.commit()
        db.refresh(row)
    return row


def get_effective_email_config(db: Session | None = None) -> dict:
    """Resolve effective Resend configuration (environment variables first, DB fallback)."""
    db_row: SystemEmailSetting | None = None
    if db is not None:
        try:
            db_row = (
                db.query(SystemEmailSetting)
                .filter(SystemEmailSetting.id == 1)
                .first()
            )
        except Exception:
            logger.exception("Failed to read system_settings row; rolling back session")
            try:
                db.rollback()
            except Exception:
                pass
            db_row = None

    raw_env_from = (
        os.getenv("EMAIL_FROM")
        or settings.EMAIL_FROM
        or os.getenv("RESEND_FROM")
        or settings.RESEND_FROM
        or os.getenv("RESEND_FROM_EMAIL")
        or settings.RESEND_FROM_EMAIL
        or ""
    ).strip()
    parsed_from_name, parsed_from_email = _parse_sender_value(raw_env_from)

    env_from_name = (
        os.getenv("RESEND_FROM_NAME")
        or settings.RESEND_FROM_NAME
        or "Assignment Team Registration Portal"
    ).strip()
    env_reply_to = (os.getenv("RESEND_REPLY_TO") or settings.RESEND_REPLY_TO or "").strip()
    env_resend_key = (os.getenv("RESEND_API_KEY") or settings.RESEND_API_KEY or "").strip()
    env_webhook_secret = (
        os.getenv("RESEND_WEBHOOK_SECRET") or settings.RESEND_WEBHOOK_SECRET or ""
    ).strip()

    db_resend_key = decrypt_secret(db_row.resend_api_key_encrypted) if db_row else None
    resend_api_key = (env_resend_key or db_resend_key or "").strip()

    db_sender_email = (
        _parse_sender_value(db_row.sender_email)[1]
        if db_row and db_row.sender_email
        else ""
    )
    from_email = (parsed_from_email or db_sender_email or "").strip().lower()
    from_name = (
        parsed_from_name
        or (db_row.sender_name if db_row and db_row.sender_name else "")
        or env_from_name
        or "Assignment Team Registration Portal"
    ).strip()
    reply_to = (
        env_reply_to
        or (db_row.reply_to_email if db_row and db_row.reply_to_email else "")
        or ""
    ).strip()

    sender_valid, sender_error = validate_sender_email(from_email)
    resend_configured = bool(resend_api_key.startswith("re_") and sender_valid)
    has_webhook_secret = bool(env_webhook_secret)

    timeout_raw = (
        os.getenv("EMAIL_TIMEOUT_SECONDS")
        or os.getenv("RESEND_TIMEOUT_SECONDS")
        or str(settings.EMAIL_TIMEOUT_SECONDS or 15)
    ).strip()
    try:
        timeout = max(5, int(timeout_raw))
    except ValueError:
        timeout = 15

    retries_raw = (
        os.getenv("EMAIL_MAX_RETRIES") or str(settings.EMAIL_MAX_RETRIES or 3)
    ).strip()
    try:
        max_retries = max(1, min(5, int(retries_raw)))
    except ValueError:
        max_retries = 3

    return {
        "from_email": from_email or None,
        "from_name": from_name,
        "reply_to": reply_to or None,
        "sender_error": sender_error,
        "resend_api_key": resend_api_key,
        "has_resend_api_key": bool(resend_api_key.startswith("re_")),
        "has_webhook_secret": has_webhook_secret,
        "primary_provider": "RESEND",
        "fallback_provider": None,
        "resend_configured": resend_configured,
        "resend_status": "CONFIGURED" if resend_configured else "UNCONFIGURED",
        "config_status": "ACTIVE" if resend_configured else "UNCONFIGURED",
        "source": (
            "environment"
            if (env_resend_key or parsed_from_email)
            else (
                "database"
                if db_row and (db_row.sender_email or db_row.resend_api_key_encrypted)
                else "environment"
            )
        ),
        "updated_at": db_row.updated_at if db_row else None,
        "timeout": timeout,
        "max_retries": max_retries,
    }


def get_email_config_status(db: Session) -> dict:
    """Return masked Resend configuration status (never returns raw API keys or webhook secrets)."""
    cfg = get_effective_email_config(db)
    sender_domain = _extract_sender_domain(cfg["from_email"])
    domain_warning: str | None = None
    if cfg.get("sender_error"):
        domain_warning = cfg["sender_error"]
    elif sender_domain and db is not None:
        try:
            recent_403 = (
                db.query(EmailLog.error_message)
                .filter(
                    EmailLog.status == "FAILED",
                    EmailLog.error_message.ilike("%not verified in resend%"),
                )
                .order_by(EmailLog.updated_at.desc())
                .first()
            )
            if recent_403 and recent_403[0] and sender_domain in recent_403[0].lower():
                domain_warning = (
                    f"Your sending domain ({sender_domain}) is not verified in Resend. "
                    "Verify the domain and its DNS records before sending emails."
                )
        except Exception:
            try:
                db.rollback()
            except Exception:
                pass
    return {
        "sender_email": cfg["from_email"],
        "sender_name": cfg["from_name"],
        "sender_domain": sender_domain,
        "reply_to_email": cfg["reply_to"],
        "has_resend_api_key": cfg["has_resend_api_key"],
        "has_webhook_secret": cfg["has_webhook_secret"],
        "primary_provider": "RESEND",
        "resend_status": cfg["resend_status"],
        "config_status": "DOMAIN_UNVERIFIED" if domain_warning else cfg["config_status"],
        "domain_verification_warning": domain_warning,
        "source": cfg["source"],
        "updated_at": cfg["updated_at"],
    }


def save_email_config(db: Session, payload) -> dict:
    """Persist Resend settings to system_settings with encrypted API key."""
    row = _get_or_create_system_settings(db)
    row.sender_email = (payload.sender_email or "").strip().lower() or None
    row.sender_name = (
        (payload.sender_name or "").strip() or "Assignment Team Registration Portal"
    )
    row.reply_to_email = (payload.reply_to_email or "").strip().lower() or None
    if payload.resend_api_key is not None and payload.resend_api_key.strip() != "":
        row.resend_api_key_encrypted = encrypt_secret(payload.resend_api_key.strip())
    db.flush()

    effective = get_effective_email_config(db)
    row.config_status = effective["config_status"]
    db.commit()
    db.refresh(row)
    return get_email_config_status(db)


def _probe_resend_connectivity(
    api_key: str, timeout: float = 8.0, sender_domain: str | None = None
) -> tuple[bool, str]:
    """Verify DNS, IPv4/TLS connectivity, API key, and sender domain verification on api.resend.com."""
    try:
        socket.getaddrinfo("api.resend.com", 443, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        return False, f"DNS resolution failed for api.resend.com: {exc}"

    http_timeout = httpx.Timeout(timeout, connect=min(5.0, timeout), read=timeout)
    last_err = "Unable to connect to https://api.resend.com"
    for use_ipv4 in (False, True):
        transport = httpx.HTTPTransport(local_address="0.0.0.0") if use_ipv4 else None
        try:
            with httpx.Client(timeout=http_timeout, transport=transport) as client:
                resp = client.get(
                    "https://api.resend.com/domains",
                    headers={"Authorization": f"Bearer {api_key}"},
                )
            if resp.status_code == 200:
                if sender_domain and sender_domain != "resend.dev":
                    try:
                        domains_data = resp.json().get("data") or []
                        matched = next(
                            (
                                d
                                for d in domains_data
                                if str(d.get("name") or "").strip().lower() == sender_domain
                            ),
                            None,
                        )
                        if matched is None or str(matched.get("status") or "").lower() != "verified":
                            return (
                                False,
                                f"Your sending domain ({sender_domain}) is not verified in Resend. "
                                "Verify the domain and its DNS records before sending emails.",
                            )
                    except Exception:
                        pass
                return True, "Connected to Resend HTTPS API (api.resend.com) and domain verified."
            if resp.status_code in (401, 403):
                detail = resp.text[:200]
                if "restricted" in detail.lower():
                    return True, "Connected to Resend HTTPS API (send-only API key)."
                return False, f"Resend API key authentication failed (HTTP {resp.status_code})."
            return True, f"Connected to Resend HTTPS API (HTTP {resp.status_code})."
        except httpx.ConnectTimeout:
            last_err = "Connection to api.resend.com:443 timed out."
        except httpx.ReadTimeout:
            last_err = "Timed out waiting for response from api.resend.com."
        except httpx.ConnectError as exc:
            last_err = _classify_network_error(exc, api_key)
            continue
        except httpx.RequestError as exc:
            last_err = _classify_network_error(exc, api_key)
    return False, last_err


def verify_resend_configuration(
    db: Session | None = None, *, check_connectivity: bool = True
) -> dict:
    """Validate Resend API key, sender email domain, connectivity, and webhook configuration."""
    cfg = get_effective_email_config(db)
    if not cfg["has_resend_api_key"]:
        return {
            "ok": False,
            "message": "Resend configuration incomplete: missing RESEND_API_KEY (must start with 're_').",
            "resend_configured": False,
            "has_resend_api_key": False,
            "has_webhook_secret": cfg["has_webhook_secret"],
            "sender_email": cfg["from_email"],
            "reply_to_email": cfg["reply_to"],
        }

    if cfg.get("sender_error"):
        return {
            "ok": False,
            "message": cfg["sender_error"],
            "resend_configured": False,
            "has_resend_api_key": True,
            "has_webhook_secret": cfg["has_webhook_secret"],
            "sender_email": cfg["from_email"],
            "reply_to_email": cfg["reply_to"],
        }

    if check_connectivity:
        sender_domain = _extract_sender_domain(cfg["from_email"])
        conn_ok, conn_msg = _probe_resend_connectivity(
            cfg["resend_api_key"],
            timeout=float(cfg.get("timeout") or 8.0),
            sender_domain=sender_domain,
        )
        if not conn_ok:
            return {
                "ok": False,
                "message": conn_msg,
                "resend_configured": False,
                "has_resend_api_key": True,
                "has_webhook_secret": cfg["has_webhook_secret"],
                "sender_email": cfg["from_email"],
                "reply_to_email": cfg["reply_to"],
            }

    webhook_note = (
        "Webhook signing secret is configured."
        if cfg["has_webhook_secret"]
        else "Warning: RESEND_WEBHOOK_SECRET is not set; delivery webhooks will be rejected."
    )
    return {
        "ok": True,
        "message": f"Resend HTTPS API is configured and reachable ({cfg['from_email']}). {webhook_note}",
        "resend_configured": True,
        "has_resend_api_key": True,
        "has_webhook_secret": cfg["has_webhook_secret"],
        "sender_email": cfg["from_email"],
        "reply_to_email": cfg["reply_to"],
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


def _sanitize_secret(text: str, secret: str) -> str:
    if secret and secret in text:
        return text.replace(secret, "***")
    return text


def _classify_network_error(exc: Exception, api_key: str = "") -> str:
    """Classify DNS, TLS, connection, and timeout errors without exposing API keys."""
    raw = _sanitize_secret(str(exc).strip(), api_key)
    cause = getattr(exc, "__cause__", None)
    cause_str = _sanitize_secret(str(cause).strip(), api_key) if cause else ""
    combined = f"{raw} {cause_str}".lower()

    if isinstance(cause, socket.gaierror) or "name or service not known" in combined or "getaddrinfo failed" in combined or "nodename nor servname" in combined:
        return f"Resend DNS resolution failed for api.resend.com: {raw[:220]}"
    if isinstance(cause, ssl.SSLError) or "ssl" in combined or "certificate" in combined or "tls" in combined:
        return f"Resend TLS/SSL handshake failed: {raw[:220]}"
    if isinstance(exc, httpx.ConnectTimeout):
        return "Resend API connection timed out while connecting to api.resend.com:443."
    if isinstance(exc, httpx.ReadTimeout):
        return "Resend API read timed out waiting for response from api.resend.com."
    if isinstance(exc, httpx.ConnectError):
        detail = f" ({raw[:220]})" if raw else ""
        return f"Unable to establish HTTPS connection to api.resend.com:443{detail}"
    return f"Resend API network error ({type(exc).__name__}): {raw[:220]}"


def _resend_http_send(msg: EmailMessage, cfg: dict) -> str | None:
    """Send email via Resend HTTPS REST API with IPv4 fallback and exponential backoff."""
    api_key = (cfg.get("resend_api_key") or "").strip()
    if not api_key.startswith("re_"):
        raise RuntimeError("Resend API key (starting with 're_') is not configured.")

    from_email = (cfg.get("from_email") or "").strip()
    sender_ok, sender_err = validate_sender_email(from_email)
    if not sender_ok:
        raise RuntimeError(sender_err or "Resend sender email (EMAIL_FROM) is not configured.")

    from_header = msg["From"]
    to_addr = msg["To"]
    subject = msg["Subject"]

    text_part = msg.get_body(preferencelist=("plain",))
    html_part = msg.get_body(preferencelist=("html",))
    payload: dict = {
        "from": from_header,
        "to": [to_addr],
        "subject": subject,
    }
    if html_part is not None:
        payload["html"] = html_part.get_content()
    if text_part is not None:
        payload["text"] = text_part.get_content()
    if "html" not in payload and "text" not in payload:
        payload["text"] = msg.get_content()

    reply_to = (cfg.get("reply_to") or "").strip()
    if reply_to:
        payload["reply_to"] = reply_to

    read_timeout = float(cfg.get("timeout") or settings.EMAIL_TIMEOUT_SECONDS or 15)
    connect_timeout = min(10.0, read_timeout)
    http_timeout = httpx.Timeout(
        read_timeout, connect=connect_timeout, read=read_timeout, write=read_timeout, pool=5.0
    )
    max_retries = int(cfg.get("max_retries") or settings.EMAIL_MAX_RETRIES or 3)

    last_exc: Exception | None = None
    force_ipv4 = False
    for attempt in range(1, max_retries + 1):
        transport = httpx.HTTPTransport(local_address="0.0.0.0") if force_ipv4 else None
        try:
            with httpx.Client(timeout=http_timeout, transport=transport) as client:
                resp = client.post(
                    RESEND_API_ENDPOINT,
                    headers={
                        "Authorization": f"Bearer {api_key}",
                        "Content-Type": "application/json",
                    },
                    json=payload,
                )
        except httpx.ConnectError as exc:
            # First ConnectError on dual-stack/IPv6? Immediately try IPv4-only fallback.
            if not force_ipv4:
                force_ipv4 = True
                try:
                    with httpx.Client(
                        timeout=http_timeout,
                        transport=httpx.HTTPTransport(local_address="0.0.0.0"),
                    ) as ipv4_client:
                        resp = ipv4_client.post(
                            RESEND_API_ENDPOINT,
                            headers={
                                "Authorization": f"Bearer {api_key}",
                                "Content-Type": "application/json",
                            },
                            json=payload,
                        )
                except httpx.RequestError as ipv4_exc:
                    err_msg = _classify_network_error(ipv4_exc, api_key)
                    logger.warning(
                        "Resend API attempt %s/%s failed (IPv4 fallback): %s",
                        attempt,
                        max_retries,
                        err_msg,
                    )
                    last_exc = RuntimeError(err_msg)
                    if attempt < max_retries:
                        time.sleep(min(1.0 * (2 ** (attempt - 1)), 8.0))
                        continue
                    raise last_exc from ipv4_exc
            else:
                err_msg = _classify_network_error(exc, api_key)
                logger.warning(
                    "Resend API attempt %s/%s failed: %s", attempt, max_retries, err_msg
                )
                last_exc = RuntimeError(err_msg)
                if attempt < max_retries:
                    time.sleep(min(1.0 * (2 ** (attempt - 1)), 8.0))
                    continue
                raise last_exc from exc
        except httpx.TimeoutException as exc:
            err_msg = _classify_network_error(exc, api_key)
            logger.warning(
                "Resend API timeout on attempt %s/%s: %s", attempt, max_retries, err_msg
            )
            last_exc = RuntimeError(err_msg)
            if attempt < max_retries:
                time.sleep(min(1.0 * (2 ** (attempt - 1)), 8.0))
                continue
            raise last_exc from exc
        except httpx.RequestError as exc:
            err_msg = _classify_network_error(exc, api_key)
            logger.warning(
                "Resend API request error on attempt %s/%s: %s", attempt, max_retries, err_msg
            )
            last_exc = RuntimeError(err_msg)
            if attempt < max_retries:
                time.sleep(min(1.0 * (2 ** (attempt - 1)), 8.0))
                continue
            raise last_exc from exc

        if resp.status_code == 429 or resp.status_code >= 500:
            detail = _sanitize_secret(resp.text[:300], api_key)
            last_exc = RuntimeError(f"Resend API HTTP {resp.status_code}: {detail}")
            if attempt < max_retries:
                retry_after_raw = resp.headers.get("retry-after")
                try:
                    delay = (
                        max(0.5, min(float(retry_after_raw), 8.0))
                        if retry_after_raw
                        else min(1.0 * (2 ** (attempt - 1)), 8.0)
                    )
                except ValueError:
                    delay = min(1.0 * (2 ** (attempt - 1)), 8.0)
                time.sleep(delay)
                continue
            raise last_exc

        if resp.status_code >= 400:
            detail = _sanitize_secret(resp.text[:400], api_key)
            err_name = ""
            err_msg = detail
            try:
                err_json = resp.json()
                if isinstance(err_json, dict):
                    err_name = str(err_json.get("name") or "").lower()
                    err_msg = _sanitize_secret(
                        str(err_json.get("message") or detail)[:300], api_key
                    )
            except Exception:
                pass

            if resp.status_code == 401:
                raise RuntimeError(f"Resend API HTTP 401 (invalid API key): {err_msg}")
            if resp.status_code == 403:
                sender_domain = _extract_sender_domain(from_email)
                if (
                    err_name == "validation_error"
                    or "not verified" in err_msg.lower()
                    or "domain" in err_msg.lower()
                ):
                    raise RuntimeError(
                        f"Your sending domain ({sender_domain or 'configured sender'}) is not verified in Resend. "
                        f"Verify the domain and its DNS records before sending emails. (Provider error: {err_msg})"
                    )
                raise RuntimeError(f"Resend API HTTP 403: {err_msg}")
            raise RuntimeError(f"Resend API HTTP {resp.status_code}: {err_msg}")

        try:
            data = resp.json()
            return data.get("id") if isinstance(data, dict) else None
        except Exception:
            return None

    raise last_exc or RuntimeError("Resend API request failed.")


def _dispatch_via_resend(
    msg: EmailMessage,
    cfg: dict,
    send_fn: Callable[[EmailMessage], None] | None = None,
) -> tuple[str, str | None]:
    """Dispatch message exclusively via Resend HTTPS API (or injected test sender)."""
    if send_fn is not None:
        send_fn(msg)
        return "RESEND", None

    if not cfg.get("resend_configured"):
        raise RuntimeError(
            cfg.get("sender_error")
            or "Resend is not configured. Set RESEND_API_KEY and EMAIL_FROM."
        )

    msg_id = _resend_http_send(msg, cfg)
    return "RESEND", msg_id


def send_resend_test_email(
    db: Session,
    recipient_email: str | None = None,
    send_fn: Callable[[EmailMessage], None] | None = None,
) -> dict:
    """Send a test email through Resend HTTPS API."""
    cfg = get_effective_email_config(db)
    target_email = (recipient_email or cfg.get("from_email") or "").strip().lower()

    if not target_email or not VALID_EMAIL_RE.match(target_email):
        return {
            "ok": False,
            "message": "Enter a valid test recipient email address.",
            "test_email_sent": False,
            "recipient_email": target_email or None,
            "provider_message_id": None,
        }

    if not cfg.get("resend_configured") and send_fn is None:
        return {
            "ok": False,
            "message": cfg.get("sender_error")
            or "Resend API key or EMAIL_FROM sender address is not configured.",
            "test_email_sent": False,
            "recipient_email": target_email,
            "provider_message_id": None,
        }

    from_email = cfg.get("from_email") or "noreply@college.edu"
    from_name = cfg.get("from_name") or "Assignment Team Registration Portal"
    msg = EmailMessage()
    msg["Subject"] = "Resend Test - Assignment Team Registration"
    msg["From"] = formataddr((from_name, from_email))
    msg["To"] = target_email
    msg.set_content(
        "This is a test email from Assignment Team Registration sent via Resend HTTPS API.\n\n"
        f"Sender: {from_email}\n"
        f"Reply-To: {cfg.get('reply_to') or 'Not configured'}\n"
    )

    try:
        _, provider_msg_id = _dispatch_via_resend(msg, cfg, send_fn=send_fn)
    except Exception as exc:
        logger.warning("Resend test email failed for %s: %s", target_email, exc)
        return {
            "ok": False,
            "message": str(exc)[:400],
            "test_email_sent": False,
            "recipient_email": target_email,
            "provider_message_id": None,
        }

    logger.info("Resend test email sent to %s (id=%s)", target_email, provider_msg_id)
    return {
        "ok": True,
        "message": f"Test email submitted successfully to {target_email} via Resend.",
        "test_email_sent": True,
        "recipient_email": target_email,
        "provider_message_id": provider_msg_id,
    }


def _resolve_member_email(member: TeamMember) -> str:
    """Resolve recipient email from member or linked Student record (never RESEND_REPLY_TO)."""
    student_email = (
        member.student.email if getattr(member, "student", None) is not None else None
    )
    return (student_email or member.email or "").strip().lower()


def ensure_team_email_logs(db: Session, team: Team) -> list[EmailLog]:
    existing_by_member_id: dict[int, EmailLog] = {}
    existing_by_email: dict[str, EmailLog] = {}
    for log in team.email_logs:
        if log.team_member_id is not None:
            existing_by_member_id[log.team_member_id] = log
        existing_by_email[log.recipient_email.strip().lower()] = log

    logs: list[EmailLog] = []
    for member in sorted(team.members, key=lambda m: m.member_order):
        addr = _resolve_member_email(member)
        if not addr:
            continue
        if member.email != addr:
            member.email = addr
        existing = existing_by_member_id.get(member.id) or existing_by_email.get(addr)
        if existing is not None:
            if existing.team_member_id is None:
                existing.team_member_id = member.id
            if existing.recipient_email != addr:
                existing.recipient_email = addr
            logs.append(existing)
        else:
            log = EmailLog(
                team_id=team.id,
                team_member_id=member.id,
                recipient_name=member.student_name,
                recipient_email=addr,
                subject=EMAIL_SUBJECT,
                primary_provider="RESEND",
                fallback_provider=None,
                status="PENDING",
                attempts=0,
            )
            db.add(log)
            existing_by_email[addr] = log
            existing_by_member_id[member.id] = log
            logs.append(log)

    db.commit()
    return logs


def send_team_confirmation_emails(
    db: Session,
    team_id: int,
    send_fn: Callable[[EmailMessage], None] | None = None,
    *,
    eff: dict | None = None,
) -> dict:
    team = (
        db.query(Team)
        .options(
            joinedload(Team.members).joinedload(TeamMember.student),
            joinedload(Team.email_logs),
        )
        .populate_existing()
        .filter(Team.id == team_id)
        .first()
    )
    if team is None:
        raise ValueError(f"Team {team_id} not found.")

    eff = eff or get_effective_email_config(db)
    from_email = eff.get("from_email") or "noreply@college.edu"
    from_name = eff.get("from_name") or "Assignment Team Registration Portal"
    from_header = formataddr((from_name, from_email))
    logs = ensure_team_email_logs(db, team)
    log_ids = [log.id for log in logs]
    members_by_id = {m.id: m for m in team.members}
    members_by_email = {
        m.email.strip().lower(): m for m in team.members if (m.email or "").strip()
    }

    attempted_now = 0
    sent_now = 0
    failed_now = 0
    skipped_already_sent = 0
    abort_transport_error: str | None = None

    for log_id in log_ids:
        log = db.query(EmailLog).filter(EmailLog.id == log_id).one()
        if log.status in ("SENT", "ACCEPTED", "DELIVERED"):
            skipped_already_sent += 1
            continue

        attempted_now += 1
        log.primary_provider = "RESEND"
        log.fallback_provider = None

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

        log.status = "SENDING"
        db.commit()

        msg = build_individual_email_message(team, recipient, from_header)
        try:
            provider_used, provider_msg_id = _dispatch_via_resend(
                msg, eff, send_fn=send_fn
            )
        except Exception as exc:
            err_text = str(exc)[:500]
            lower_err = err_text.lower()
            if (
                "http 401" in lower_err
                or "http 403" in lower_err
                or "is not configured" in lower_err
                or "cannot be used as the resend sender" in lower_err
                or "is a placeholder" in lower_err
            ):
                abort_transport_error = err_text
            log.status = "FAILED"
            log.attempts += 1
            log.error_message = err_text
            db.commit()
            failed_now += 1
        else:
            log.status = "ACCEPTED"
            log.provider_used = provider_used
            if provider_msg_id:
                log.provider_message_id = provider_msg_id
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
        "total_sent": sum(
            1 for l in all_logs if l.status in ("SENT", "ACCEPTED", "DELIVERED")
        ),
        "total_failed": sum(1 for l in all_logs if l.status == "FAILED"),
        "total_pending": sum(1 for l in all_logs if l.status in ("PENDING", "SENDING")),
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
    *,
    limit_teams: int | None = None,
) -> dict:
    """Admin-triggered bulk send across registered teams (sizes 2, 3, 4), skipping already-sent recipients."""
    eff = get_effective_email_config(db)
    if send_fn is None and not eff.get("resend_configured"):
        raise ValueError(
            eff.get("sender_error")
            or "Resend API key or EMAIL_FROM sender address is not configured."
        )

    query = db.query(Team.id).order_by(Team.team_number.asc())
    if limit_teams is not None and limit_teams > 0:
        query = query.limit(limit_teams)
    team_ids = [row[0] for row in query.all()]
    teams_processed = 0
    sent_now = 0
    failed_now = 0
    skipped_already_sent = 0

    for tid in team_ids:
        res = send_team_confirmation_emails(db, tid, send_fn=send_fn, eff=eff)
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


def resend_single_email_log(
    db: Session,
    log_id: int,
    send_fn: Callable[[EmailMessage], None] | None = None,
) -> EmailLog:
    """Retry/resend a single EmailLog entry via Resend HTTPS API."""
    log = (
        db.query(EmailLog)
        .options(joinedload(EmailLog.team).joinedload(Team.members))
        .filter(EmailLog.id == log_id)
        .first()
    )
    if log is None:
        raise ValueError(f"Email log {log_id} not found.")
    if log.team is None:
        raise ValueError("Associated team record no longer exists.")
    if log.status == "SENDING":
        raise RuntimeError("Email is already being processed.")

    eff = get_effective_email_config(db)
    from_email = eff.get("from_email") or "noreply@college.edu"
    from_name = eff.get("from_name") or "Assignment Team Registration Portal"
    from_header = formataddr((from_name, from_email))

    members_by_id = {m.id: m for m in log.team.members}
    members_by_email = {
        m.email.strip().lower(): m for m in log.team.members if (m.email or "").strip()
    }
    recipient = members_by_id.get(log.team_member_id) or members_by_email.get(
        log.recipient_email.lower()
    )
    if recipient is None:
        raise ValueError("Associated team member record not found.")

    addr = (log.recipient_email or "").strip()
    if not VALID_EMAIL_RE.match(addr):
        try:
            log.primary_provider = "RESEND"
            log.fallback_provider = None
            log.status = "FAILED"
            log.attempts += 1
            log.error_message = "Invalid recipient email address."
            db.commit()
            db.refresh(log)
        except SQLAlchemyError:
            logger.exception("Database error recording invalid recipient on email_log %s", log_id)
            db.rollback()
            raise
        return log

    try:
        log.primary_provider = "RESEND"
        log.fallback_provider = None
        log.status = "SENDING"
        db.commit()
    except SQLAlchemyError:
        logger.exception("Database error marking email_log %s as SENDING", log_id)
        db.rollback()
        raise

    msg = build_individual_email_message(log.team, recipient, from_header)
    try:
        provider_used, provider_msg_id = _dispatch_via_resend(
            msg, eff, send_fn=send_fn
        )
    except Exception as exc:
        try:
            log.status = "FAILED"
            log.attempts += 1
            log.error_message = str(exc)[:500]
            db.commit()
            db.refresh(log)
        except SQLAlchemyError:
            logger.exception("Database error recording failure on email_log %s", log_id)
            db.rollback()
            raise
        return log

    try:
        log.status = "ACCEPTED"
        log.provider_used = provider_used
        if provider_msg_id:
            log.provider_message_id = provider_msg_id
        log.attempts += 1
        log.error_message = None
        log.sent_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(log)
    except SQLAlchemyError:
        logger.exception("Database error recording acceptance on email_log %s", log_id)
        db.rollback()
        raise
    return log


def verify_resend_webhook_signature(
    raw_body: bytes,
    headers: dict[str, str],
    *,
    tolerance_seconds: int = 300,
) -> tuple[bool, str | None]:
    """Verify Resend (Svix) webhook signature using RESEND_WEBHOOK_SECRET."""
    secret = (
        os.getenv("RESEND_WEBHOOK_SECRET") or settings.RESEND_WEBHOOK_SECRET or ""
    ).strip()
    if not secret:
        return False, "Webhook signing secret is not configured."

    lower_headers = {k.lower(): v for k, v in headers.items()}
    svix_id = (lower_headers.get("svix-id") or "").strip()
    svix_timestamp = (lower_headers.get("svix-timestamp") or "").strip()
    svix_signature = (lower_headers.get("svix-signature") or "").strip()
    if not svix_id or not svix_timestamp or not svix_signature:
        return False, "Missing required Svix webhook signature headers."

    try:
        ts_int = int(svix_timestamp)
    except ValueError:
        return False, "Invalid Svix webhook timestamp."

    now_ts = int(datetime.now(timezone.utc).timestamp())
    if abs(now_ts - ts_int) > tolerance_seconds:
        return False, "Webhook timestamp outside allowed tolerance window."

    raw_secret = secret[6:] if secret.startswith("whsec_") else secret
    try:
        secret_bytes = base64.b64decode(raw_secret)
    except Exception:
        return False, "Invalid webhook signing secret format."

    signed_content = f"{svix_id}.{svix_timestamp}.{raw_body.decode('utf-8')}".encode("utf-8")
    expected_sig = base64.b64encode(
        hmac.new(secret_bytes, signed_content, hashlib.sha256).digest()
    ).decode("ascii")

    for part in svix_signature.split():
        if "," not in part:
            continue
        version, sig_val = part.split(",", 1)
        if version == "v1" and hmac.compare_digest(expected_sig, sig_val.strip()):
            return True, None

    return False, "Invalid webhook signature."


def _parse_event_timestamp(raw_ts: str | None) -> datetime:
    if raw_ts:
        try:
            return datetime.fromisoformat(str(raw_ts).replace("Z", "+00:00"))
        except ValueError:
            pass
    return datetime.now(timezone.utc)


def process_resend_webhook_event(
    db: Session, payload: dict, *, svix_id: str | None = None
) -> dict:
    """Update EmailLog delivery status from verified Resend webhook events."""
    event_type = str(payload.get("type") or "").strip().lower()
    data = payload.get("data") or {}
    email_id = str(data.get("email_id") or "").strip()
    if not email_id:
        return {"ok": True, "updated": False, "reason": "missing email_id"}

    log = (
        db.query(EmailLog)
        .filter(EmailLog.provider_message_id == email_id)
        .first()
    )
    if log is None:
        return {"ok": True, "updated": False, "reason": "email_log_not_found"}

    # Duplicate webhook event prevention via Svix message ID
    if svix_id and log.last_webhook_event_id == svix_id:
        return {
            "ok": True,
            "updated": False,
            "duplicate": True,
            "status": log.status,
            "log_id": log.id,
        }

    event_ts = _parse_event_timestamp(payload.get("created_at"))
    log.last_webhook_event_id = svix_id
    log.last_webhook_event_type = event_type
    log.last_webhook_at = event_ts

    if event_type == "email.sent":
        if log.status not in ("DELIVERED", "FAILED"):
            log.status = "SENT"
        if log.sent_at is None:
            log.sent_at = event_ts
        log.error_message = None
        db.commit()
        return {"ok": True, "updated": True, "status": log.status, "log_id": log.id}

    if event_type == "email.delivered":
        log.status = "DELIVERED"
        log.delivered_at = event_ts
        if log.sent_at is None:
            log.sent_at = event_ts
        log.error_message = None
        db.commit()
        return {"ok": True, "updated": True, "status": "DELIVERED", "log_id": log.id}

    if event_type == "email.delivery_delayed":
        log.error_message = "Resend webhook: email.delivery_delayed (temporary delay)"
        db.commit()
        return {"ok": True, "updated": True, "status": log.status, "log_id": log.id}

    if event_type == "email.bounced":
        bounce_info = data.get("bounce") if isinstance(data.get("bounce"), dict) else {}
        reason = (bounce_info.get("message") or "").strip() if bounce_info else ""
        log.status = "FAILED"
        log.error_message = (
            f"Resend webhook: email.bounced ({reason})"
            if reason
            else "Resend webhook: email.bounced"
        )[:500]
        db.commit()
        return {"ok": True, "updated": True, "status": "FAILED", "log_id": log.id}

    if event_type == "email.complained":
        log.status = "FAILED"
        log.error_message = "Resend webhook: email.complained (spam complaint)"
        db.commit()
        return {"ok": True, "updated": True, "status": "FAILED", "log_id": log.id}

    db.commit()
    return {"ok": True, "updated": False, "reason": f"ignored event {event_type}"}


def dispatch_team_confirmation_emails_background(team_id: int) -> None:
    """Trigger team confirmation email dispatch asynchronously without blocking the HTTP response."""
    if not _parse_bool_env("EMAIL_AUTO_SEND_ENABLED", settings.EMAIL_AUTO_SEND_ENABLED):
        return

    def _worker() -> None:
        db = SessionLocal()
        try:
            eff = get_effective_email_config(db)
            if not eff["resend_configured"]:
                return
            send_team_confirmation_emails(db, team_id)
        except Exception:
            logger.exception("Background email dispatch failed for team %s", team_id)
        finally:
            db.close()

    threading.Thread(target=_worker, daemon=True).start()


def dispatch_faculty_allocation_emails_background(
    team_id: int, faculty_name: str
) -> None:
    """Send non-blocking faculty guide allocation notification to all team members."""
    if not _parse_bool_env("EMAIL_AUTO_SEND_ENABLED", settings.EMAIL_AUTO_SEND_ENABLED):
        return

    def _worker() -> None:
        db = SessionLocal()
        try:
            eff = get_effective_email_config(db)
            if not eff["resend_configured"]:
                return
            team = (
                db.query(Team)
                .options(joinedload(Team.members))
                .filter(Team.id == team_id)
                .first()
            )
            if team is None:
                return
            from_email = eff.get("from_email") or "noreply@college.edu"
            from_name = eff.get("from_name") or "Assignment Team Registration Portal"
            from_header = formataddr((from_name, from_email))
            subject = f"Faculty Guide Allocated - {team.team_number}"
            for member in sorted(team.members, key=lambda m: m.member_order):
                addr = (member.email or "").strip().lower()
                if not VALID_EMAIL_RE.match(addr):
                    continue
                msg = EmailMessage()
                msg["Subject"] = subject
                msg["From"] = from_header
                msg["To"] = addr
                msg.set_content(
                    f"Dear {member.student_name},\n\n"
                    f"Your team ({team.team_number}) has been allocated Faculty Guide: {faculty_name}.\n\n"
                    "Regards,\nAssignment Team Registration Portal\nCollege Administration\n"
                )
                try:
                    _dispatch_via_resend(msg, eff)
                except Exception:
                    logger.warning(
                        "Faculty allocation email failed for %s (team %s)",
                        addr,
                        team.team_number,
                    )
        except Exception:
            logger.exception("Background faculty allocation email failed for team %s", team_id)
        finally:
            db.close()

    threading.Thread(target=_worker, daemon=True).start()
