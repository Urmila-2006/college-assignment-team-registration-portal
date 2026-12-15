"""Standalone 3-stage Gmail SMTP SSL (port 465) authentication diagnostic script.

Tests DNS resolution, SSL/TLS handshake + EHLO + NOOP connection stability,
and a single explicit RFC 4954 AUTH LOGIN exchange against backend/.env
credentials without sending any email or exposing credentials.
"""

from __future__ import annotations

import base64
import os
from pathlib import Path
import re
import smtplib
import socket
import ssl
import sys

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent
ENV_PATH = BACKEND_DIR / ".env"
CONNECTION_TIMEOUT_SECONDS = 20
EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


def _sanitize_error(exc: Exception, *secrets: str) -> str:
    detail = str(exc).strip() or repr(exc)
    for secret in secrets:
        if secret:
            detail = detail.replace(secret, "***")
    return detail


def _mask_email(email: str) -> str:
    local, _, domain = email.partition("@")
    if not domain:
        return "***"
    prefix = local[:2] if len(local) > 2 else local[:1]
    return f"{prefix}***@{domain}"


def load_smtp_settings() -> dict:
    load_dotenv(ENV_PATH, override=True)

    host = (os.getenv("SMTP_HOST") or "").strip()
    port_raw = (os.getenv("SMTP_PORT") or "").strip()
    username = (os.getenv("SMTP_USERNAME") or "").strip()
    password = os.getenv("SMTP_PASSWORD") or ""

    missing = []
    if not host:
        missing.append("SMTP_HOST")
    if not port_raw:
        missing.append("SMTP_PORT")
    if not username:
        missing.append("SMTP_USERNAME")
    if not password:
        missing.append("SMTP_PASSWORD")

    if missing:
        raise RuntimeError(
            f"Missing required environment variable(s): {', '.join(missing)} in {ENV_PATH}."
        )

    try:
        port = int(port_raw)
        if not (1 <= port <= 65535):
            raise ValueError
    except ValueError as exc:
        raise RuntimeError("SMTP_PORT must be a valid integer between 1 and 65535.") from exc

    if not EMAIL_RE.match(username):
        raise RuntimeError("SMTP_USERNAME must be a valid email address.")

    return {
        "host": host,
        "port": port,
        "username": username,
        "password": password,
    }


def stage_1_dns_resolution(host: str, port: int) -> bool:
    print(f"[STAGE 1/3] DNS Resolution for {host}:{port}...")
    try:
        addr_info = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        print(
            f"  [FAIL] DNS error ({type(exc).__name__}, errno={exc.errno}): {exc}"
        )
        return False
    except (TimeoutError, socket.timeout) as exc:
        print(f"  [FAIL] Timeout error during DNS lookup: {exc}")
        return False
    except OSError as exc:
        print(f"  [FAIL] OS network error during DNS lookup ({type(exc).__name__}): {exc}")
        return False

    unique_ips = sorted({entry[4][0] for entry in addr_info if entry[4]})
    print(
        f"  [PASS] Resolved {host} to {len(unique_ips)} IP address(es): "
        f"{', '.join(unique_ips[:4])}"
    )
    return True


def stage_2_ssl_connection(
    host: str, port: int, password: str
) -> smtplib.SMTP_SSL | None:
    print(
        f"[STAGE 2/3] SSL Connection, EHLO, and NOOP Stability Check on {host}:{port} "
        f"(timeout={CONNECTION_TIMEOUT_SECONDS}s)..."
    )
    if port != 465:
        print(
            f"  [WARN] SMTP_PORT is {port}; Gmail SMTP SSL normally uses port 465."
        )

    ssl_context = ssl.create_default_context(ssl.Purpose.SERVER_AUTH)
    server: smtplib.SMTP_SSL | None = None

    try:
        server = smtplib.SMTP_SSL(
            host=host,
            port=port,
            timeout=CONNECTION_TIMEOUT_SECONDS,
            context=ssl_context,
        )
        # Ensure raw wire debug output is never enabled (prevents logging Base64 creds).
        server.set_debuglevel(0)
        ehlo_code, ehlo_msg = server.ehlo()
        noop_code, noop_msg = server.noop()
    except ssl.SSLCertVerificationError as exc:
        print(
            f"  [FAIL] SSL certificate verification error ({type(exc).__name__}): "
            f"{_sanitize_error(exc, password)}"
        )
        return None
    except ssl.SSLError as exc:
        print(
            f"  [FAIL] SSL error ({type(exc).__name__}): "
            f"{_sanitize_error(exc, password)}"
        )
        return None
    except smtplib.SMTPConnectError as exc:
        print(
            f"  [FAIL] SMTPConnectError (code={exc.smtp_code}): "
            f"{_sanitize_error(exc, password)}"
        )
        return None
    except smtplib.SMTPServerDisconnected as exc:
        print(
            f"  [FAIL] NETWORK DISCONNECTION before AUTH (during EHLO/NOOP): "
            f"{_sanitize_error(exc, password)}"
        )
        return None
    except (TimeoutError, socket.timeout) as exc:
        print(
            f"  [FAIL] Timeout error after {CONNECTION_TIMEOUT_SECONDS}s "
            f"connecting to {host}:{port}: {_sanitize_error(exc, password)}"
        )
        return None
    except smtplib.SMTPException as exc:
        print(
            f"  [FAIL] SMTP error during SSL connect ({type(exc).__name__}): "
            f"{_sanitize_error(exc, password)}"
        )
        return None
    except OSError as exc:
        print(
            f"  [FAIL] Network/OS error ({type(exc).__name__}, errno={exc.errno}): "
            f"{_sanitize_error(exc, password)}"
        )
        return None

    tls_proto = "unknown"
    cipher_name = "unknown"
    if getattr(server, "sock", None) is not None:
        tls_proto = server.sock.version() or "unknown"
        cipher = server.sock.cipher()
        if cipher:
            cipher_name = cipher[0]

    auth_methods = server.esmtp_features.get("auth", "not advertised")
    ehlo_preview = ehlo_msg.decode("utf-8", errors="replace").splitlines()[0]
    noop_preview = noop_msg.decode("utf-8", errors="replace").splitlines()[0]
    print(
        f"  [PASS] SSL connection established (TLS={tls_proto}, cipher={cipher_name})."
    )
    print(f"  [PASS] EHLO response ({ehlo_code}): {ehlo_preview}")
    print(
        f"  [PASS] Pre-AUTH NOOP stability check ({noop_code}): {noop_preview} "
        "(session survives post-EHLO commands)"
    )
    print(f"  [INFO] Server AUTH methods: {auth_methods}")
    return server


def stage_3_smtp_authentication(
    server: smtplib.SMTP_SSL, username: str, password: str
) -> bool:
    """Perform a single explicit AUTH LOGIN exchange without retrying or logging secrets."""
    masked_user = _mask_email(username)
    print(f"[STAGE 3/3] Single AUTH LOGIN Test for {masked_user} (no retries)...")

    advertised = {
        token.upper()
        for token in (server.esmtp_features.get("auth") or "").split()
    }
    if "LOGIN" not in advertised:
        print(
            "  [FAIL] AUTHENTICATION UNSUPPORTED: Server did not advertise AUTH LOGIN "
            f"(advertised: {sorted(advertised) or 'none'})."
        )
        return False

    b64_user = base64.b64encode(username.encode("utf-8")).decode("ascii")
    b64_pass = base64.b64encode(password.encode("utf-8")).decode("ascii")
    phase = "AUTH LOGIN initiation"

    try:
        code, resp = server.docmd("AUTH", "LOGIN")
        if code != 334:
            raise smtplib.SMTPAuthenticationError(code, resp)

        phase = "AUTH LOGIN username step"
        code, resp = server.docmd(b64_user)
        if code != 334:
            raise smtplib.SMTPAuthenticationError(code, resp)

        phase = "AUTH LOGIN password verification step"
        code, resp = server.docmd(b64_pass)
        if code not in (235, 503):
            raise smtplib.SMTPAuthenticationError(code, resp)

    except smtplib.SMTPAuthenticationError as exc:
        server_msg = (
            exc.smtp_error.decode("utf-8", errors="replace")
            if isinstance(exc.smtp_error, bytes)
            else str(exc.smtp_error)
        )
        for secret in (password, b64_pass, b64_user):
            if secret:
                server_msg = server_msg.replace(secret, "***")
        print(
            f"  [FAIL] [CLASSIFICATION: AUTHENTICATION FAILURE] at '{phase}' "
            f"(SMTP code={exc.smtp_code}): {server_msg}"
        )
        print(
            "  [DIAGNOSIS] The TLS network path stayed intact and Gmail explicitly rejected "
            "the credentials. Verify 2-Step Verification and generate a fresh 16-character "
            "Gmail App Password (no spaces)."
        )
        return False
    except smtplib.SMTPServerDisconnected as exc:
        print(
            f"  [FAIL] [CLASSIFICATION: NETWORK / INTERMEDIARY DISCONNECTION] at '{phase}': "
            f"{_sanitize_error(exc, password, b64_pass, b64_user)}"
        )
        print(
            "  [DIAGNOSIS] Gmail returns SMTP 5xx (534/535) for invalid passwords rather than "
            "closing the socket silently. A sudden EOF/close during AUTH indicates an "
            "intermediary (antivirus SSL/Mail Shield, Windows firewall, VPN, or campus/ISP "
            "SMTP inspection) terminated the session when AUTH traffic was sent."
        )
        return False
    except ssl.SSLError as exc:
        print(
            f"  [FAIL] [CLASSIFICATION: NETWORK / TLS DISCONNECTION] at '{phase}' "
            f"({type(exc).__name__}): {_sanitize_error(exc, password, b64_pass, b64_user)}"
        )
        return False
    except (TimeoutError, socket.timeout) as exc:
        print(
            f"  [FAIL] [CLASSIFICATION: NETWORK TIMEOUT] at '{phase}': "
            f"{_sanitize_error(exc, password, b64_pass, b64_user)}"
        )
        return False
    except smtplib.SMTPException as exc:
        print(
            f"  [FAIL] SMTP protocol error at '{phase}' ({type(exc).__name__}): "
            f"{_sanitize_error(exc, password, b64_pass, b64_user)}"
        )
        return False
    except OSError as exc:
        print(
            f"  [FAIL] [CLASSIFICATION: NETWORK / OS SOCKET ERROR] at '{phase}' "
            f"({type(exc).__name__}, errno={exc.errno}): "
            f"{_sanitize_error(exc, password, b64_pass, b64_user)}"
        )
        return False

    auth_text = (
        resp.decode("utf-8", errors="replace")
        if isinstance(resp, bytes)
        else str(resp)
    )
    print(f"  [PASS] AUTH LOGIN succeeded (code={code}): {auth_text}")
    return True


def run_diagnostic() -> int:
    print("=== Gmail SMTP Authentication Diagnostic (No Email Sent) ===")
    try:
        settings = load_smtp_settings()
    except RuntimeError as exc:
        print(f"[CONFIG ERROR] {exc}")
        return 1

    host = settings["host"]
    port = settings["port"]
    username = settings["username"]
    password = settings["password"]

    print(
        f"Loaded config: host={host}, port={port}, account={_mask_email(username)}, "
        f"password_set=True (len={len(password)})"
    )

    if not stage_1_dns_resolution(host, port):
        return 1

    server = stage_2_ssl_connection(host, port, password)
    if server is None:
        return 1

    try:
        auth_ok = stage_3_smtp_authentication(server, username, password)
    finally:
        try:
            server.quit()
        except Exception:
            try:
                server.close()
            except Exception:
                pass

    if auth_ok:
        print("=== Diagnostic Complete: All 3 stages PASSED (no email sent). ===")
        return 0

    print("=== Diagnostic Complete: Stage 3 FAILED. ===")
    return 1


if __name__ == "__main__":
    sys.exit(run_diagnostic())
