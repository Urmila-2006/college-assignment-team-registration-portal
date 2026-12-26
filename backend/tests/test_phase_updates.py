"""Isolated integration tests for Phases 1-3:
1. Automatic Team Leader assignment (Member 1 locked as leader)
2. Strict unique email and mobile validation across teams, students, and DB constraints
3. Admin Dashboard Team Distribution removal while preserving core stats and management APIs
"""

from __future__ import annotations

from datetime import date

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import get_settings
from app.database import Base, get_db
from app.main import app
from app.models import Student, Team, TeamMember
import app.rate_limit as rate_limit_mod
from app.security import hash_secret
from app.seed import ensure_seed_data
from app.services.validation import (
    DUPLICATE_EMAIL_MESSAGE,
    DUPLICATE_MOBILE_MESSAGE,
    TERMS_VERSION,
    build_terms_confirmation_text,
)


@pytest.fixture()
def isolated_env(monkeypatch):
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(
        bind=engine, autocommit=False, autoflush=False, expire_on_commit=False
    )

    rate_limit_mod.clear_memory_rate_limits()
    monkeypatch.setattr(
        rate_limit_mod,
        "_consume_postgres",
        lambda key, max_requests, window_seconds: (True, max_requests, window_seconds),
    )
    monkeypatch.setattr(rate_limit_mod.settings, "RATE_LIMIT_ENABLED", False)

    with TestingSessionLocal() as db:
        ensure_seed_data(db)
        students = [
            Student(
                registration_number="24091A0501",
                name="Leader One",
                date_of_birth=date(2006, 8, 15),
                password_hash=hash_secret("15-08-2006"),
                gender="Male",
                section="A1",
                group_name="A",
            ),
            Student(
                registration_number="24091A0502",
                name="Member Two",
                date_of_birth=date(2006, 3, 22),
                password_hash=hash_secret("22-03-2006"),
                gender="Female",
                section="A2",
                group_name="A",
            ),
            Student(
                registration_number="24091A0503",
                name="Leader Two",
                date_of_birth=date(2006, 5, 10),
                password_hash=hash_secret("10-05-2006"),
                gender="Female",
                section="A4",
                group_name="B",
            ),
            Student(
                registration_number="24091A0504",
                name="Member Four",
                date_of_birth=date(2006, 7, 19),
                password_hash=hash_secret("19-07-2006"),
                gender="Male",
                section="A5",
                group_name="B",
            ),
            Student(
                registration_number="24091A0505",
                name="Preloaded Contact Student",
                date_of_birth=date(2006, 9, 12),
                password_hash=hash_secret("12-09-2006"),
                gender="Male",
                section="A6",
                group_name="B",
                email="existing.student@college.edu",
                mobile_number="9988776655",
            ),
        ]
        db.add_all(students)
        db.commit()

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield client, TestingSessionLocal
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def _student_login(client: TestClient, reg_no: str, dob: str) -> str:
    resp = client.post(
        "/api/auth/student/login",
        json={"registration_number": reg_no, "password": dob},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def _admin_login(client: TestClient) -> str:
    settings = get_settings()
    resp = client.post(
        "/api/auth/admin/login",
        json={
            "username": settings.DEFAULT_ADMIN_USERNAME,
            "password": settings.DEFAULT_ADMIN_PASSWORD,
        },
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def _member_payload(
    reg: str,
    name: str,
    gender: str,
    section: str,
    email: str,
    mobile: str,
    slug: str,
    cgpa: float = 8.75,
) -> dict:
    return {
        "student_name": name,
        "registration_number": reg,
        "gender": gender,
        "section": section,
        "email": email,
        "mobile_number": mobile,
        "cgpa": cgpa,
        "github_url": f"https://github.com/{slug}",
        "linkedin_url": f"https://www.linkedin.com/in/{slug}",
    }


def test_phase1_automatic_leader_and_persistence(isolated_env):
    client, SessionMaker = isolated_env
    token1 = _student_login(client, "24091A0501", "15-08-2006")

    # Cannot submit with someone else in Member 1 position (no manual leader switching)
    wrong_leader = client.post(
        "/api/teams/submit",
        headers={"Authorization": f"Bearer {token1}"},
        json={
            "team_size": 2,
            "terms_accepted": True,
            "terms_version": TERMS_VERSION,
            "confirmation_text": build_terms_confirmation_text(2),
            "members": [
                _member_payload(
                    "24091A0502",
                    "Member Two",
                    "Female",
                    "A2",
                    "two@college.edu",
                    "9876543211",
                    "membertwo",
                ),
                _member_payload(
                    "24091A0501",
                    "Leader One",
                    "Male",
                    "A1",
                    "one@college.edu",
                    "9876543210",
                    "leaderone",
                ),
            ],
        },
    )
    assert wrong_leader.status_code == 400
    assert "Team Member 1 must be the logged-in team leader" in wrong_leader.text

    # Valid registration assigns Member 1 as leader automatically
    ok = client.post(
        "/api/teams/submit",
        headers={"Authorization": f"Bearer {token1}"},
        json={
            "team_size": 2,
            "terms_accepted": True,
            "terms_version": TERMS_VERSION,
            "confirmation_text": build_terms_confirmation_text(2),
            "members": [
                _member_payload(
                    "24091A0501",
                    "Leader One",
                    "Male",
                    "A1",
                    "  Leader.One@College.EDU ",
                    "+91 98765-43210",
                    "leaderone",
                ),
                _member_payload(
                    "24091A0502",
                    "Member Two",
                    "Female",
                    "A2",
                    "member.two@college.edu",
                    "09876543211",
                    "membertwo",
                ),
            ],
        },
    )
    assert ok.status_code == 201, ok.text
    body = ok.json()
    assert body["team_number"] == "24CSE001"
    assert body["leader_registration_number"] == "24091A0501"
    assert body["members"][0]["is_leader"] is True
    assert body["members"][0]["email"] == "leader.one@college.edu"
    assert body["members"][0]["mobile_number"] == "9876543210"
    assert body["members"][1]["is_leader"] is False
    assert body["members"][1]["mobile_number"] == "9876543211"

    # Re-login and refresh persistence check
    token1_relogin = _student_login(client, "24091A0501", "15-08-2006")
    my_team = client.get(
        "/api/teams/my-team",
        headers={"Authorization": f"Bearer {token1_relogin}"},
    )
    assert my_team.status_code == 200
    reloaded = my_team.json()
    assert reloaded["leader_registration_number"] == "24091A0501"
    assert reloaded["members"][0]["is_leader"] is True
    assert reloaded["members"][1]["is_leader"] is False

    # Direct DB check
    with SessionMaker() as db:
        db_team = db.query(Team).one()
        assert db_team.team_number == "24CSE001"
        db_members = db.query(TeamMember).order_by(TeamMember.member_order).all()
        assert db_members[0].is_leader is True
        assert db_members[1].is_leader is False


def test_phase2_unique_email_mobile_validation_and_rollback(isolated_env):
    client, SessionMaker = isolated_env
    token1 = _student_login(client, "24091A0501", "15-08-2006")

    # 1. Duplicate email within same team -> rejected, zero rows committed
    dup_same_email = client.post(
        "/api/teams/submit",
        headers={"Authorization": f"Bearer {token1}"},
        json={
            "team_size": 2,
            "terms_accepted": True,
            "members": [
                _member_payload(
                    "24091A0501",
                    "Leader One",
                    "Male",
                    "A1",
                    "shared@college.edu",
                    "9876543210",
                    "leader1",
                ),
                _member_payload(
                    "24091A0502",
                    "Member Two",
                    "Female",
                    "A2",
                    " SHARED@college.edu ",
                    "9876543211",
                    "member2",
                ),
            ],
        },
    )
    assert dup_same_email.status_code == 422
    assert DUPLICATE_EMAIL_MESSAGE in dup_same_email.text
    with SessionMaker() as db:
        assert db.query(Team).count() == 0
        assert db.query(TeamMember).count() == 0

    # 2. Duplicate mobile within same team -> rejected, zero rows committed
    dup_same_mobile = client.post(
        "/api/teams/submit",
        headers={"Authorization": f"Bearer {token1}"},
        json={
            "team_size": 2,
            "terms_accepted": True,
            "members": [
                _member_payload(
                    "24091A0501",
                    "Leader One",
                    "Male",
                    "A1",
                    "leader1@college.edu",
                    "9876543210",
                    "leader1",
                ),
                _member_payload(
                    "24091A0502",
                    "Member Two",
                    "Female",
                    "A2",
                    "member2@college.edu",
                    "+91 98765-43210",
                    "member2",
                ),
            ],
        },
    )
    assert dup_same_mobile.status_code == 422
    assert DUPLICATE_MOBILE_MESSAGE in dup_same_mobile.text
    with SessionMaker() as db:
        assert db.query(Team).count() == 0

    # 3. Valid Team 1 submission succeeds
    valid_t1 = client.post(
        "/api/teams/submit",
        headers={"Authorization": f"Bearer {token1}"},
        json={
            "team_size": 2,
            "terms_accepted": True,
            "members": [
                _member_payload(
                    "24091A0501",
                    "Leader One",
                    "Male",
                    "A1",
                    "leader1@college.edu",
                    "9876543210",
                    "leader1",
                ),
                _member_payload(
                    "24091A0502",
                    "Member Two",
                    "Female",
                    "A2",
                    "member2@college.edu",
                    "9876543211",
                    "member2",
                ),
            ],
        },
    )
    assert valid_t1.status_code == 201

    # 4. Cross-team check-contact endpoint detects both TeamMember and Student duplicates
    token3 = _student_login(client, "24091A0503", "10-05-2006")
    chk1 = client.post(
        "/api/teams/check-contact",
        headers={"Authorization": f"Bearer {token3}"},
        json={
            "registration_number": "24091A0503",
            "email": "LEADER1@COLLEGE.EDU",
            "mobile_number": "9876543211",
        },
    )
    assert chk1.status_code == 200
    assert chk1.json()["email_available"] is False
    assert chk1.json()["email_message"] == DUPLICATE_EMAIL_MESSAGE
    assert chk1.json()["mobile_available"] is False
    assert chk1.json()["mobile_message"] == DUPLICATE_MOBILE_MESSAGE

    # Preloaded student (24091A0505) own email/mobile allowed for themselves, rejected for others
    chk_other = client.post(
        "/api/teams/check-contact",
        headers={"Authorization": f"Bearer {token3}"},
        json={
            "registration_number": "24091A0503",
            "email": "existing.student@college.edu",
            "mobile_number": "9988776655",
        },
    )
    assert chk_other.status_code == 200
    assert chk_other.json()["email_available"] is False
    assert chk_other.json()["mobile_available"] is False

    chk_self = client.post(
        "/api/teams/check-contact",
        headers={"Authorization": f"Bearer {token3}"},
        json={
            "registration_number": "24091A0505",
            "email": "existing.student@college.edu",
            "mobile_number": "9988776655",
        },
    )
    assert chk_self.status_code == 200
    assert chk_self.json()["email_available"] is True
    assert chk_self.json()["mobile_available"] is True

    # 5. Cross-team duplicate email submission rejected cleanly without partial rows
    dup_cross_email = client.post(
        "/api/teams/submit",
        headers={"Authorization": f"Bearer {token3}"},
        json={
            "team_size": 2,
            "terms_accepted": True,
            "members": [
                _member_payload(
                    "24091A0503",
                    "Leader Two",
                    "Female",
                    "A4",
                    "LEADER1@COLLEGE.EDU",
                    "9876543212",
                    "leader2",
                ),
                _member_payload(
                    "24091A0504",
                    "Member Four",
                    "Male",
                    "A5",
                    "member4@college.edu",
                    "9876543213",
                    "member4",
                ),
            ],
        },
    )
    assert dup_cross_email.status_code == 409
    assert dup_cross_email.json()["detail"] == DUPLICATE_EMAIL_MESSAGE

    # 6. Cross-team duplicate mobile submission rejected cleanly without partial rows
    dup_cross_mobile = client.post(
        "/api/teams/submit",
        headers={"Authorization": f"Bearer {token3}"},
        json={
            "team_size": 2,
            "terms_accepted": True,
            "members": [
                _member_payload(
                    "24091A0503",
                    "Leader Two",
                    "Female",
                    "A4",
                    "leader2@college.edu",
                    "9876543211",
                    "leader2",
                ),
                _member_payload(
                    "24091A0504",
                    "Member Four",
                    "Male",
                    "A5",
                    "member4@college.edu",
                    "9876543213",
                    "member4",
                ),
            ],
        },
    )
    assert dup_cross_mobile.status_code == 409
    assert dup_cross_mobile.json()["detail"] == DUPLICATE_MOBILE_MESSAGE

    with SessionMaker() as db:
        assert db.query(Team).count() == 1
        assert db.query(TeamMember).count() == 2

    # 7. DB-level unique constraints enforce uniqueness even at raw ORM level
    with SessionMaker() as db:
        db.add(
            TeamMember(
                team_id=1,
                student_id=3,
                is_leader=False,
                member_order=3,
                student_name="Leader Two",
                registration_number="24091A0503",
                gender="Female",
                mobile_number="9876543299",
                email="leader1@college.edu",
                cgpa=8.5,
                section="A4",
                group_name="Group B",
                github_url="https://github.com/dbcheck1",
                linkedin_url="https://www.linkedin.com/in/dbcheck1",
            )
        )
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()

        db.add(
            TeamMember(
                team_id=1,
                student_id=4,
                is_leader=False,
                member_order=3,
                student_name="Member Four",
                registration_number="24091A0504",
                gender="Male",
                mobile_number="9876543210",
                email="unique.dbcheck@college.edu",
                cgpa=8.5,
                section="A5",
                group_name="Group B",
                github_url="https://github.com/dbcheck2",
                linkedin_url="https://www.linkedin.com/in/dbcheck2",
            )
        )
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()


def test_phase3_admin_stats_without_team_distribution(isolated_env):
    client, _ = isolated_env
    token1 = _student_login(client, "24091A0501", "15-08-2006")
    submit = client.post(
        "/api/teams/submit",
        headers={"Authorization": f"Bearer {token1}"},
        json={
            "team_size": 2,
            "terms_accepted": True,
            "members": [
                _member_payload(
                    "24091A0501",
                    "Leader One",
                    "Male",
                    "A1",
                    "leader1@college.edu",
                    "9876543210",
                    "leader1",
                ),
                _member_payload(
                    "24091A0502",
                    "Member Two",
                    "Female",
                    "A2",
                    "member2@college.edu",
                    "9876543211",
                    "member2",
                ),
            ],
        },
    )
    assert submit.status_code == 201

    admin_token = _admin_login(client)
    stats_resp = client.get(
        "/api/admin/stats",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert stats_resp.status_code == 200
    stats = stats_resp.json()
    assert stats["total_students"] == 5
    assert stats["total_teams"] == 1
    assert stats["total_registered_students"] == 2
    assert stats["students_not_registered"] == 3
    assert "group_a_teams" not in stats
    assert "group_b_teams" not in stats
    assert "section_breakdown" not in stats

    # Admin students & teams endpoints still accessible
    students_resp = client.get(
        "/api/admin/students",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert students_resp.status_code == 200
    assert len(students_resp.json()) == 5
    assert "batch_number" not in students_resp.json()[0]

    teams_resp = client.get(
        "/api/admin/teams",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert teams_resp.status_code == 200
    assert len(teams_resp.json()) == 1
    assert teams_resp.json()[0]["leader_registration_number"] == "24091A0501"
    assert "batch_number" not in teams_resp.json()[0]["members"][0]

    # Excel exports must not include Batch Number column
    from io import BytesIO
    from openpyxl import load_workbook

    for report in (
        "Registered_Students.xlsx",
        "Not_Registered_Students.xlsx",
        "Two_Member_Teams.xlsx",
        "Complete_Student_Database.xlsx",
        "Complete_Team_Details.xlsx",
    ):
        rep = client.get(
            f"/api/admin/reports/{report}",
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert rep.status_code == 200, report
        ws = load_workbook(BytesIO(rep.content)).active
        headers = [ws.cell(row=1, column=c).value for c in range(1, ws.max_column + 1)]
        assert not any("batch" in str(h or "").lower() for h in headers), (report, headers)

    # Admin adding student with duplicate email/mobile rejects cleanly
    dup_admin_add = client.post(
        "/api/admin/students",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "registration_number": "24091A0599",
            "name": "Duplicate Email Student",
            "date_of_birth": "01/01/2006",
            "email": "LEADER1@college.edu",
        },
    )
    assert dup_admin_add.status_code == 409
    assert dup_admin_add.json()["detail"] == DUPLICATE_EMAIL_MESSAGE


def test_phase5_student_login_and_cors(isolated_env):
    client, _ = isolated_env

    # 1. Preflight OPTIONS for deployed Railway frontend returns HTTP 204 with CORS headers
    preflight = client.options(
        "/api/auth/student/login",
        headers={
            "Origin": "https://rgmcseassignment.up.railway.app",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type,authorization",
        },
    )
    assert preflight.status_code == 204
    assert (
        preflight.headers.get("access-control-allow-origin")
        == "https://rgmcseassignment.up.railway.app"
    )

    # 2. Invalid registration number returns 401 credential error
    bad_reg = client.post(
        "/api/auth/student/login",
        json={"registration_number": "24091A9999", "password": "15/08/2006"},
    )
    assert bad_reg.status_code == 401
    assert bad_reg.json()["detail"] == "Invalid registration number or date of birth."

    # 3. Wrong DOB returns 401 credential error
    bad_dob = client.post(
        "/api/auth/student/login",
        json={"registration_number": "24091A0501", "password": "01/01/2000"},
    )
    assert bad_dob.status_code == 401
    assert bad_dob.json()["detail"] == "Invalid registration number or date of birth."

    # 4. Valid registration number + DD/MM/YYYY DOB succeeds and returns token + user info
    ok_login = client.post(
        "/api/auth/student/login",
        json={"registration_number": "24091a0501", "password": "15/08/2006"},
        headers={"Origin": "https://rgmcseassignment.up.railway.app"},
    )
    assert ok_login.status_code == 200, ok_login.text
    assert (
        ok_login.headers.get("access-control-allow-origin")
        == "https://rgmcseassignment.up.railway.app"
    )
    login_data = ok_login.json()
    token = login_data["access_token"]
    assert login_data["user"]["role"] == "student"
    assert login_data["user"]["identifier"] == "24091A0501"
    assert login_data["user"]["has_submitted_team"] is False

    # 5. Session refresh (/api/auth/me) works with Bearer token
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["role"] == "student"
    assert me.json()["identifier"] == "24091A0501"


def test_phase5_student_management_sync_4_member_team(isolated_env):
    client, SessionMaker = isolated_env
    token1 = _student_login(client, "24091A0501", "15-08-2006")

    # Register a 4-member team via Student Portal API
    reg_resp = client.post(
        "/api/teams/submit",
        headers={"Authorization": f"Bearer {token1}"},
        json={
            "team_size": 4,
            "terms_accepted": True,
            "terms_version": TERMS_VERSION,
            "confirmation_text": build_terms_confirmation_text(4),
            "members": [
                _member_payload(
                    "24091A0501",
                    "Leader One",
                    "Male",
                    "A1",
                    " Member1@College.EDU ",
                    "9111111111",
                    "mem1",
                ),
                _member_payload(
                    "24091A0502",
                    "Member Two",
                    "Female",
                    "A2",
                    "member2@college.edu",
                    "9222222222",
                    "mem2",
                ),
                _member_payload(
                    "24091A0503",
                    "Leader Two",
                    "Female",
                    "A4",
                    "member3@college.edu",
                    "9333333333",
                    "mem3",
                ),
                _member_payload(
                    "24091A0504",
                    "Member Four",
                    "Male",
                    "A5",
                    "member4@college.edu",
                    "9444444444",
                    "mem4",
                ),
            ],
        },
    )
    assert reg_resp.status_code == 201, reg_resp.text

    # Verify DB Student table rows were updated directly without creating duplicate records
    with SessionMaker() as db:
        assert db.query(Student).count() == 5
        by_reg = {s.registration_number: s for s in db.query(Student).all()}
        assert by_reg["24091A0501"].email == "member1@college.edu"
        assert by_reg["24091A0501"].mobile_number == "9111111111"
        assert by_reg["24091A0502"].email == "member2@college.edu"
        assert by_reg["24091A0502"].mobile_number == "9222222222"
        assert by_reg["24091A0503"].email == "member3@college.edu"
        assert by_reg["24091A0503"].mobile_number == "9333333333"
        assert by_reg["24091A0504"].email == "member4@college.edu"
        assert by_reg["24091A0504"].mobile_number == "9444444444"

    # Admin login -> Student Management API
    admin_token = _admin_login(client)
    stu_list_resp = client.get(
        "/api/admin/students",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert stu_list_resp.status_code == 200
    items = {s["registration_number"]: s for s in stu_list_resp.json()}
    assert len(items) == 5

    expected_contacts = {
        "24091A0501": ("member1@college.edu", "9111111111"),
        "24091A0502": ("member2@college.edu", "9222222222"),
        "24091A0503": ("member3@college.edu", "9333333333"),
        "24091A0504": ("member4@college.edu", "9444444444"),
    }
    for reg, (exp_email, exp_mobile) in expected_contacts.items():
        assert items[reg]["is_registered"] is True
        assert items[reg]["email"] == exp_email
        assert items[reg]["mobile_number"] == exp_mobile

    # Unregistered student displays None (rendered as '—' in UI)
    assert items["24091A0505"]["is_registered"] is False
    assert items["24091A0505"]["email"] is None
    assert items["24091A0505"]["mobile_number"] is None

    # Verify search by HTNO, section filter, status filter, and pagination still work
    search_resp = client.get(
        "/api/admin/students?search=24091A0503",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert search_resp.status_code == 200
    assert len(search_resp.json()) == 1
    assert search_resp.json()[0]["email"] == "member3@college.edu"

    sec_resp = client.get(
        "/api/admin/students?section=A4",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert sec_resp.status_code == 200
    assert len(sec_resp.json()) == 1
    assert sec_resp.json()[0]["registration_number"] == "24091A0503"

    unreg_resp = client.get(
        "/api/admin/students?status=unregistered",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert unreg_resp.status_code == 200
    assert [x["registration_number"] for x in unreg_resp.json()] == ["24091A0505"]

    paged_resp = client.get(
        "/api/admin/students?page=1&page_size=2",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert paged_resp.status_code == 200
    assert paged_resp.json()["total"] == 5
    assert len(paged_resp.json()["items"]) == 2

    # Verify grouped Excel format matching Team Number A-J layout
    from io import BytesIO
    from openpyxl import load_workbook

    rep = client.get(
        "/api/admin/reports/Four_Member_Teams.xlsx",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert rep.status_code == 200
    ws = load_workbook(BytesIO(rep.content)).active
    assert [ws.cell(row=1, column=c).value for c in range(1, 11)] == [
        "Team Number",
        "Student Name",
        "Registration Number",
        "Mobile Number",
        "Email ID",
        "Gender",
        "CGPA",
        "Section",
        "GitHub Link",
        "LinkedIn Link",
    ]
    assert ws.freeze_panes == "A2"
    assert ws.auto_filter.ref == "A1:J5"
    assert ws.cell(row=1, column=1).fill.start_color.rgb == "FF166534"
    assert ws.cell(row=2, column=1).fill.start_color.rgb == "FFF0FDF4"
    assert "A2:A5" in {str(r) for r in ws.merged_cells.ranges}
    assert ws.cell(row=2, column=1).value == "24CSE001"
    assert ws.cell(row=2, column=2).value == "Leader One (Leader)"
    assert ws.cell(row=3, column=2).value == "Member Two"
    assert ws.cell(row=2, column=7).number_format == "0.00"
    assert ws.cell(row=2, column=9).hyperlink.target == "https://github.com/mem1"


def test_phase6_server_start_stop_control_and_security(isolated_env):
    client, _ = isolated_env
    maintenance_msg = (
        "The Student Portal is currently unavailable. Please contact the administrator or try again later."
    )

    # 1. Public portal availability starts RUNNING
    pub_init = client.get("/api/portal/status")
    assert pub_init.status_code == 200
    assert pub_init.json() == {
        "portal_status": "RUNNING",
        "available": True,
        "message": None,
        "team_selection_status": "RUNNING",
        "faculty_selection_status": "RUNNING",
        "faculty_selection_available": True,
        "faculty_selection_message": None,
    }

    # 2. Unauthorized users & students cannot access or modify server control
    assert client.get("/api/admin/server/status").status_code == 401
    assert client.post("/api/admin/server/start").status_code == 401
    assert client.post("/api/admin/server/stop").status_code == 401

    student_token = _student_login(client, "24091A0501", "15-08-2006")
    for method, path in (
        ("GET", "/api/admin/server/status"),
        ("POST", "/api/admin/server/start"),
        ("POST", "/api/admin/server/stop"),
    ):
        resp = client.request(
            method, path, headers={"Authorization": f"Bearer {student_token}"}
        )
        assert resp.status_code == 403

    # 3. Admin views status and cannot start when already RUNNING
    admin_token = _admin_login(client)
    st_running = client.get(
        "/api/admin/server/status",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert st_running.status_code == 200
    st_data = st_running.json()
    assert st_data["status"] == "RUNNING"
    assert st_data["portal_status"] == "RUNNING"
    assert st_data["can_start"] is False
    assert st_data["can_stop"] is True

    dup_start = client.post(
        "/api/admin/server/start",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert dup_start.status_code == 409

    # 4. Admin stops the Student Portal -> STOPPED, persisted + audited
    stop_resp = client.post(
        "/api/admin/server/stop",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert stop_resp.status_code == 200
    assert stop_resp.json()["ok"] is True
    assert stop_resp.json()["status"] == "STOPPED"
    assert (
        stop_resp.json()["message"]
        == "Server stopped successfully. Student Portal access has been disabled."
    )

    # Prevent duplicate stop
    dup_stop = client.post(
        "/api/admin/server/stop",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert dup_stop.status_code == 409

    # 5. Public status & ALL Student Portal APIs are blocked with 503 maintenance message
    pub_stopped = client.get("/api/portal/status")
    assert pub_stopped.status_code == 200
    assert pub_stopped.json() == {
        "portal_status": "STOPPED",
        "available": False,
        "message": maintenance_msg,
        "team_selection_status": "STOPPED",
        "faculty_selection_status": "RUNNING",
        "faculty_selection_available": True,
        "faculty_selection_message": None,
    }

    blocked_login = client.post(
        "/api/auth/student/login",
        json={"registration_number": "24091A0501", "password": "15-08-2006"},
    )
    assert blocked_login.status_code == 503
    assert blocked_login.json()["detail"] == maintenance_msg

    for method, path, body in (
        ("GET", "/api/auth/me", None),
        ("GET", "/api/student/me", None),
        ("POST", "/api/teams/verify-member", {"registration_number": "24091A0502"}),
        (
            "POST",
            "/api/teams/submit",
            {
                "team_size": 2,
                "terms_accepted": True,
                "members": [
                    _member_payload(
                        "24091A0501",
                        "Leader One",
                        "Male",
                        "A1",
                        "a@college.edu",
                        "9876543210",
                        "aone",
                    ),
                    _member_payload(
                        "24091A0502",
                        "Member Two",
                        "Female",
                        "A2",
                        "b@college.edu",
                        "9876543211",
                        "btwo",
                    ),
                ],
            },
        ),
    ):
        r = client.request(
            method,
            path,
            headers={"Authorization": f"Bearer {student_token}"},
            json=body,
        )
        assert r.status_code == 503, (path, r.text)
        assert r.json()["detail"] == maintenance_msg

    # 6. Admin Portal remains 100% accessible while Student Portal is STOPPED
    admin_stats = client.get(
        "/api/admin/stats",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert admin_stats.status_code == 200
    assert admin_stats.json()["portal_status"] == "STOPPED"

    # 7. Simulate fresh backend client restart: status stays STOPPED in DB
    with TestClient(app) as restarted_client:
        assert restarted_client.get("/api/portal/status").json()["portal_status"] == "STOPPED"
        assert (
            restarted_client.post(
                "/api/auth/student/login",
                json={"registration_number": "24091A0501", "password": "15-08-2006"},
            ).status_code
            == 503
        )
        restarted_admin_token = _admin_login(restarted_client)
        restarted_status = restarted_client.get(
            "/api/admin/server/status",
            headers={"Authorization": f"Bearer {restarted_admin_token}"},
        )
        assert restarted_status.status_code == 200
        sr = restarted_status.json()
        assert sr["status"] == "STOPPED"
        assert sr["last_stopped_at"] is not None
        assert sr["updated_by"] == "admin"
        assert sr["audit_logs"][0]["action"] == "STOP"
        assert sr["audit_logs"][0]["admin_username"] == "admin"

        # 8. Admin starts server -> RUNNING, student login & team registration work again
        start_resp = restarted_client.post(
            "/api/admin/server/start",
            headers={"Authorization": f"Bearer {restarted_admin_token}"},
        )
        assert start_resp.status_code == 200
        assert start_resp.json()["ok"] is True
        assert start_resp.json()["status"] == "RUNNING"
        assert (
            start_resp.json()["message"]
            == "Server started successfully. Student Portal is now available."
        )

        # Student can log in & register a valid team
        ok_student_token = _student_login(restarted_client, "24091A0501", "15-08-2006")
        ok_team = restarted_client.post(
            "/api/teams/submit",
            headers={"Authorization": f"Bearer {ok_student_token}"},
            json={
                "team_size": 2,
                "terms_accepted": True,
                "terms_version": TERMS_VERSION,
                "confirmation_text": build_terms_confirmation_text(2),
                "members": [
                    _member_payload(
                        "24091A0501",
                        "Leader One",
                        "Male",
                        "A1",
                        "a@college.edu",
                        "9876543210",
                        "aone",
                    ),
                    _member_payload(
                        "24091A0502",
                        "Member Two",
                        "Female",
                        "A2",
                        "b@college.edu",
                        "9876543211",
                        "btwo",
                    ),
                ],
            },
        )
        assert ok_team.status_code == 201, ok_team.text
        final_status = restarted_client.get(
            "/api/admin/server/status",
            headers={"Authorization": f"Bearer {restarted_admin_token}"},
        ).json()
        assert final_status["status"] == "RUNNING"
        assert final_status["last_started_at"] is not None
        assert final_status["audit_logs"][0]["action"] == "START"


def test_phase7_regex_validation_and_excel_upload_checks(isolated_env):
    client, SessionLocal = isolated_env
    student_token = _student_login(client, "24091A0501", "15-08-2006")
    admin_token = _admin_login(client)

    # 1. Invalid HTNO in login / verify / team submission is rejected
    bad_login = client.post(
        "/api/auth/student/login",
        json={"registration_number": "ABC123", "password": "15-08-2006"},
    )
    assert bad_login.status_code == 422

    bad_verify = client.post(
        "/api/teams/verify-member",
        headers={"Authorization": f"Bearer {student_token}"},
        json={"registration_number": "INVALID_HTNO"},
    )
    assert bad_verify.status_code == 422

    # 2. Invalid email, mobile, CGPA, HTTP (non-HTTPS) GitHub/LinkedIn, invalid section rejected with zero DB partial writes
    invalid_team_cases = [
        ("invalid email", {"email": "not-an-email"}),
        ("invalid mobile", {"mobile_number": "1234567890"}),
        ("invalid cgpa > 10", {"cgpa": "10.50"}),
        ("invalid http github", {"github_url": "http://github.com/aone"}),
        ("github repo link", {"github_url": "https://github.com/aone/my-repo"}),
        ("invalid http linkedin", {"linkedin_url": "http://www.linkedin.com/in/aone"}),
        ("invalid linkedin path", {"linkedin_url": "https://www.linkedin.com/company/org"}),
        ("invalid section", {"section": "Z9"}),
        ("invalid name symbols", {"student_name": "Bad@Name123"}),
    ]
    for label, override in invalid_team_cases:
        leader = _member_payload(
            "24091A0501",
            "Leader One",
            "Male",
            "A1",
            "a@college.edu",
            "9876543210",
            "aone",
        )
        leader.update(override)
        resp = client.post(
            "/api/teams/submit",
            headers={"Authorization": f"Bearer {student_token}"},
            json={
                "team_size": 2,
                "terms_accepted": True,
                "terms_version": TERMS_VERSION,
                "confirmation_text": build_terms_confirmation_text(2),
                "members": [
                    leader,
                    _member_payload(
                        "24091A0502",
                        "Member Two",
                        "Female",
                        "A2",
                        "b@college.edu",
                        "9876543211",
                        "btwo",
                    ),
                ],
            },
        )
        assert resp.status_code == 422, f"Expected 422 for {label}, got {resp.status_code}: {resp.text}"

    # Verify zero partial team saves occurred
    with SessionLocal() as db:
        from app.models import Team, TeamMember
        assert db.query(Team).count() == 0
        assert db.query(TeamMember).count() == 0

    # 3. Admin Add Student enforces HTNO, Student Name, DOB calendar, Section, Mobile, Email, CGPA
    bad_admin_add = client.post(
        "/api/admin/students",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "registration_number": "BAD123",
            "name": "Valid Name",
            "date_of_birth": "15/08/2006",
            "gender": "Male",
            "section": "A1",
        },
    )
    assert bad_admin_add.status_code == 422

    bad_admin_name = client.post(
        "/api/admin/students",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "registration_number": "25095A0501",
            "name": "123Invalid",
            "date_of_birth": "15/08/2006",
            "gender": "Male",
            "section": "A1",
        },
    )
    assert bad_admin_name.status_code == 422

    good_admin_add = client.post(
        "/api/admin/students",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "registration_number": "25095A0501",
            "name": "M. Sai Kumar O'Connor",
            "date_of_birth": "15/08/2006",
            "gender": "Male",
            "section": "A3",
            "mobile_number": "9123456780",
            "email": "Saikumar@College.edu",
            "cgpa": "8.75",
        },
    )
    assert good_admin_add.status_code == 201, good_admin_add.text
    with SessionLocal() as db:
        from app.models import Student
        created_student = db.query(Student).filter(Student.registration_number == "25095A0501").one()
        assert created_student.email == "saikumar@college.edu"
        assert created_student.mobile_number == "9123456780"

    # 4. Excel / CSV upload row-wise validation rejects invalid rows and preserves valid rows
    csv_content = (
        "HTNO,Name,Gender,DoB,Section,Email,Mobile Number,CGPA\n"
        "24091A0598,Valid Upload Student,Female,12-03-2006,A4,validup@college.edu,9111222333,9.10\n"
        "BADHTNO,Bad Reg Student,Male,12-03-2006,A1,bad1@college.edu,9111222334,8.00\n"
        "24091A0599,Bad@Name!,Male,12-03-2006,A1,bad2@college.edu,9111222335,8.00\n"
        "24091A0597,Bad Email Student,Male,12-03-2006,A1,notanemail,9111222336,8.00\n"
        "24091A0596,Bad Mobile Student,Male,12-03-2006,A1,bad4@college.edu,1234567890,8.00\n"
        "24091A0595,Bad Section Student,Male,12-03-2006,Z1,bad5@college.edu,9111222337,8.00\n"
    ).encode("utf-8")
    upload_resp = client.post(
        "/api/admin/students/upload",
        headers={"Authorization": f"Bearer {admin_token}"},
        files={"file": ("students_check.csv", csv_content, "text/csv")},
    )
    assert upload_resp.status_code == 200, upload_resp.text
    up_data = upload_resp.json()
    assert up_data["total_rows"] == 6
    assert up_data["imported_count"] == 1
    assert up_data["invalid_count"] == 5
    assert len(up_data["errors"]) == 5


def test_phase8_rate_limit_caching_and_concurrent_registration(isolated_env, monkeypatch, tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    from sqlalchemy import event
    from app.cache import cache_clear
    from app.rate_limit import clear_memory_rate_limits

    client, _mem_session = isolated_env
    clear_memory_rate_limits()
    cache_clear()

    # Use in-memory rate-limit buckets for this test instead of the mocked Postgres no-op
    monkeypatch.setattr(rate_limit_mod.settings, "RATE_LIMIT_BACKEND", "memory")
    monkeypatch.setattr(rate_limit_mod.settings, "RATE_LIMIT_ENABLED", True)

    # 1. Per-account student login rate limit triggers 429 + Retry-After after 10 attempts,
    #    while another student from the same IP is NOT blocked (campus NAT compatibility)
    for _ in range(10):
        resp = client.post(
            "/api/auth/student/login",
            json={"registration_number": "24091A0501", "password": "01-01-2000"},
        )
        assert resp.status_code == 401
        assert "X-RateLimit-Limit" in resp.headers
        assert "X-Request-ID" in resp.headers

    blocked = client.post(
        "/api/auth/student/login",
        json={"registration_number": "24091A0501", "password": "15-08-2006"},
    )
    assert blocked.status_code == 429
    assert int(blocked.headers["Retry-After"]) >= 1

    # Another legitimate student on the same IP still succeeds!
    other_student = client.post(
        "/api/auth/student/login",
        json={"registration_number": "24091A0502", "password": "22-03-2006"},
    )
    assert other_student.status_code == 200
    token2 = other_student.json()["access_token"]

    # 2. Admin login IP rate limit triggers after 5 attempts, report download after 5
    clear_memory_rate_limits()
    admin_token = _admin_login(client)
    for _ in range(5):
        r_rep = client.get(
            "/api/admin/reports/Not_Registered_Students.xlsx",
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert r_rep.status_code == 200
    r_rep_429 = client.get(
        "/api/admin/reports/Not_Registered_Students.xlsx",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert r_rep_429.status_code == 429
    assert "Retry-After" in r_rep_429.headers

    # 3. Concurrent team registration race test on multi-connection WAL engine:
    #    2 leaders concurrently attempt to claim same member 24091A0504
    clear_memory_rate_limits()
    wal_db = tmp_path / "race_test.sqlite3"
    wal_engine = create_engine(
        f"sqlite:///{wal_db.as_posix()}",
        connect_args={"check_same_thread": False, "timeout": 15},
        future=True,
    )

    @event.listens_for(wal_engine, "connect")
    def _wal_pragma(conn, _rec):
        cur = conn.cursor()
        cur.execute("PRAGMA journal_mode=WAL")
        cur.execute("PRAGMA busy_timeout=15000")
        cur.close()

    Base.metadata.create_all(bind=wal_engine)
    WalSession = sessionmaker(bind=wal_engine, autocommit=False, autoflush=False, expire_on_commit=False)
    with WalSession() as db:
        ensure_seed_data(db)
        db.add_all([
            Student(
                registration_number="24091A0502",
                name="Member Two",
                date_of_birth=date(2006, 3, 22),
                password_hash=hash_secret("22-03-2006"),
                gender="Female",
                section="A2",
                group_name="A",
            ),
            Student(
                registration_number="24091A0503",
                name="Leader Two",
                date_of_birth=date(2006, 5, 10),
                password_hash=hash_secret("10-05-2006"),
                gender="Female",
                section="A4",
                group_name="B",
            ),
            Student(
                registration_number="24091A0504",
                name="Member Four",
                date_of_birth=date(2006, 7, 19),
                password_hash=hash_secret("19-07-2006"),
                gender="Male",
                section="A5",
                group_name="B",
            ),
        ])
        db.commit()

    def override_wal_db():
        db = WalSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_wal_db
    with TestClient(app) as wal_client:
        token2 = _student_login(wal_client, "24091A0502", "22-03-2006")
        token3 = _student_login(wal_client, "24091A0503", "10-05-2006")

        def submit_attempt(tok: str, leader_reg: str, leader_name: str, leader_gender: str, sec: str, email_a: str, mob_a: str, slug_a: str, partner_reg: str, partner_name: str, partner_gender: str, email_b: str, mob_b: str, slug_b: str):
            return wal_client.post(
                "/api/teams/submit",
                headers={"Authorization": f"Bearer {tok}"},
                json={
                    "team_size": 2,
                    "terms_accepted": True,
                    "terms_version": TERMS_VERSION,
                    "confirmation_text": build_terms_confirmation_text(2),
                    "members": [
                        _member_payload(leader_reg, leader_name, leader_gender, sec, email_a, mob_a, slug_a),
                        _member_payload(partner_reg, partner_name, partner_gender, "A5", email_b, mob_b, slug_b),
                    ],
                },
            )

        with ThreadPoolExecutor(max_workers=2) as pool:
            f1 = pool.submit(
                submit_attempt,
                token2, "24091A0502", "Member Two", "Female", "A2", "c1@college.edu", "9100000001", "cone",
                "24091A0504", "Member Four", "Male", "c2@college.edu", "9100000002", "ctwo",
            )
            f2 = pool.submit(
                submit_attempt,
                token3, "24091A0503", "Leader Two", "Female", "A4", "c3@college.edu", "9100000003", "cthree",
                "24091A0504", "Member Four", "Male", "c4@college.edu", "9100000004", "cfour",
            )
            r1 = f1.result()
            r2 = f2.result()

        statuses = sorted([r1.status_code, r2.status_code])
        assert statuses == [201, 409], (r1.status_code, r1.text, r2.status_code, r2.text)

        with WalSession() as db:
            assert db.query(Team).count() == 1
            assert db.query(TeamMember).count() == 2

        # 4. Cache invalidation: Admin stats reflect the newly created team immediately
        adm_wal = _admin_login(wal_client)
        stats = wal_client.get(
            "/api/admin/stats",
            headers={"Authorization": f"Bearer {adm_wal}"},
        ).json()
        assert stats["total_teams"] == 1
        assert stats["total_registered_students"] == 2
    wal_engine.dispose()


def test_any_gender_team_composition_allowed(isolated_env):
    client, SessionLocal = isolated_env

    # Seed an extra Female student so we have 2 Female and 3 Male unregistered students
    with SessionLocal() as db:
        db.add(
            Student(
                registration_number="24091A0506",
                name="Female Six",
                date_of_birth=date(2006, 4, 11),
                password_hash=hash_secret("11-04-2006"),
                gender="Female",
                section="A3",
                group_name="A",
            )
        )
        db.commit()

    # 1. All-Male team (24091A0501 Male + 24091A0504 Male) succeeds
    male_token = _student_login(client, "24091A0501", "15-08-2006")
    res_male = client.post(
        "/api/teams/submit",
        headers={"Authorization": f"Bearer {male_token}"},
        json={
            "team_size": 2,
            "terms_accepted": True,
            "terms_version": TERMS_VERSION,
            "confirmation_text": build_terms_confirmation_text(2),
            "members": [
                _member_payload("24091A0501", "Leader One", "Male", "A1", "m1@college.edu", "9800000001", "m1gh"),
                _member_payload("24091A0504", "Member Four", "Male", "A5", "m2@college.edu", "9800000002", "m2gh"),
            ],
        },
    )
    assert res_male.status_code == 201, res_male.text
    assert all(m["gender"] == "Male" for m in res_male.json()["members"])

    # 2. All-Female team (24091A0502 Female + 24091A0506 Female) succeeds
    female_token = _student_login(client, "24091A0502", "22-03-2006")
    res_female = client.post(
        "/api/teams/submit",
        headers={"Authorization": f"Bearer {female_token}"},
        json={
            "team_size": 2,
            "terms_accepted": True,
            "terms_version": TERMS_VERSION,
            "confirmation_text": build_terms_confirmation_text(2),
            "members": [
                _member_payload("24091A0502", "Member Two", "Female", "A2", "f1@college.edu", "9800000003", "f1gh"),
                _member_payload("24091A0506", "Female Six", "Female", "A3", "f2@college.edu", "9800000004", "f2gh"),
            ],
        },
    )
    assert res_female.status_code == 201, res_female.text
    assert all(m["gender"] == "Female" for m in res_female.json()["members"])

    # 3. Duplicate registration number (trying to reuse 24091A0504) is still rejected
    leader3_token = _student_login(client, "24091A0503", "10-05-2006")
    res_dup = client.post(
        "/api/teams/submit",
        headers={"Authorization": f"Bearer {leader3_token}"},
        json={
            "team_size": 2,
            "terms_accepted": True,
            "terms_version": TERMS_VERSION,
            "confirmation_text": build_terms_confirmation_text(2),
            "members": [
                _member_payload("24091A0503", "Leader Two", "Female", "A4", "f3@college.edu", "9800000005", "f3gh"),
                _member_payload("24091A0504", "Member Four", "Male", "A5", "mdup@college.edu", "9800000006", "mdupgh"),
            ],
        },
    )
    assert res_dup.status_code == 409, res_dup.text






