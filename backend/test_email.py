"""Standalone Gmail SMTP SSL (port 465) test script for the College Team Registration Portal.

Run explicitly to send a single test email using credentials from backend/.env.
"""

from __future__ import annotations

import argparse
import asyncio
from email.message import EmailMessage
from email.utils import formataddr
import os
from pathlib import Path
import re
import ssl
import sys

import aiosmtplib
from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.services.email_service import validate_smtp_config  # noqa: E402

EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
TEST_SUBJECT = "College Team Registration Portal - Email Test"
TEST_BODY = (
    "Congratulations! Gmail SMTP email configuration is working successfully "
    "in your College Team Registration Portal."
)


def _sanitize_error(exc: Exception, secret: str) -> str:
    detail = str(exc).strip() or repr(exc)
    if secret:
        detail = detail.replace(secret, "***")
    return detail


def _load_and_validate_config(cli_recipient: str | None = None) -> dict:
    load_dotenv(BACKEND_DIR / ".env")
    load_dotenv()

    cfg = validate_smtp_config(raise_on_error=True)

    hostname = (os.getenv("SMTP_HOST") or cfg["host"] or "smtp.gmail.com").strip()
    username = (os.getenv("SMTP_USERNAME") or "").strip()
    password = os.getenv("SMTP_PASSWORD") or ""
    from_name = (os.getenv("SMTP_FROM_NAME") or cfg["from_name"]).strip()
    timeout = int(cfg.get("timeout") or 15)

    if not EMAIL_RE.match(username):
        raise RuntimeError(
            "SMTP_USERNAME must be a valid sender Gmail/Google Workspace email address."
        )

    recipient = (
        cli_recipient
        or os.getenv("TEST_RECIPIENT_EMAIL")
        or os.getenv("SMTP_TEST_RECIPIENT")
        or username
    ).strip()
    if not EMAIL_RE.match(recipient):
        raise RuntimeError("Recipient email address is invalid.")

    return {
        "hostname": hostname,
        "port": 465,
        "username": username,
        "password": password,
        "sender_email": username,
        "from_name": from_name,
        "recipient": recipient,
        "timeout": timeout,
    }


async def send_test_email(cli_recipient: str | None = None) -> int:
    try:
        cfg = _load_and_validate_config(cli_recipient=cli_recipient)
    except RuntimeError as exc:
        print(f"Configuration error ({type(exc).__name__}): {exc}")
        return 1

    hostname = cfg["hostname"]
    username = cfg["username"]
    password = cfg["password"]
    recipient = cfg["recipient"]
    timeout = cfg["timeout"]

    msg = EmailMessage()
    msg["Subject"] = TEST_SUBJECT
    msg["From"] = formataddr((cfg["from_name"], cfg["sender_email"]))
    msg["To"] = recipient
    msg.set_content(TEST_BODY)

    print(
        f"Connecting to {hostname}:465 (use_tls=True, start_tls=False) "
        f"as {username} to send test email to {recipient}..."
    )

    try:
        ssl_context = ssl.create_default_context()
        await aiosmtplib.send(
            msg,
            hostname=hostname,
            port=465,
            username=username,
            password=password,
            use_tls=True,
            start_tls=False,
            timeout=timeout,
            tls_context=ssl_context,
        )
    except aiosmtplib.SMTPAuthenticationError as exc:
        print(
            f"SMTP authentication error ({type(exc).__name__}, code={exc.code}): "
            f"{_sanitize_error(exc, password)}"
        )
        print(
            "Diagnostic: Check SMTP_USERNAME and ensure SMTP_PASSWORD in backend/.env "
            "is a valid 16-character App Password with 2-Step Verification enabled."
        )
        return 1
    except ssl.SSLCertVerificationError as exc:
        print(
            f"SSL certificate verification error ({type(exc).__name__}): "
            f"{_sanitize_error(exc, password)}"
        )
        print(
            "Diagnostic: System/antivirus TLS inspection or an untrusted root CA "
            "blocked the SSL certificate chain to smtp.gmail.com:465."
        )
        return 1
    except ssl.SSLError as exc:
        print(
            f"SSL handshake error ({type(exc).__name__}): "
            f"{_sanitize_error(exc, password)}"
        )
        print(
            "Diagnostic: SSL/TLS negotiation failed on port 465. Ensure no local firewall, "
            "VPN, or antivirus mail shield is intercepting port 465."
        )
        return 1
    except aiosmtplib.SMTPConnectError as exc:
        print(
            f"SMTP connection error ({type(exc).__name__}) to {hostname}:465: "
            f"{_sanitize_error(exc, password)}"
        )
        print(
            "Diagnostic: Unable to establish an SMTP connection to smtp.gmail.com:465."
        )
        return 1
    except aiosmtplib.SMTPServerDisconnected as exc:
        print(
            f"SMTP server disconnected ({type(exc).__name__}) on {hostname}:465: "
            f"{_sanitize_error(exc, password)}"
        )
        print(
            "Diagnostic: The remote server or an intermediate firewall/antivirus "
            "closed the TLS/SMTP session unexpectedly before completion."
        )
        return 1
    except (aiosmtplib.SMTPTimeoutError, TimeoutError, asyncio.TimeoutError) as exc:
        print(
            f"SMTP timeout error ({type(exc).__name__}) after {timeout}s on {hostname}:465: "
            f"{_sanitize_error(exc, password)}"
        )
        return 1
    except aiosmtplib.SMTPException as exc:
        code = getattr(exc, "code", None)
        code_info = f", code={code}" if code is not None else ""
        print(
            f"SMTP protocol error ({type(exc).__name__}{code_info}): "
            f"{_sanitize_error(exc, password)}"
        )
        return 1
    except OSError as exc:
        print(
            f"Network/OS error ({type(exc).__name__}, errno={exc.errno}) connecting to "
            f"{hostname}:465: {_sanitize_error(exc, password)}"
        )
        return 1

    print("Email sent successfully!")
    return 0


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Send a Gmail SMTP SSL (port 465) test email."
    )
    parser.add_argument(
        "--to",
        dest="recipient",
        default=None,
        help="Optional recipient email address (defaults to TEST_RECIPIENT_EMAIL or SMTP_USERNAME).",
    )
    return parser.parse_args(argv)


if __name__ == "__main__":
    args = _parse_args()
    raise SystemExit(asyncio.run(send_test_email(cli_recipient=args.recipient)))
