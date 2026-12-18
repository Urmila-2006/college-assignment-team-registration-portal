"""Tests for independent Team Selection Server and Faculty Selection Server controls."""

from __future__ import annotations

from datetime import date

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.config import get_settings
from app.database import Base, get_db
from app.main import app
from app.models import Faculty, PortalServerConfig, Student
import app.rate_limit as rate_limit_mod
from app.security import hash_secret
from app.seed import ensure_seed_data


@pytest.fixture()
def server_env(monkeypatch, tmp_path):
    db_file = tmp_path / "server_controls_test.sqlite3"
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
        db.add(
            Student(
                registration_number="24091A0501",
                name="Student One",
                date_of_birth=date(2006, 5, 1),
                password_hash=hash_secret("01-05-2006"),
                gender="Male",
                section="A1",
                group_name="A",
            )
        )
        db.add(
            Faculty(
                original_serial_number=1,
                faculty_code="FAC001",
                name="Dr. Test Faculty",
                department="CSE",
                status="Active",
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


def _student_headers(client: TestClient) -> dict[str, str]:
    resp = client.post(
        "/api/auth/student/login",
        json={"registration_number": "24091A0501", "password": "01-05-2006"},
    )
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_independent_server_controls_persistence_and_enforcement(server_env):
    client, SessionLocal = server_env
    admin_headers = _admin_headers(client)

    # 1. Both servers default to RUNNING
    status_res = client.get("/api/admin/server/status", headers=admin_headers)
    assert status_res.status_code == 200, status_res.text
    data = status_res.json()
    assert data["team_selection_status"] == "RUNNING"
    assert data["faculty_selection_status"] == "RUNNING"
    assert data["can_start"] is False
    assert data["can_stop"] is True
    assert data["faculty_can_start"] is False
    assert data["faculty_can_stop"] is True

    # 2. Stopping Faculty Selection Server must NOT affect Team Selection Server
    stop_fac = client.post(
        "/api/admin/server/faculty-selection/stop", headers=admin_headers
    )
    assert stop_fac.status_code == 200, stop_fac.text
    stop_fac_json = stop_fac.json()
    assert stop_fac_json["server_target"] == "faculty_selection"
    assert stop_fac_json["status"] == "STOPPED"
    assert stop_fac_json["faculty_selection_status"] == "STOPPED"
    assert stop_fac_json["team_selection_status"] == "RUNNING"

    pub = client.get("/api/portal/status").json()
    assert pub["available"] is True
    assert pub["team_selection_status"] == "RUNNING"
    assert pub["faculty_selection_available"] is False
    assert pub["faculty_selection_status"] == "STOPPED"

    # Student login STILL works while Faculty Selection Server is stopped
    student_headers = _student_headers(client)

    # Faculty selection operations are blocked on backend with 503
    with SessionLocal() as db:
        fac_id = db.query(Faculty).first().id

    patch_res = client.patch(
        f"/api/admin/faculty/{fac_id}/team-counts",
        json={"two_p_teams": 1, "three_p_teams": 0, "four_p_teams": 0},
        headers=admin_headers,
    )
    assert patch_res.status_code == 503
    assert "Faculty Selection Server is currently stopped" in patch_res.json()["detail"]

    reset_res = client.post("/api/admin/faculty/reset-counts", headers=admin_headers)
    assert reset_res.status_code == 503

    # 3. Duplicate stop on Faculty Selection Server returns 409
    dup_stop_fac = client.post(
        "/api/admin/server/faculty-selection/stop", headers=admin_headers
    )
    assert dup_stop_fac.status_code == 409

    # 4. Start Faculty Selection Server again; Team Selection stays RUNNING
    start_fac = client.post(
        "/api/admin/server/faculty-selection/start", headers=admin_headers
    )
    assert start_fac.status_code == 200, start_fac.text
    assert start_fac.json()["faculty_selection_status"] == "RUNNING"
    assert start_fac.json()["team_selection_status"] == "RUNNING"

    patch_ok = client.patch(
        f"/api/admin/faculty/{fac_id}/team-counts",
        json={"two_p_teams": 1, "three_p_teams": 0, "four_p_teams": 0},
        headers=admin_headers,
    )
    assert patch_ok.status_code == 200, patch_ok.text

    # 5. Stopping Team Selection Server must NOT affect Faculty Selection Server
    stop_team = client.post(
        "/api/admin/server/team-selection/stop", headers=admin_headers
    )
    assert stop_team.status_code == 200, stop_team.text
    assert stop_team.json()["team_selection_status"] == "STOPPED"
    assert stop_team.json()["faculty_selection_status"] == "RUNNING"

    # Student login is blocked (503) while Faculty Selection still works
    blocked_login = client.post(
        "/api/auth/student/login",
        json={"registration_number": "24091A0501", "password": "01-05-2006"},
    )
    assert blocked_login.status_code == 503

    patch_still_ok = client.patch(
        f"/api/admin/faculty/{fac_id}/team-counts",
        json={"two_p_teams": 2, "three_p_teams": 0, "four_p_teams": 0},
        headers=admin_headers,
    )
    assert patch_still_ok.status_code == 200

    # 6. Verify DB persistence directly
    with SessionLocal() as db:
        cfg = db.query(PortalServerConfig).filter(PortalServerConfig.id == 1).one()
        assert cfg.portal_status == "STOPPED"
        assert cfg.faculty_selection_status == "RUNNING"

    # 7. Student token cannot toggle either server
    for endpoint in (
        "/api/admin/server/team-selection/start",
        "/api/admin/server/team-selection/stop",
        "/api/admin/server/faculty-selection/start",
        "/api/admin/server/faculty-selection/stop",
    ):
        r = client.post(endpoint, headers=student_headers)
        assert r.status_code in (401, 403, 503)

    # Restore Team Selection Server to RUNNING
    restore_team = client.post(
        "/api/admin/server/team-selection/start", headers=admin_headers
    )
    assert restore_team.status_code == 200


def test_transient_database_interface_error_returns_503(server_env, monkeypatch):
    from sqlalchemy.exc import InterfaceError as SQLAlchemyInterfaceError
    import app.main as app_main

    client, _ = server_env

    def _raise_interface_error(*_args, **_kwargs):
        raise SQLAlchemyInterfaceError("SELECT 1", {}, Exception("connection lost"))

    monkeypatch.setattr(app_main, "get_portal_availability", _raise_interface_error)
    resp = client.get("/api/portal/status")
    assert resp.status_code == 503
    assert resp.headers.get("Retry-After") == "2"
    assert "temporarily unavailable" in resp.json()["detail"]
