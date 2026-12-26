"""Tests for Phase 1 team descriptions and Phase 2-4 Clear All / Individual Team Clearing."""

from __future__ import annotations

from datetime import date

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.config import get_settings
from app.database import Base, get_db
from app.main import app
from app.models import (
    Faculty,
    FacultyTeamAllocation,
    Student,
    Team,
    TeamMember,
)
import app.rate_limit as rate_limit_mod
from app.security import hash_secret
from app.seed import ensure_seed_data
from app.services.validation import TEAM_SIZE_TERMS


@pytest.fixture()
def clear_teams_env(monkeypatch, tmp_path):
    db_file = tmp_path / "clear_teams_test.sqlite3"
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
        students = []
        for idx in range(1, 5):
            students.append(
                Student(
                    registration_number=f"24091A05{idx:02d}",
                    name=f"Student {idx}",
                    date_of_birth=date(2006, 5, idx),
                    password_hash=hash_secret(f"{idx:02d}-05-2006"),
                    gender="Male" if idx % 2 == 1 else "Female",
                    section="A1",
                    group_name="A",
                )
            )
        db.add_all(students)
        db.add(
            Faculty(
                original_serial_number=1,
                faculty_code="FAC001",
                name="Dr. Mentor One",
                department="CSE",
                status="Active",
                max_teams=4,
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


def _student_headers(client: TestClient, reg: str, pwd: str) -> dict[str, str]:
    resp = client.post(
        "/api/auth/student/login",
        json={"registration_number": reg, "password": pwd},
    )
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def _register_team(client: TestClient, headers: dict[str, str], regs: list[tuple[str, str, str, str]]):
    members = []
    for idx, (reg, name, gender, sec) in enumerate(regs, start=1):
        members.append(
            {
                "registration_number": reg,
                "student_name": name,
                "gender": gender,
                "section": sec,
                "email": f"{reg.lower()}@rgmcet.edu.in",
                "mobile_number": f"98765432{idx}{reg[-2:]}",
                "github_url": f"https://github.com/{reg.lower()}",
                "linkedin_url": f"https://www.linkedin.com/in/{reg.lower()}",
            }
        )
    resp = client.post(
        "/api/teams/submit",
        headers=headers,
        json={"team_size": len(regs), "terms_accepted": True, "members": members},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def test_team_descriptions_updated_no_patent():
    assert TEAM_SIZE_TERMS[2]["team_development"] == "Design and develop an application and deploy it successfully."
    assert (
        TEAM_SIZE_TERMS[3]["team_development"]
        == "Design, develop, and deploy an industry-ready project."
    )
    assert "patent" not in TEAM_SIZE_TERMS[3]["team_development"].lower()
    assert (
        TEAM_SIZE_TERMS[4]["team_development"]
        == "Design, develop, deploy an application, and prepare a research publication paper."
    )


def test_clear_individual_and_clear_all_teams_end_to_end(clear_teams_env, monkeypatch):
    client, SessionLocal = clear_teams_env
    admin_hdrs = _admin_headers(client)
    s1_hdrs = _student_headers(client, "24091A0501", "01-05-2006")
    s3_hdrs = _student_headers(client, "24091A0503", "03-05-2006")

    # 1. Unauthenticated and student access blocked
    assert client.post("/api/admin/teams/clear-all").status_code == 401
    assert client.post("/api/admin/teams/clear-all", headers=s1_hdrs).status_code == 403
    assert client.post("/api/admin/teams/1/clear", headers=s1_hdrs).status_code == 403

    # 2. Register two teams and allocate both to Dr. Mentor One
    t1 = _register_team(
        client,
        s1_hdrs,
        [
            ("24091A0501", "Student 1", "Male", "A1"),
            ("24091A0502", "Student 2", "Female", "A1"),
        ],
    )
    t2 = _register_team(
        client,
        s3_hdrs,
        [
            ("24091A0503", "Student 3", "Male", "A1"),
            ("24091A0504", "Student 4", "Female", "A1"),
        ],
    )
    with SessionLocal() as db:
        fac_id = db.query(Faculty).first().id

    assert client.post("/api/teams/faculty-guide", headers=s1_hdrs, json={"faculty_id": fac_id}).status_code == 201
    assert client.post("/api/teams/faculty-guide", headers=s3_hdrs, json={"faculty_id": fac_id}).status_code == 201

    # 3. Clear only Team 1 -> Team 2 remains unchanged
    clr1 = client.post(f"/api/admin/teams/{t1['id']}/clear", headers=admin_hdrs)
    assert clr1.status_code == 200, clr1.text
    assert clr1.json()["cleared_team_number"] == t1["team_number"]

    teams_after_one = client.get("/api/admin/teams?page=1&page_size=20", headers=admin_hdrs).json()
    assert teams_after_one["total"] == 1
    assert teams_after_one["items"][0]["id"] == t2["id"]

    # Released student 1 can register a fresh team again
    t1_re = _register_team(
        client,
        s1_hdrs,
        [
            ("24091A0501", "Student 1", "Male", "A1"),
            ("24091A0502", "Student 2", "Female", "A1"),
        ],
    )
    assert client.post("/api/teams/faculty-guide", headers=s1_hdrs, json={"faculty_id": fac_id}).status_code == 201

    # 4. Transaction rollback test on simulated error during Clear All
    import app.services.team_service as ts

    orig_delete = ts.delete

    def _boom_on_team(model):
        if model is Team:
            raise RuntimeError("Simulated DB failure")
        return orig_delete(model)

    monkeypatch.setattr(ts, "delete", _boom_on_team)
    fail_res = client.post("/api/admin/teams/clear-all", headers=admin_hdrs)
    assert fail_res.status_code == 500
    monkeypatch.setattr(ts, "delete", orig_delete)

    # Both teams still exist after rollback
    assert client.get("/api/admin/teams?page=1&page_size=20", headers=admin_hdrs).json()["total"] == 2

    # 5. Clear All Teams succeeds and resets teams & allocations while preserving students & faculty
    clr_all = client.post("/api/admin/teams/clear-all", headers=admin_hdrs)
    assert clr_all.status_code == 200, clr_all.text
    body = clr_all.json()
    assert body["cleared_teams_count"] == 2
    assert body["released_students_count"] == 4

    stats = client.get("/api/admin/stats", headers=admin_hdrs).json()
    assert stats["total_teams"] == 0
    assert stats["total_allocated_teams"] == 0
    assert stats["total_students"] == 4
    assert stats["total_faculty"] == 1

    with SessionLocal() as db:
        assert db.query(Team).count() == 0
        assert db.query(TeamMember).count() == 0
        assert db.query(FacultyTeamAllocation).count() == 0
        assert db.query(Student).count() == 4
        assert db.query(Faculty).count() == 1

    # Students can still log in and re-register
    s1_hdrs_again = _student_headers(client, "24091A0501", "01-05-2006")
    _register_team(
        client,
        s1_hdrs_again,
        [
            ("24091A0501", "Student 1", "Male", "A1"),
            ("24091A0502", "Student 2", "Female", "A1"),
        ],
    )
