"""Tests for Student Portal Faculty Guide Selection, server validation, and capacity locking."""

from __future__ import annotations

from datetime import date

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.config import get_settings
from app.database import Base, get_db
from app.main import app
from app.models import Faculty, FacultyTeamAllocation, Student, Team, TeamMember
import app.rate_limit as rate_limit_mod
from app.security import hash_secret
from app.seed import ensure_seed_data


@pytest.fixture()
def guide_env(monkeypatch, tmp_path):
    db_file = tmp_path / "faculty_guide_test.sqlite3"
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
        # Team 1 students
        s1 = Student(
            registration_number="24091A0501",
            name="Leader One",
            date_of_birth=date(2006, 5, 1),
            password_hash=hash_secret("01-05-2006"),
            gender="Male",
            section="A1",
            group_name="A",
        )
        s2 = Student(
            registration_number="24091A0502",
            name="Member Two",
            date_of_birth=date(2006, 5, 2),
            password_hash=hash_secret("02-05-2006"),
            gender="Female",
            section="A1",
            group_name="A",
        )
        # Team 2 students
        s3 = Student(
            registration_number="24091A0503",
            name="Leader Two",
            date_of_birth=date(2006, 5, 3),
            password_hash=hash_secret("03-05-2006"),
            gender="Male",
            section="A2",
            group_name="A",
        )
        s4 = Student(
            registration_number="24091A0504",
            name="Member Four",
            date_of_birth=date(2006, 5, 4),
            password_hash=hash_secret("04-05-2006"),
            gender="Female",
            section="A2",
            group_name="A",
        )
        db.add_all([s1, s2, s3, s4])
        db.flush()

        t1 = Team(
            team_number="TEAM-001",
            team_size=2,
            group_name="Group A",
            leader_student_id=s1.id,
            is_locked=True,
        )
        t2 = Team(
            team_number="TEAM-002",
            team_size=2,
            group_name="Group A",
            leader_student_id=s3.id,
            is_locked=True,
        )
        db.add_all([t1, t2])
        db.flush()

        db.add_all(
            [
                TeamMember(
                    team_id=t1.id,
                    student_id=s1.id,
                    member_order=1,
                    is_leader=True,
                    registration_number=s1.registration_number,
                    student_name=s1.name,
                    gender=s1.gender,
                    section=s1.section,
                    group_name="Group A",
                    email="s1@rgmcet.edu.in",
                    mobile_number="9876543210",
                    github_url="https://github.com/s1",
                    linkedin_url="https://www.linkedin.com/in/s1",
                ),
                TeamMember(
                    team_id=t1.id,
                    student_id=s2.id,
                    member_order=2,
                    is_leader=False,
                    registration_number=s2.registration_number,
                    student_name=s2.name,
                    gender=s2.gender,
                    section=s2.section,
                    group_name="Group A",
                    email="s2@rgmcet.edu.in",
                    mobile_number="9876543211",
                    github_url="https://github.com/s2",
                    linkedin_url="https://www.linkedin.com/in/s2",
                ),
                TeamMember(
                    team_id=t2.id,
                    student_id=s3.id,
                    member_order=1,
                    is_leader=True,
                    registration_number=s3.registration_number,
                    student_name=s3.name,
                    gender=s3.gender,
                    section=s3.section,
                    group_name="Group A",
                    email="s3@rgmcet.edu.in",
                    mobile_number="9876543212",
                    github_url="https://github.com/s3",
                    linkedin_url="https://www.linkedin.com/in/s3",
                ),
                TeamMember(
                    team_id=t2.id,
                    student_id=s4.id,
                    member_order=2,
                    is_leader=False,
                    registration_number=s4.registration_number,
                    student_name=s4.name,
                    gender=s4.gender,
                    section=s4.section,
                    group_name="Group A",
                    email="s4@rgmcet.edu.in",
                    mobile_number="9876543213",
                    github_url="https://github.com/s4",
                    linkedin_url="https://www.linkedin.com/in/s4",
                ),
            ]
        )

        f1 = Faculty(
            original_serial_number=1,
            faculty_code="FAC001",
            name="Dr. Faculty A",
            department="CSE",
            status="Active",
            max_teams=1,
        )
        f2 = Faculty(
            original_serial_number=2,
            faculty_code="FAC002",
            name="Dr. Faculty B",
            department="CSE",
            status="Active",
            max_teams=4,
        )
        db.add_all([f1, f2])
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


def test_faculty_guide_selection_end_to_end(guide_env):
    client, SessionLocal = guide_env
    admin_headers = _admin_headers(client)
    t1_headers = _student_headers(client, "24091A0501", "01-05-2006")
    t2_headers = _student_headers(client, "24091A0503", "03-05-2006")

    with SessionLocal() as db:
        fac_a = db.query(Faculty).filter(Faculty.faculty_code == "FAC001").one()
        fac_b = db.query(Faculty).filter(Faculty.faculty_code == "FAC002").one()
        fac_a_id, fac_b_id = fac_a.id, fac_b.id

    # 1. Stop Faculty Selection Server -> Student sees unavailable & POST returns 503
    stop_res = client.post("/api/admin/server/faculty-selection/stop", headers=admin_headers)
    assert stop_res.status_code == 200

    off_status = client.get("/api/teams/faculty-guide", headers=t1_headers)
    assert off_status.status_code == 200
    off_json = off_status.json()
    assert off_json["server_available"] is False
    assert off_json["already_selected"] is False
    assert off_json["faculties"] == []

    off_post = client.post(
        "/api/teams/faculty-guide",
        json={"faculty_id": fac_a_id},
        headers=t1_headers,
    )
    assert off_post.status_code == 503

    # 2. Start Faculty Selection Server -> Faculties become available
    start_res = client.post("/api/admin/server/faculty-selection/start", headers=admin_headers)
    assert start_res.status_code == 200

    on_status = client.get("/api/teams/faculty-guide", headers=t1_headers)
    assert on_status.status_code == 200
    on_json = on_status.json()
    assert on_json["server_available"] is True
    assert len(on_json["faculties"]) == 2
    assert on_json["faculties"][0]["is_full"] is False
    assert on_json["faculties"][0]["max_teams"] == 1
    assert on_json["faculties"][0]["allocated_teams"] == 0

    # 3. Team 1 selects Faculty A (max_teams=1) -> succeeds and locks
    sel1 = client.post(
        "/api/teams/faculty-guide",
        json={"faculty_id": fac_a_id},
        headers=t1_headers,
    )
    assert sel1.status_code == 201, sel1.text
    sel1_json = sel1.json()
    assert sel1_json["message"] == "Faculty Guide Successfully Selected!"
    assert sel1_json["selection"]["team_number"] == "TEAM-001"
    assert sel1_json["selection"]["faculty_name"] == "Dr. Faculty A"

    # Team 1 cannot re-submit
    dup_sel1 = client.post(
        "/api/teams/faculty-guide",
        json={"faculty_id": fac_b_id},
        headers=t1_headers,
    )
    assert dup_sel1.status_code == 409

    # 4. Team 2 sees Faculty A as full (is_full=True) and cannot select Faculty A
    t2_status = client.get("/api/teams/faculty-guide", headers=t2_headers).json()
    fac_a_opt = next(f for f in t2_status["faculties"] if f["id"] == fac_a_id)
    assert fac_a_opt["allocated_teams"] == 1
    assert fac_a_opt["remaining_slots"] == 0
    assert fac_a_opt["is_full"] is True

    over_alloc = client.post(
        "/api/teams/faculty-guide",
        json={"faculty_id": fac_a_id},
        headers=t2_headers,
    )
    assert over_alloc.status_code == 409
    assert "Allocation Full" in over_alloc.json()["detail"]

    # Team 2 selects Faculty B -> succeeds
    sel2 = client.post(
        "/api/teams/faculty-guide",
        json={"faculty_id": fac_b_id},
        headers=t2_headers,
    )
    assert sel2.status_code == 201, sel2.text

    # 5. Admin faculty list reflects accurate allocated_teams & remaining_slots
    admin_facs = client.get("/api/admin/faculty", headers=admin_headers).json()
    admin_a = next(f for f in admin_facs if f["id"] == fac_a_id)
    admin_b = next(f for f in admin_facs if f["id"] == fac_b_id)
    assert admin_a["max_teams"] == 1
    assert admin_a["allocated_teams"] == 1
    assert admin_a["remaining_slots"] == 0
    assert admin_b["max_teams"] == 4
    assert admin_b["allocated_teams"] == 1
    assert admin_b["remaining_slots"] == 3
