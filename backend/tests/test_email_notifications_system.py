"""Tests for system_settings encryption, SMTP primary + Resend HTTP fallback, and Email Notifications API."""

from __future__ import annotations

from datetime import date, datetime, timezone
import base64
import hashlib
import hmac
import json

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.config import get_settings
from app.database import Base, get_db
from app.main import app
from app.models import EmailLog, Student, SystemEmailSetting, Team, TeamMember
import app.rate_limit as rate_limit_mod
from app.security import hash_secret
from app.seed import ensure_seed_data
import app.services.email_service as email_svc


@pytest.fixture()
def email_env(monkeypatch, tmp_path):
    db_file = tmp_path / "email_system_test.sqlite3"
    engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False, "timeout": 15},
        future=True,
    )

    @event.listens_for(engine, "connect")
    def _wal(conn, _rec):
        cur = conn.cursor()
        cur.execute("PRAGMA journal_mode=WAL")
        cur.execute("PRAGMA busy_timeout=15000")
        cur.close()

    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(
        bind=engine, autocommit=False, autoflush=False, expire_on_commit=False
    )

    rate_limit_mod.clear_memory_rate_limits()
    monkeypatch.setattr(rate_limit_mod.settings, "RATE_LIMIT_ENABLED", False)

    with SessionLocal() as db:
        ensure_seed_data(db)
        s1 = Student(
            registration_number="24091A0501",
            name="Student One",
            date_of_birth=date(2006, 5, 1),
            password_hash=hash_secret("01-05-2006"),
            gender="Male",
            section="A1",
            group_name="A",
        )
        db.add(s1)
        db.flush()

        t1 = Team(
            team_number="24CSE001",
            team_size=2,
            group_name="Group A",
            leader_student_id=s1.id,
            is_locked=True,
        )
        db.add(t1)
        db.flush()

        m1 = TeamMember(
            team_id=t1.id,
            student_id=s1.id,
            member_order=1,
            is_leader=True,
            registration_number=s1.registration_number,
            student_name=s1.name,
            gender="Male",
            section="A1",
            group_name="Group A",
            email="student1@rgmcet.edu.in",
            mobile_number="9876543210",
            github_url="https://github.com/student1",
            linkedin_url="https://www.linkedin.com/in/student1",
        )
        db.add(m1)
        db.flush()

        db.add(
            EmailLog(
                team_id=t1.id,
                team_member_id=m1.id,
                recipient_name=m1.student_name,
                recipient_email=m1.email,
                subject="Assignment Team Members",
                status="PENDING",
                attempts=0,
            )
        )
        db.commit()

    def override_get_db():
        db = SessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield client, SessionLocal
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def _admin_headers(client: TestClient) -> dict[str, str]:
    s = get_settings()
    resp = client.post(
        "/api/auth/admin/login",
        json={"username": s.DEFAULT_ADMIN_USERNAME, "password": s.DEFAULT_ADMIN_PASSWORD},
    )
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_resend_config_encryption_webhooks_and_test_endpoints(email_env, monkeypatch):
    client, SessionLocal = email_env
    admin_hdrs = _admin_headers(client)

    # 1. Unauthorized blocked
    assert client.get("/api/admin/emails/config").status_code == 401
    assert client.post("/api/admin/emails/config", json={}).status_code == 401
    assert client.post("/api/admin/emails/verify").status_code == 401
    assert client.post("/api/admin/emails/test", json={}).status_code == 401

    # 2. Save Resend config (API key encrypted, never returned in response)
    save_res = client.post(
        "/api/admin/emails/config",
        headers=admin_hdrs,
        json={
            "sender_email": "noreply@rgmcet.edu.in",
            "sender_name": "Assignment Team Registration",
            "reply_to_email": "support@rgmcet.edu.in",
            "resend_api_key": "re_test_1234567890",
        },
    )
    assert save_res.status_code == 200, save_res.text
    cfg_json = save_res.json()
    assert cfg_json["has_resend_api_key"] is True
    assert cfg_json["resend_status"] == "CONFIGURED"
    assert cfg_json["primary_provider"] == "RESEND"
    assert cfg_json["reply_to_email"] == "support@rgmcet.edu.in"
    assert "re_test_1234567890" not in save_res.text

    # Verify DB stores encrypted API key, not plaintext
    with SessionLocal() as db:
        row = db.query(SystemEmailSetting).filter(SystemEmailSetting.id == 1).one()
        assert row.resend_api_key_encrypted.startswith("v1:")
        assert "re_test_1234567890" not in row.resend_api_key_encrypted

    # 3. Verify configuration endpoint (mock live probe for offline unit test)
    monkeypatch.setattr(
        email_svc,
        "_probe_resend_connectivity",
        lambda *_args, **_kwargs: (True, "Connected to Resend HTTPS API."),
    )
    verify_res = client.post("/api/admin/emails/verify", headers=admin_hdrs)
    assert verify_res.status_code == 200, verify_res.text
    assert verify_res.json()["ok"] is True
    assert verify_res.json()["resend_configured"] is True

    # 4. Send via Resend HTTPS API (mocked transport)
    resend_calls = []

    def _ok_resend(msg, cfg):
        resend_calls.append((msg["To"], cfg["resend_api_key"], cfg["reply_to"]))
        return "re_msg_12345"

    monkeypatch.setattr(email_svc, "_resend_http_send", _ok_resend)

    test_res = client.post(
        "/api/admin/emails/test",
        headers=admin_hdrs,
        json={"recipient_email": "admin-check@rgmcet.edu.in"},
    )
    assert test_res.status_code == 200, test_res.text
    assert test_res.json()["ok"] is True
    assert test_res.json()["test_email_sent"] is True
    assert test_res.json()["provider_message_id"] == "re_msg_12345"
    resend_calls.clear()

    logs_res = client.get("/api/admin/emails?page=1&page_size=25", headers=admin_hdrs)
    assert logs_res.status_code == 200, logs_res.text
    log_id = logs_res.json()["logs"][0]["id"]

    resend_res = client.post(f"/api/admin/emails/{log_id}/resend", headers=admin_hdrs)
    assert resend_res.status_code == 200, resend_res.text
    updated = resend_res.json()
    assert updated["status"] == "ACCEPTED"
    assert updated["provider_used"] == "RESEND"
    assert updated["provider_message_id"] == "re_msg_12345"
    assert updated["attempts"] == 1
    assert len(resend_calls) == 1
    assert resend_calls[0][1] == "re_test_1234567890"
    assert resend_calls[0][2] == "support@rgmcet.edu.in"

    # 5. Individual log detail + search filter
    detail_res = client.get(f"/api/admin/emails/{log_id}", headers=admin_hdrs)
    assert detail_res.status_code == 200
    assert detail_res.json()["id"] == log_id

    search_res = client.get(
        "/api/admin/emails?status=ACCEPTED&search=student1@rgmcet.edu.in",
        headers=admin_hdrs,
    )
    assert search_res.status_code == 200
    assert search_res.json()["total"] == 1

    # 5. Webhook without secret or invalid signature is rejected
    unauth_wh = client.post(
        "/api/webhooks/resend",
        json={"type": "email.delivered", "data": {"email_id": "re_msg_12345"}},
    )
    assert unauth_wh.status_code in (401, 503)

    # Sign webhook properly using RESEND_WEBHOOK_SECRET (Svix v1 HMAC-SHA256)
    raw_secret_bytes = b"test_webhook_secret_key_32_bytes"
    wh_secret = "whsec_" + base64.b64encode(raw_secret_bytes).decode("ascii")
    monkeypatch.setenv("RESEND_WEBHOOK_SECRET", wh_secret)

    def _signed_post(payload_dict: dict, svix_id: str, sig_override: str | None = None):
        raw = json.dumps(payload_dict).encode("utf-8")
        ts = str(int(datetime.now(timezone.utc).timestamp()))
        signed = f"{svix_id}.{ts}.{raw.decode('utf-8')}".encode("utf-8")
        sig = base64.b64encode(
            hmac.new(raw_secret_bytes, signed, hashlib.sha256).digest()
        ).decode("ascii")
        return client.post(
            "/api/webhooks/resend",
            content=raw,
            headers={
                "Content-Type": "application/json",
                "svix-id": svix_id,
                "svix-timestamp": ts,
                "svix-signature": sig_override or f"v1,{sig}",
            },
        )

    bad_sig = _signed_post(
        {"type": "email.delivered", "data": {"email_id": "re_msg_12345"}},
        "msg_bad_sig",
        sig_override="v1,invalid_signature==",
    )
    assert bad_sig.status_code == 401

    wh_sent = _signed_post(
        {
            "type": "email.sent",
            "created_at": "2026-12-23T17:00:00Z",
            "data": {"email_id": "re_msg_12345"},
        },
        "msg_evt_sent",
    )
    assert wh_sent.status_code == 200
    assert wh_sent.json()["status"] == "SENT"

    wh = _signed_post(
        {
            "type": "email.delivered",
            "created_at": "2026-12-23T17:05:00Z",
            "data": {"email_id": "re_msg_12345"},
        },
        "msg_evt_delivered",
    )
    assert wh.status_code == 200
    assert wh.json()["status"] == "DELIVERED"

    # Duplicate svix-id is ignored idempotently
    wh_dup = _signed_post(
        {
            "type": "email.bounced",
            "created_at": "2026-12-23T17:06:00Z",
            "data": {"email_id": "re_msg_12345"},
        },
        "msg_evt_delivered",
    )
    assert wh_dup.status_code == 200
    assert wh_dup.json()["duplicate"] is True
    assert wh_dup.json()["status"] == "DELIVERED"

    # Delayed / bounced / complained events
    wh_delay = _signed_post(
        {"type": "email.delivery_delayed", "data": {"email_id": "re_msg_12345"}},
        "msg_evt_delay",
    )
    assert wh_delay.status_code == 200

    wh_bounce = _signed_post(
        {
            "type": "email.bounced",
            "data": {"email_id": "re_msg_12345", "bounce": {"message": "Mailbox full"}},
        },
        "msg_evt_bounce",
    )
    assert wh_bounce.status_code == 200
    assert wh_bounce.json()["status"] == "FAILED"

    wh_complain = _signed_post(
        {"type": "email.complained", "data": {"email_id": "re_msg_12345"}},
        "msg_evt_complain",
    )
    assert wh_complain.status_code == 200
    assert wh_complain.json()["status"] == "FAILED"

    # Webhook events list endpoint reflects latest event
    wh_list = client.get("/api/admin/emails/webhooks", headers=admin_hdrs)
    assert wh_list.status_code == 200
    assert len(wh_list.json()) >= 1
    assert wh_list.json()[0]["last_webhook_event_type"] == "email.complained"


def test_resend_only_partial_team_retry_and_reply_to_safety(email_env, monkeypatch):
    client, SessionLocal = email_env
    admin_hdrs = _admin_headers(client)

    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("RESEND_API_KEY", "re_env_primary_key")
    monkeypatch.setenv("EMAIL_FROM", "onboarding@resend.dev")

    # Add a second team member to the existing team
    with SessionLocal() as db:
        t1 = db.query(Team).first()
        s2 = Student(
            registration_number="24091A0502",
            name="Student Two",
            date_of_birth=date(2006, 5, 2),
            password_hash=hash_secret("02-05-2006"),
            gender="Female",
            section="A1",
            group_name="A",
        )
        db.add(s2)
        db.flush()
        m2 = TeamMember(
            team_id=t1.id,
            student_id=s2.id,
            member_order=2,
            is_leader=False,
            registration_number=s2.registration_number,
            student_name=s2.name,
            gender="Female",
            section="A1",
            group_name="A",
            email="student2@rgmcet.edu.in",
            mobile_number="9876543211",
            github_url="https://github.com/student2",
            linkedin_url="https://www.linkedin.com/in/student2",
        )
        db.add(m2)
        db.commit()

    calls = []

    def _partial_resend(msg, cfg):
        assert cfg["primary_provider"] == "RESEND"
        calls.append(msg["To"])
        if msg["To"] == "student2@rgmcet.edu.in":
            raise RuntimeError("Resend API HTTP 422: sandbox recipient blocked")
        return "re_msg_s1"

    monkeypatch.setattr(email_svc, "_resend_http_send", _partial_resend)

    with SessionLocal() as db:
        t1_id = db.query(Team).first().id

    res1 = client.post(f"/api/admin/teams/{t1_id}/emails/send", headers=admin_hdrs)
    assert res1.status_code == 200, res1.text
    b1 = res1.json()
    assert b1["sent_now"] == 1
    assert b1["failed_now"] == 1

    # Retry failed: student1 is skipped (duplicate prevention), only student2 is retried
    calls.clear()

    def _ok_resend_all(msg, _cfg):
        calls.append(msg["To"])
        return "re_msg_s2"

    monkeypatch.setattr(email_svc, "_resend_http_send", _ok_resend_all)
    res2 = client.post("/api/admin/emails/retry-failed", headers=admin_hdrs)
    assert res2.status_code == 200, res2.text
    b2 = res2.json()
    assert b2["sent_now"] == 1
    assert b2["skipped_already_sent"] == 1
    assert calls == ["student2@rgmcet.edu.in"]

    # Verify eligible_students_count and RESEND_REPLY_TO is never used as recipient
    monkeypatch.setenv("RESEND_FROM", "verified@rgmcet.edu.in")
    monkeypatch.setenv("RESEND_REPLY_TO", "support-reply@rgmcet.edu.in")
    ov = client.get("/api/admin/emails?page=1&page_size=25", headers=admin_hdrs).json()
    assert ov["eligible_students_count"] == 2
    assert all(l["recipient_email"] != "support-reply@rgmcet.edu.in" for l in ov["logs"])

    # Small-group test (limit_teams=1) skips already sent students cleanly
    small_res = client.post("/api/admin/emails/send-all?limit_teams=1", headers=admin_hdrs)
    assert small_res.status_code == 200
    assert small_res.json()["teams_processed"] == 1
    assert small_res.json()["sent_now"] == 0
    assert small_res.json()["skipped_already_sent"] == 2


def test_gmail_and_placeholder_sender_rejected_while_reply_to_allowed(email_env, monkeypatch):
    client, _SessionLocal = email_env
    admin_hdrs = _admin_headers(client)

    # 1. Saving a Gmail sender_email via API is rejected, while Gmail reply_to_email is allowed
    bad_save = client.post(
        "/api/admin/emails/config",
        headers=admin_hdrs,
        json={
            "sender_email": "urmilaeadiga2726@gmail.com",
            "reply_to_email": "jyalluri@gmail.com",
        },
    )
    assert bad_save.status_code == 422

    # 2. Gmail in EMAIL_FROM is rejected before calling Resend API
    monkeypatch.setenv("RESEND_API_KEY", "re_env_primary_key")
    monkeypatch.setenv("EMAIL_FROM", "urmilaeadiga2726@gmail.com")
    monkeypatch.setenv("RESEND_REPLY_TO", "jyalluri@gmail.com")

    def _forbid_http(*_args, **_kwargs):
        raise AssertionError("Resend HTTP API must not be called with Gmail sender")

    monkeypatch.setattr(email_svc, "_resend_http_send", _forbid_http)

    verify_gmail = client.post("/api/admin/emails/verify", headers=admin_hdrs)
    assert verify_gmail.status_code == 200
    assert verify_gmail.json()["ok"] is False
    assert "gmail.com" in verify_gmail.json()["message"].lower()

    test_gmail = client.post(
        "/api/admin/emails/test",
        headers=admin_hdrs,
        json={"recipient_email": "student1@rgmcet.edu.in"},
    )
    assert test_gmail.status_code == 400
    assert "gmail.com" in test_gmail.json()["detail"].lower()

    # 3. Placeholder domain in EMAIL_FROM is rejected before calling Resend API
    monkeypatch.setenv("EMAIL_FROM", "Assignment Team Registration <noreply@yourdomain.com>")
    verify_placeholder = client.post("/api/admin/emails/verify", headers=admin_hdrs)
    assert verify_placeholder.status_code == 200
    assert verify_placeholder.json()["ok"] is False
    assert "placeholder" in verify_placeholder.json()["message"].lower()

    # 4. Verified EMAIL_FROM with display name + Gmail RESEND_REPLY_TO succeeds
    captured = []

    def _ok_resend(msg, cfg):
        captured.append((msg["From"], cfg["from_email"], cfg["reply_to"]))
        return "re_verified_123"

    monkeypatch.setattr(email_svc, "_resend_http_send", _ok_resend)
    monkeypatch.setattr(
        email_svc,
        "_probe_resend_connectivity",
        lambda *_args, **_kwargs: (True, "Connected to Resend HTTPS API."),
    )
    monkeypatch.setenv("EMAIL_FROM", "Assignment Team Registration <noreply@rgmcet.edu.in>")

    ok_verify = client.post("/api/admin/emails/verify", headers=admin_hdrs)
    assert ok_verify.status_code == 200
    assert ok_verify.json()["ok"] is True
    assert ok_verify.json()["sender_email"] == "noreply@rgmcet.edu.in"
    assert ok_verify.json()["reply_to_email"] == "jyalluri@gmail.com"

    ok_test = client.post(
        "/api/admin/emails/test",
        headers=admin_hdrs,
        json={"recipient_email": "student1@rgmcet.edu.in"},
    )
    assert ok_test.status_code == 200
    assert ok_test.json()["ok"] is True
    assert len(captured) == 1
    assert captured[0][1] == "noreply@rgmcet.edu.in"
    assert captured[0][2] == "jyalluri@gmail.com"


def test_resend_connect_error_ipv4_fallback_and_error_classification(email_env, monkeypatch):
    import socket
    import ssl
    from email.message import EmailMessage
    import httpx

    monkeypatch.setattr(email_svc.time, "sleep", lambda _s: None)

    msg = EmailMessage()
    msg["Subject"] = "Test"
    msg["From"] = "Assignment Team Registration <noreply@rgmcet.edu.in>"
    msg["To"] = "student1@rgmcet.edu.in"
    msg.set_content("Hello")

    cfg = {
        "resend_api_key": "re_secret_test_key_123",
        "from_email": "noreply@rgmcet.edu.in",
        "reply_to": "jyalluri@gmail.com",
        "timeout": 5,
        "max_retries": 2,
    }

    # 1. Dual-stack ConnectError falls back to IPv4 transport and succeeds
    calls = []

    class _FakeResp:
        status_code = 200
        text = '{"id":"re_ipv4_ok"}'
        headers = {}

        def json(self):
            return {"id": "re_ipv4_ok"}

    class _FakeClient:
        def __init__(self, *, timeout=None, transport=None):
            self.transport = transport

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def post(self, url, **_kwargs):
            calls.append(self.transport is not None)
            if self.transport is None:
                raise httpx.ConnectError("[Errno 101] Network is unreachable")
            return _FakeResp()

    monkeypatch.setattr(email_svc.httpx, "Client", _FakeClient)
    msg_id = email_svc._resend_http_send(msg, cfg)
    assert msg_id == "re_ipv4_ok"
    assert calls == [False, True]

    # 2. Classify DNS, TLS, ConnectTimeout, ReadTimeout without leaking API key
    dns_err = httpx.ConnectError("getaddrinfo failed for re_secret_test_key_123")
    dns_err.__cause__ = socket.gaierror("Name or service not known")
    msg_dns = email_svc._classify_network_error(dns_err, "re_secret_test_key_123")
    assert "DNS resolution failed" in msg_dns
    assert "re_secret_test_key_123" not in msg_dns

    tls_err = httpx.ConnectError("CERTIFICATE_VERIFY_FAILED")
    tls_err.__cause__ = ssl.SSLError("certificate verify failed")
    assert "TLS/SSL handshake failed" in email_svc._classify_network_error(tls_err)

    assert "connection timed out" in email_svc._classify_network_error(
        httpx.ConnectTimeout("connect timeout")
    ).lower()
    assert "read timed out" in email_svc._classify_network_error(
        httpx.ReadTimeout("read timeout")
    ).lower()


def test_admin_emails_empty_pagination_and_schema_sync(email_env):
    from sqlalchemy import inspect, text
    from app.database import ensure_email_schema

    client, SessionLocal = email_env
    admin_hdrs = _admin_headers(client)

    # Clear email_logs to verify empty database returns HTTP 200 with empty list
    with SessionLocal() as db:
        db.query(EmailLog).delete()
        db.commit()

    empty_res = client.get("/api/admin/emails?page=1&page_size=25", headers=admin_hdrs)
    assert empty_res.status_code == 200, empty_res.text
    empty_json = empty_res.json()
    assert empty_json["logs"] == []
    assert empty_json["total"] == 0
    assert empty_json["total_pages"] == 1
    assert empty_json["total_emails"] == 0

    cfg_res = client.get("/api/admin/emails/config", headers=admin_hdrs)
    assert cfg_res.status_code == 200

    # Verify ensure_email_schema is idempotent and restores missing columns safely
    with SessionLocal() as db:
        eng = db.get_bind()
        ensure_email_schema(eng)
        cols = {c["name"] for c in inspect(eng).get_columns("system_settings")}
        assert "reply_to_email" in cols


def test_bulk_send_all_scenarios(email_env, monkeypatch):
    import socket
    import httpx
    from sqlalchemy.exc import OperationalError

    client, SessionLocal = email_env
    admin_hdrs = _admin_headers(client)

    monkeypatch.setenv("RESEND_API_KEY", "re_bulk_test_key")
    monkeypatch.setenv("EMAIL_FROM", "Assignment Team Registration <noreply@rgmcet.edu.in>")

    # 1. Missing config returns HTTP 400 (never 500 or 200)
    monkeypatch.setenv("RESEND_API_KEY", "")
    no_cfg = client.post("/api/admin/emails/send-all", headers=admin_hdrs)
    assert no_cfg.status_code == 400

    monkeypatch.setenv("RESEND_API_KEY", "re_bulk_test_key")

    # 2. Missing student email addresses & invalid recipient address do not crash with IntegrityError
    with SessionLocal() as db:
        t1 = db.query(Team).first()
        s_missing = Student(
            registration_number="24091A0503",
            name="Missing Email Student",
            date_of_birth=date(2006, 5, 3),
            password_hash=hash_secret("03-05-2006"),
            gender="Male",
            section="A1",
            group_name="A",
        )
        s_invalid = Student(
            registration_number="24091A0504",
            name="Invalid Email Student",
            date_of_birth=date(2006, 5, 4),
            password_hash=hash_secret("04-05-2006"),
            gender="Female",
            section="A1",
            group_name="A",
        )
        db.add_all([s_missing, s_invalid])
        db.flush()
        db.add_all([
            TeamMember(
                team_id=t1.id,
                student_id=s_missing.id,
                member_order=2,
                is_leader=False,
                registration_number=s_missing.registration_number,
                student_name=s_missing.name,
                gender="Male",
                section="A1",
                group_name="A",
                email="",
                mobile_number="9876543213",
                github_url="https://github.com/s3",
                linkedin_url="https://www.linkedin.com/in/s3",
            ),
            TeamMember(
                team_id=t1.id,
                student_id=s_invalid.id,
                member_order=3,
                is_leader=False,
                registration_number=s_invalid.registration_number,
                student_name=s_invalid.name,
                gender="Female",
                section="A1",
                group_name="A",
                email="not-an-email",
                mobile_number="9876543214",
                github_url="https://github.com/s4",
                linkedin_url="https://www.linkedin.com/in/s4",
            ),
        ])
        db.commit()

    # 3. Partial bulk delivery + valid student succeeds (status=ACCEPTED, not DELIVERED)
    sent_to = []

    def _ok_bulk(msg, _cfg):
        sent_to.append(msg["To"])
        return "re_bulk_1"

    monkeypatch.setattr(email_svc, "_resend_http_send", _ok_bulk)
    res_ok = client.post("/api/admin/emails/send-all", headers=admin_hdrs)
    assert res_ok.status_code == 200, res_ok.text
    assert res_ok.json()["sent_now"] == 1
    assert res_ok.json()["failed_now"] == 1  # invalid email
    assert sent_to == ["student1@rgmcet.edu.in"]

    # Repeated bulk-send skips already accepted student1
    sent_to.clear()
    res_repeat = client.post("/api/admin/emails/send-all", headers=admin_hdrs)
    assert res_repeat.status_code == 200
    assert res_repeat.json()["skipped_already_sent"] == 1
    assert res_repeat.json()["sent_now"] == 0
    assert sent_to == []

    # 4. Resend DNS failure & Auth failure (401)
    with SessionLocal() as db:
        db.query(EmailLog).update({"status": "PENDING"})
        db.commit()

    def _dns_fail(_msg, _cfg):
        err = httpx.ConnectError("getaddrinfo failed")
        err.__cause__ = socket.gaierror("DNS failed")
        raise RuntimeError(email_svc._classify_network_error(err))

    monkeypatch.setattr(email_svc, "_resend_http_send", _dns_fail)
    res_dns = client.post("/api/admin/emails/send-all", headers=admin_hdrs)
    assert res_dns.status_code == 200
    assert res_dns.json()["failed_now"] >= 1

    with SessionLocal() as db:
        db.query(EmailLog).update({"status": "PENDING"})
        db.commit()

    def _auth_fail(_msg, _cfg):
        raise RuntimeError("Resend API HTTP 401 (invalid API key)")

    monkeypatch.setattr(email_svc, "_resend_http_send", _auth_fail)
    res_auth = client.post("/api/admin/emails/send-all", headers=admin_hdrs)
    assert res_auth.status_code == 200
    assert res_auth.json()["failed_now"] >= 1

    # 5. Database transaction failure returns HTTP 500 (never 200)
    def _db_boom(*_args, **_kwargs):
        raise OperationalError("SELECT 1", {}, Exception("db down"))

    monkeypatch.setattr(email_svc, "send_team_confirmation_emails", _db_boom)
    res_db_err = client.post("/api/admin/emails/send-all", headers=admin_hdrs)
    assert res_db_err.status_code == 500
    assert "database error" in res_db_err.json()["detail"].lower()

    # 6. No eligible registered students (0 teams) returns clean 200 with 0 processed
    monkeypatch.undo()
    with SessionLocal() as db:
        db.query(EmailLog).delete()
        db.query(TeamMember).delete()
        db.query(Team).delete()
        db.commit()
    res_empty = client.post("/api/admin/emails/send-all", headers=admin_hdrs)
    assert res_empty.status_code == 200
    assert res_empty.json()["teams_processed"] == 0
    assert res_empty.json()["sent_now"] == 0


def test_single_email_retry_states_and_invalid_recipient(email_env, monkeypatch):
    client, SessionLocal = email_env
    admin_hdrs = _admin_headers(client)

    monkeypatch.setenv("RESEND_API_KEY", "re_retry_test_key")
    monkeypatch.setenv("EMAIL_FROM", "Assignment Team Registration <noreply@rgmcet.edu.in>")

    with SessionLocal() as db:
        log = db.query(EmailLog).first()
        log_id = log.id

    # 1. Temporarily unavailable Resend records FAILED and increments attempts
    monkeypatch.setattr(
        email_svc,
        "_resend_http_send",
        lambda *_a, **_kw: (_ for _ in ()).throw(RuntimeError("Resend API HTTP 503: unavailable")),
    )
    r1 = client.post(f"/api/admin/emails/{log_id}/resend", headers=admin_hdrs)
    assert r1.status_code == 200, r1.text
    assert r1.json()["status"] == "FAILED"
    assert r1.json()["attempts"] == 1
    assert "503" in r1.json()["error_message"]

    # 2. Retry when already SENDING returns 409 Conflict (prevents duplicate submission)
    with SessionLocal() as db:
        db.query(EmailLog).filter(EmailLog.id == log_id).update({"status": "SENDING"})
        db.commit()
    r_conflict = client.post(f"/api/admin/emails/{log_id}/resend", headers=admin_hdrs)
    assert r_conflict.status_code == 409

    # 3. Retry with invalid recipient records FAILED without calling Resend
    with SessionLocal() as db:
        db.query(EmailLog).filter(EmailLog.id == log_id).update(
            {"status": "FAILED", "recipient_email": "invalid-email"}
        )
        db.commit()
    r_invalid = client.post(f"/api/admin/emails/{log_id}/resend", headers=admin_hdrs)
    assert r_invalid.status_code == 200
    assert r_invalid.json()["status"] == "FAILED"
    assert "Invalid recipient" in r_invalid.json()["error_message"]


def test_resend_403_unverified_domain_handling_and_recovery(email_env, monkeypatch):
    client, SessionLocal = email_env
    admin_hdrs = _admin_headers(client)

    monkeypatch.setenv("RESEND_API_KEY", "re_403_test_key")
    monkeypatch.setenv("EMAIL_FROM", "Assignment Team Registration <noreply@unverified-rgmcet.edu.in>")

    with SessionLocal() as db:
        log_id = db.query(EmailLog).first().id

    http_calls = []

    class _Resp403:
        status_code = 403
        text = '{"statusCode":403,"name":"validation_error","message":"The unverified-rgmcet.edu.in domain is not verified."}'
        headers = {}

        def json(self):
            return {
                "statusCode": 403,
                "name": "validation_error",
                "message": "The unverified-rgmcet.edu.in domain is not verified.",
            }

    class _Client403:
        def __init__(self, **_kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def post(self, *_args, **_kwargs):
            http_calls.append("post")
            return _Resp403()

    monkeypatch.setattr(email_svc.httpx, "Client", _Client403)

    # 1. Permanent 403 is NOT retried automatically, marks FAILED, and stores clear warning
    res = client.post(f"/api/admin/emails/{log_id}/resend", headers=admin_hdrs)
    assert res.status_code == 200, res.text
    assert len(http_calls) == 1
    body = res.json()
    assert body["status"] == "FAILED"
    assert "not verified in Resend" in body["error_message"]
    assert "unverified-rgmcet.edu.in" in body["error_message"]

    # 2. Config status exposes domain_verification_warning
    cfg_res = client.get("/api/admin/emails/config", headers=admin_hdrs)
    assert cfg_res.status_code == 200
    assert cfg_res.json()["sender_domain"] == "unverified-rgmcet.edu.in"
    assert "not verified in Resend" in cfg_res.json()["domain_verification_warning"]

    # 3. After domain is verified, Verify Configuration succeeds and retry succeeds
    monkeypatch.setattr(
        email_svc,
        "_probe_resend_connectivity",
        lambda *_a, **_kw: (True, "Connected and domain verified."),
    )
    verify_ok = client.post("/api/admin/emails/verify", headers=admin_hdrs)
    assert verify_ok.status_code == 200
    assert verify_ok.json()["ok"] is True

    monkeypatch.setattr(email_svc, "_resend_http_send", lambda *_a, **_kw: "re_after_verify_1")
    retry_ok = client.post("/api/admin/emails/retry-failed", headers=admin_hdrs)
    assert retry_ok.status_code == 200
    assert retry_ok.json()["sent_now"] == 1






