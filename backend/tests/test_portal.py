from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import os
import zipfile

from fastapi.testclient import TestClient
from openpyxl import load_workbook
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.config import get_settings
from app.database import Base, get_db
from app.main import app
from app.seed import ensure_seed_data
from app.services.validation import TERMS_VERSION, build_terms_confirmation_text

TEST_DB_URL = os.environ.get("TEST_DATABASE_URL")


@pytest.fixture(scope="module")
def db_engine():
    if not TEST_DB_URL:
        pytest.skip("TEST_DATABASE_URL must be set to run PostgreSQL integration tests (protects production DATABASE_URL).")
    engine = create_engine(TEST_DB_URL, future=True)
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield engine
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture()
def client(db_engine):
    TestingSessionLocal = sessionmaker(
        bind=db_engine, autocommit=False, autoflush=False, expire_on_commit=False
    )

    # Clean all rows between tests while preserving schema
    with db_engine.begin() as conn:
        conn.execute(
            text(
                "TRUNCATE TABLE terms_acceptance, team_members, teams, team_counters, students, admins RESTART IDENTITY CASCADE"
            )
        )

    with TestingSessionLocal() as db:
        ensure_seed_data(db)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def _admin_login(client: TestClient):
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


def _seed_sample_students(client: TestClient, admin_token: str):
    csv_content = (
        "registration_number,name,date_of_birth,gender,section\n"
        "24091A0501,Aarav Sharma,15-08-2006,Male,A1\n"
        "24091A0502,Diya Reddy,22-03-2006,Female,A2\n"
        "24091A0503,Rohan Verma,10-11-2005,Male,A3\n"
        "24091A0504,Ananya Iyer,05-01-2006,Female,A4\n"
        "24091A0505,Karthik Rao,19-07-2006,Male,A5\n"
    )
    resp = client.post(
        "/api/admin/students/upload",
        headers={"Authorization": f"Bearer {admin_token}"},
        files={"file": ("students.csv", csv_content.encode("utf-8"), "text/csv")},
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["imported_count"] == 5
    assert data["failed_count"] == 0


def _student_login(client: TestClient, reg_no: str, dob: str) -> str:
    login_resp = client.post(
        "/api/auth/student/login",
        json={"registration_number": reg_no, "password": dob},
    )
    assert login_resp.status_code == 200, login_resp.text
    body = login_resp.json()
    assert "must_change_password" not in body["user"]
    token = body["access_token"]

    # Student can immediately access portal dashboard without password setup
    me_resp = client.get(
        "/api/student/me", headers={"Authorization": f"Bearer {token}"}
    )
    assert me_resp.status_code == 200

    # Removed private password endpoint must not exist
    removed_pwd_resp = client.post(
        "/api/auth/student/set-password",
        headers={"Authorization": f"Bearer {token}"},
        json={"new_password": "NewPassword123", "confirm_password": "NewPassword123"},
    )
    assert removed_pwd_resp.status_code == 404
    return token


def test_end_to_end_registration_validation_locking_and_excel(client: TestClient):
    admin_token = _admin_login(client)
    _seed_sample_students(client, admin_token)

    # Unknown student or wrong DOB cannot log in
    bad_login = client.post(
        "/api/auth/student/login",
        json={"registration_number": "99999A9999", "password": "15-08-2006"},
    )
    assert bad_login.status_code == 401

    wrong_dob = client.post(
        "/api/auth/student/login",
        json={"registration_number": "24091A0501", "password": "01-01-2000"},
    )
    assert wrong_dob.status_code == 401

    # Student can also log in using DD/MM/YYYY format; invalid/future DOBs rejected
    slash_login = client.post(
        "/api/auth/student/login",
        json={"registration_number": "24091A0501", "password": "15/08/2006"},
    )
    assert slash_login.status_code == 200
    invalid_cal_login = client.post(
        "/api/auth/student/login",
        json={"registration_number": "24091A0501", "password": "31/02/2005"},
    )
    assert invalid_cal_login.status_code == 401
    future_dob_login = client.post(
        "/api/auth/student/login",
        json={"registration_number": "24091A0501", "password": "01/01/2099"},
    )
    assert future_dob_login.status_code == 401

    leader_token = _student_login(client, "24091A0501", "15-08-2006")

    # Student cannot access admin routes
    forbidden_admin = client.get(
        "/api/admin/stats", headers={"Authorization": f"Bearer {leader_token}"}
    )
    assert forbidden_admin.status_code == 403

    # Unknown student registration number lookup fails safely with exact message
    bad_verify = client.post(
        "/api/teams/verify-member",
        headers={"Authorization": f"Bearer {leader_token}"},
        json={"registration_number": "99999A9999"},
    )
    assert bad_verify.status_code == 200
    assert bad_verify.json()["valid"] is False
    assert (
        bad_verify.json()["message"]
        == "Student registration number not found. Please enter a valid III CSE student registration number."
    )

    # Automatic student lookup by registration number returns authoritative DB Name & Gender
    auto_lookup = client.post(
        "/api/teams/verify-member",
        headers={"Authorization": f"Bearer {leader_token}"},
        json={"registration_number": "24091A0502"},
    )
    assert auto_lookup.status_code == 200
    assert auto_lookup.json()["valid"] is True
    assert auto_lookup.json()["student_name"] == "Diya Reddy"
    assert auto_lookup.json()["preloaded_gender"] == "Female"

    # Reject same-gender team (2 Males), even if client spoofs gender field!
    spoofed_gender_submit = client.post(
        "/api/teams/submit",
        headers={"Authorization": f"Bearer {leader_token}"},
        json={
            "team_size": 2,
            "terms_accepted": True,
            "members": [
                {
                    "student_name": "Fake Leader",
                    "registration_number": "24091A0501",
                    "gender": "Male",
                    "mobile_number": "9876543210",
                    "email": "aarav@college.edu",
                    "cgpa": 8.8,
                    "section": "A1",
                    "github_url": "https://github.com/aaravsharma",
                    "linkedin_url": "https://www.linkedin.com/in/aarav-sharma",
                },
                {
                    "student_name": "Spoofed Name",
                    "registration_number": "24091A0503",
                    "gender": "Female",
                    "mobile_number": "9876543212",
                    "email": "rohan@college.edu",
                    "cgpa": 8.2,
                    "section": "A3",
                    "github_url": "https://github.com/rohanverma",
                    "linkedin_url": "https://www.linkedin.com/in/rohan-verma",
                },
            ],
        },
    )
    assert spoofed_gender_submit.status_code == 422

    # Reject invalid Indian mobile, GitHub repo URL, and non-profile LinkedIn URL
    invalid_contact_submit = client.post(
        "/api/teams/submit",
        headers={"Authorization": f"Bearer {leader_token}"},
        json={
            "team_size": 2,
            "terms_accepted": True,
            "members": [
                {
                    "registration_number": "24091A0501",
                    "mobile_number": "1234567890",
                    "email": "aarav@college.edu",
                    "cgpa": 8.8,
                    "section": "A1",
                    "github_url": "https://github.com/aaravsharma/my-repo",
                    "linkedin_url": "https://www.linkedin.com/company/college",
                },
                {
                    "registration_number": "24091A0502",
                    "mobile_number": "9876543211",
                    "email": "diya@college.edu",
                    "cgpa": 9.0,
                    "section": "A2",
                    "github_url": "https://github.com/diyareddy",
                    "linkedin_url": "https://www.linkedin.com/in/diya-reddy",
                },
            ],
        },
    )
    assert invalid_contact_submit.status_code == 422

    # Reject direct API submission without accepting Terms & Conditions (bypass attempt)
    missing_terms_submit = client.post(
        "/api/teams/submit",
        headers={"Authorization": f"Bearer {leader_token}"},
        json={
            "team_size": 2,
            "terms_accepted": False,
            "members": [
                {
                    "student_name": "Aarav Sharma",
                    "registration_number": "24091A0501",
                    "gender": "Male",
                    "mobile_number": "9876543210",
                    "email": "aarav@college.edu",
                    "cgpa": 8.8,
                    "section": "A1",
                    "github_url": "https://github.com/aaravsharma",
                    "linkedin_url": "https://www.linkedin.com/in/aarav-sharma",
                },
                {
                    "student_name": "Diya Reddy",
                    "registration_number": "24091A0502",
                    "gender": "Female",
                    "mobile_number": "9876543211",
                    "email": "diya@college.edu",
                    "cgpa": 9.0,
                    "section": "A2",
                    "github_url": "https://github.com/diyareddy",
                    "linkedin_url": "https://www.linkedin.com/in/diya-reddy",
                },
            ],
        },
    )
    assert missing_terms_submit.status_code == 422

    # Reject outdated or wrong-team-size terms acceptance reuse
    mismatched_terms_submit = client.post(
        "/api/teams/submit",
        headers={"Authorization": f"Bearer {leader_token}"},
        json={
            "team_size": 2,
            "terms_accepted": True,
            "terms_version": TERMS_VERSION,
            "confirmation_text": build_terms_confirmation_text(3),
            "members": [
                {
                    "registration_number": "24091A0501",
                    "mobile_number": "9876543210",
                    "email": "aarav@college.edu",
                    "cgpa": 8.8,
                    "section": "A1",
                    "github_url": "https://github.com/aaravsharma",
                    "linkedin_url": "https://www.linkedin.com/in/aarav-sharma",
                },
                {
                    "registration_number": "24091A0502",
                    "mobile_number": "9876543211",
                    "email": "diya@college.edu",
                    "cgpa": 9.0,
                    "section": "A2",
                    "github_url": "https://github.com/diyareddy",
                    "linkedin_url": "https://www.linkedin.com/in/diya-reddy",
                },
            ],
        },
    )
    assert mismatched_terms_submit.status_code == 422

    # Reject invalid team size (1 member)
    invalid_size_submit = client.post(
        "/api/teams/submit",
        headers={"Authorization": f"Bearer {leader_token}"},
        json={
            "team_size": 1,
            "terms_accepted": True,
            "members": [
                {
                    "student_name": "Aarav Sharma",
                    "registration_number": "24091A0501",
                    "gender": "Male",
                    "mobile_number": "9876543210",
                    "email": "aarav@college.edu",
                    "cgpa": 8.8,
                    "section": "A1",
                    "github_url": "https://github.com/aaravsharma",
                    "linkedin_url": "https://www.linkedin.com/in/aarav-sharma",
                }
            ],
        },
    )
    assert invalid_size_submit.status_code == 422

    # Group Flexibility: Group A leader can verify a Group B teammate
    cross_group_verify = client.post(
        "/api/teams/verify-member",
        headers={"Authorization": f"Bearer {leader_token}"},
        json={
            "registration_number": "24091A0504",
            "student_name": "Ananya Iyer",
            "expected_group": "Group A",
        },
    )
    assert cross_group_verify.status_code == 200
    assert cross_group_verify.json()["valid"] is True

    # Valid Group A 2-member team submission gets 24CSE001
    valid_group_a = client.post(
        "/api/teams/submit",
        headers={"Authorization": f"Bearer {leader_token}"},
        json={
            "team_size": 2,
            "terms_accepted": True,
            "members": [
                {
                    "student_name": "Aarav Sharma",
                    "registration_number": "24091A0501",
                    "gender": "Male",
                    "mobile_number": "9876543210",
                    "email": "aarav@college.edu",
                    "cgpa": 8.8,
                    "section": "A1",
                    "github_url": "https://github.com/aaravsharma",
                    "linkedin_url": "https://www.linkedin.com/in/aarav-sharma",
                },
                {
                    "student_name": "Diya Reddy",
                    "registration_number": "24091A0502",
                    "gender": "Female",
                    "mobile_number": "9876543211",
                    "email": "diya@college.edu",
                    "cgpa": 9.3,
                    "section": "A2",
                    "github_url": "https://github.com/diyareddy",
                    "linkedin_url": "https://www.linkedin.com/in/diya-reddy",
                },
            ],
        },
    )
    assert valid_group_a.status_code == 201, valid_group_a.text
    team_a = valid_group_a.json()
    assert team_a["team_number"] == "24CSE001"
    assert team_a["group_name"] == "Group A"
    assert team_a["is_locked"] is True

    # Leader cannot re-submit or modify
    resubmit = client.post(
        "/api/teams/submit",
        headers={"Authorization": f"Bearer {leader_token}"},
        json={
            "team_size": 2,
            "terms_accepted": True,
            "members": team_a["members"],
        },
    )
    assert resubmit.status_code == 409

    # Second team submission sequentially gets 24CSE002
    leader_b_token = _student_login(client, "24091A0504", "05-01-2006")
    valid_group_b = client.post(
        "/api/teams/submit",
        headers={"Authorization": f"Bearer {leader_b_token}"},
        json={
            "team_size": 2,
            "terms_accepted": True,
            "members": [
                {
                    "student_name": "Ananya Iyer",
                    "registration_number": "24091A0504",
                    "gender": "Female",
                    "mobile_number": "9876543213",
                    "email": "ananya@college.edu",
                    "cgpa": 9.1,
                    "section": "A4",
                    "github_url": "https://github.com/ananyaiyer",
                    "linkedin_url": "https://www.linkedin.com/in/ananya-iyer",
                },
                {
                    "student_name": "Karthik Rao",
                    "registration_number": "24091A0505",
                    "gender": "Male",
                    "mobile_number": "9876543214",
                    "email": "karthik@college.edu",
                    "cgpa": 8.4,
                    "section": "A5",
                    "github_url": "https://github.com/karthikrao",
                    "linkedin_url": "https://www.linkedin.com/in/karthik-rao",
                },
            ],
        },
    )
    assert valid_group_b.status_code == 201, valid_group_b.text
    assert valid_group_b.json()["team_number"] == "24CSE002"

    # Admin stats check
    stats_resp = client.get(
        "/api/admin/stats", headers={"Authorization": f"Bearer {admin_token}"}
    )
    assert stats_resp.status_code == 200
    stats = stats_resp.json()
    assert stats["total_students"] == 5
    assert stats["total_teams"] == 2
    assert "group_a_teams" not in stats
    assert "group_b_teams" not in stats
    assert "section_breakdown" not in stats
    assert stats["two_member_teams"] == 2
    assert stats["total_registered_students"] == 4
    assert stats["students_not_registered"] == 1

    # Student search verification by registration number
    reg_search = client.get(
        "/api/admin/students?search=24091A0501",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert reg_search.status_code == 200
    assert len(reg_search.json()) == 1
    assert reg_search.json()[0]["registration_number"] == "24091A0501"
    assert "batch_number" not in reg_search.json()[0]

    # Server management RBAC & status check (credentials never leaked)
    student_srv = client.get(
        "/api/admin/server/status",
        headers={"Authorization": f"Bearer {leader_token}"},
    )
    assert student_srv.status_code == 403
    admin_srv = client.get(
        "/api/admin/server/status",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert admin_srv.status_code == 200
    srv_json = admin_srv.json()
    assert "RAILWAY_API_TOKEN" not in str(srv_json.get("active_deployment_id") or "")

    # Verify all 7 separate Excel exports + ZIP archive
    reg_xlsx = client.get(
        "/api/admin/reports/Registered_Students.xlsx",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert reg_xlsx.status_code == 200
    ws_reg = load_workbook(BytesIO(reg_xlsx.content)).active
    assert [ws_reg.cell(row=1, column=c).value for c in range(1, 11)] == [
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
    assert ws_reg.max_row == 5  # 1 header + 4 registered students
    assert "A2:A3" in {str(r) for r in ws_reg.merged_cells.ranges}
    assert str(ws_reg.cell(row=2, column=2).value).endswith(" (Leader)")

    unreg_resp = client.get(
        "/api/admin/reports/Not_Registered_Students.xlsx",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert unreg_resp.status_code == 200
    wb_u = load_workbook(BytesIO(unreg_resp.content))
    assert wb_u.sheetnames == ["Not_Registered_Students"]
    ws_u = wb_u.active
    assert [ws_u.cell(row=1, column=c).value for c in range(1, 8)] == [
        "S.No",
        "Registration Number",
        "Student Name",
        "Gender",
        "Section",
        "CGPA",
        "Registration Status",
    ]
    assert ws_u.max_row == 2
    assert ws_u.cell(row=2, column=2).value == "24091A0503"

    two_resp = client.get(
        "/api/admin/reports/Two_Member_Teams.xlsx",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert two_resp.status_code == 200
    ws_2 = load_workbook(BytesIO(two_resp.content)).active
    assert ws_2.max_row == 5  # 1 header + 4 member rows across 2 teams of size 2
    assert "A2:A3" in {str(r) for r in ws_2.merged_cells.ranges}

    complete_stu = client.get(
        "/api/admin/reports/Complete_Student_Database.xlsx",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert complete_stu.status_code == 200
    ws_cs = load_workbook(BytesIO(complete_stu.content)).active
    assert ws_cs.max_row == 6  # 1 header + 5 students

    complete_tm = client.get(
        "/api/admin/reports/Complete_Team_Details.xlsx",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert complete_tm.status_code == 200
    ws_ct = load_workbook(BytesIO(complete_tm.content)).active
    assert ws_ct.max_row == 5  # 1 header + 4 member rows across 2 teams

    # Old group report endpoints must no longer exist
    old_group_resp = client.get(
        "/api/admin/reports/Group_A_2_Members.xlsx",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert old_group_resp.status_code == 404

    # ZIP download contains all 7 Excel files
    zip_resp = client.get(
        "/api/admin/reports/all/zip",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert zip_resp.status_code == 200
    with zipfile.ZipFile(BytesIO(zip_resp.content), "r") as zf:
        names = set(zf.namelist())
        assert names == {
            "Registered_Students.xlsx",
            "Not_Registered_Students.xlsx",
            "Two_Member_Teams.xlsx",
            "Three_Member_Teams.xlsx",
            "Four_Member_Teams.xlsx",
            "Complete_Student_Database.xlsx",
            "Complete_Team_Details.xlsx",
        }


def test_concurrent_submissions_and_filters(client: TestClient, db_engine):
    admin_token = _admin_login(client)
    csv_content = (
        "registration_number,name,date_of_birth,gender,section\n"
        "24091A0601,Student One,01-01-2006,Male,A1\n"
        "24091A0602,Student Two,02-01-2006,Female,A1\n"
        "24091A0603,Student Three,03-01-2006,Male,A2\n"
        "24091A0604,Student Four,04-01-2006,Female,A2\n"
        "24091A0605,Student Five,05-01-2006,Male,A3\n"
    )
    upload_resp = client.post(
        "/api/admin/students/upload",
        headers={"Authorization": f"Bearer {admin_token}"},
        files={"file": ("batch.csv", csv_content.encode("utf-8"), "text/csv")},
    )
    assert upload_resp.status_code == 200
    assert upload_resp.json()["imported_count"] == 5

    # Also test individual student add
    add_resp = client.post(
        "/api/admin/students",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "registration_number": "24091A0606",
            "name": "Student Six",
            "date_of_birth": "06-01-2006",
            "gender": "Female",
            "section": "A3",
        },
    )
    assert add_resp.status_code == 201

    tok1 = _student_login(client, "24091A0601", "01-01-2006")
    tok3 = _student_login(client, "24091A0603", "03-01-2006")
    tok5 = _student_login(client, "24091A0605", "05-01-2006")

    # Concurrent independent submissions -> must produce 24CSE001 & 24CSE002 with no duplicates
    payload1 = {
        "team_size": 2,
        "terms_accepted": True,
        "members": [
            {
                "student_name": "Student One",
                "registration_number": "24091A0601",
                "gender": "Male",
                "mobile_number": "9876500001",
                "email": "one@college.edu",
                "cgpa": 8.5,
                "section": "A1",
                "github_url": "https://github.com/studentone",
                "linkedin_url": "https://www.linkedin.com/in/student-one",
            },
            {
                "student_name": "Student Two",
                "registration_number": "24091A0602",
                "gender": "Female",
                "mobile_number": "9876500002",
                "email": "two@college.edu",
                "cgpa": 8.9,
                "section": "A1",
                "github_url": "https://github.com/studenttwo",
                "linkedin_url": "https://www.linkedin.com/in/student-two",
            },
        ],
    }
    payload2 = {
        "team_size": 2,
        "terms_accepted": True,
        "members": [
            {
                "student_name": "Student Three",
                "registration_number": "24091A0603",
                "gender": "Male",
                "mobile_number": "9876500003",
                "email": "three@college.edu",
                "cgpa": 8.1,
                "section": "A2",
                "github_url": "https://github.com/studentthree",
                "linkedin_url": "https://www.linkedin.com/in/student-three",
            },
            {
                "student_name": "Student Four",
                "registration_number": "24091A0604",
                "gender": "Female",
                "mobile_number": "9876500004",
                "email": "four@college.edu",
                "cgpa": 9.0,
                "section": "A2",
                "github_url": "https://github.com/studentfour",
                "linkedin_url": "https://www.linkedin.com/in/student-four",
            },
        ],
    }

    def post_team(tok, body):
        return client.post(
            "/api/teams/submit",
            headers={"Authorization": f"Bearer {tok}"},
            json=body,
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(post_team, tok1, payload1)
        f2 = pool.submit(post_team, tok3, payload2)
        r1 = f1.result()
        r2 = f2.result()

    assert r1.status_code == 201, r1.text
    assert r2.status_code == 201, r2.text
    assert {r1.json()["team_number"], r2.json()["team_number"]} == {"24CSE001", "24CSE002"}

    # Attempting to use an already-registered student (24091A0606 vs 24091A0602) fails with 409
    conflict_resp = post_team(
        tok5,
        {
            "team_size": 2,
            "terms_accepted": True,
            "members": [
                {
                    "student_name": "Student Five",
                    "registration_number": "24091A0605",
                    "gender": "Male",
                    "mobile_number": "9876500005",
                    "email": "five@college.edu",
                    "cgpa": 8.0,
                    "section": "A3",
                    "github_url": "https://github.com/studentfive",
                    "linkedin_url": "https://www.linkedin.com/in/student-five",
                },
                {
                    "student_name": "Student Two",
                    "registration_number": "24091A0602",
                    "gender": "Female",
                    "mobile_number": "9876500002",
                    "email": "two@college.edu",
                    "cgpa": 8.9,
                    "section": "A1",
                    "github_url": "https://github.com/studenttwo",
                    "linkedin_url": "https://www.linkedin.com/in/student-two",
                },
            ],
        },
    )
    assert conflict_resp.status_code == 409

    # Valid submission with Student Six must get 24CSE003 (failed 409 did NOT consume 24CSE003!)
    ok_resp = post_team(
        tok5,
        {
            "team_size": 2,
            "terms_accepted": True,
            "members": [
                {
                    "student_name": "Student Five",
                    "registration_number": "24091A0605",
                    "gender": "Male",
                    "mobile_number": "9876500005",
                    "email": "five@college.edu",
                    "cgpa": 8.0,
                    "section": "A3",
                    "github_url": "https://github.com/studentfive",
                    "linkedin_url": "https://www.linkedin.com/in/student-five",
                },
                {
                    "student_name": "Student Six",
                    "registration_number": "24091A0606",
                    "gender": "Female",
                    "mobile_number": "9876500006",
                    "email": "six@college.edu",
                    "cgpa": 9.2,
                    "section": "A3",
                    "github_url": "https://github.com/studentsix",
                    "linkedin_url": "https://www.linkedin.com/in/student-six",
                },
            ],
        },
    )
    assert ok_resp.status_code == 201, ok_resp.text
    assert ok_resp.json()["team_number"] == "24CSE003"

    # Admin filters by section A2
    filtered = client.get(
        "/api/admin/teams?group_name=Group+A&team_size=2&section=A2",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert filtered.status_code == 200
    filtered_teams = filtered.json()
    assert len(filtered_teams) == 1
    assert any(m["registration_number"] == "24091A0603" for m in filtered_teams[0]["members"])


def test_nominal_roll_excel_color_group_import_and_idempotency(client: TestClient):
    from openpyxl import Workbook
    from openpyxl.styles import PatternFill
    from openpyxl.styles.colors import Color

    admin_token = _admin_login(client)

    # Build a nominal roll workbook matching the official layout:
    # Row 1 banner, Row 2 headers (S.No, HTNO, Name, Gender, DoB), Green (theme 9) vs Orange (theme 7)
    wb = Workbook()
    ws = wb.active
    ws.append(["RGMCET - Automation"])
    ws.append(["S.No", "HTNO", "Name", "Gender", "DoB"])

    green_fill = PatternFill(
        fill_type="solid", start_color=Color(rgb="FFA9D18E")
    )
    orange_fill = PatternFill(
        fill_type="solid", start_color=Color(rgb="FFFFE699")
    )

    rows_data = [
        (1, "24091A0501", "SHAIK ABDUL MOEES", "Male", "18-08-2007", green_fill),
        (2, "24091A0512", "BONTHA AKHILA", "Female", "27-01-2006", green_fill),
        (3, "24091A05DC", "BETHI NAGA SINDHURA", "Female", "15-07-2006", orange_fill),
        (4, "24091A05DF", "BHATTU NAGA VENKATESH RAJU", "Male", "14-10-2006", orange_fill),
    ]
    for idx, (sno, htno, name, gender, dob, fill) in enumerate(rows_data, start=3):
        ws.append([sno, htno, name, gender, dob])
        for col in range(1, 6):
            ws.cell(idx, col).fill = fill

    buf = BytesIO()
    wb.save(buf)
    xlsx_bytes = buf.getvalue()

    # First import via admin-only endpoint
    resp1 = client.post(
        "/api/admin/students/import-excel",
        headers={"Authorization": f"Bearer {admin_token}"},
        files={
            "file": (
                "nominal.xlsx",
                xlsx_bytes,
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert resp1.status_code == 200, resp1.text
    s1 = resp1.json()
    assert s1["total_rows"] == 4
    assert s1["imported_count"] == 4
    assert s1["updated_count"] == 0
    assert s1["skipped_count"] == 0
    assert s1["failed_count"] == 0
    assert s1["group_a_count"] == 2
    assert s1["group_b_count"] == 2

    # Check students list: sections remain unassigned, group_name is 'A' / 'B', no DOB/password_hash leak
    students_resp = client.get(
        "/api/admin/students?group_name=A",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert students_resp.status_code == 200
    group_a_students = students_resp.json()
    assert len(group_a_students) == 2
    assert all(st["group_name"] == "A" and st["section"] is None for st in group_a_students)

    # Student 24091A0501 logs in directly with DOB (DD-MM-YYYY) and verifies group rule
    leader_tok = _student_login(client, "24091A0501", "18-08-2007")
    me_resp = client.get(
        "/api/student/me", headers={"Authorization": f"Bearer {leader_tok}"}
    )
    assert me_resp.status_code == 200
    me_data = me_resp.json()
    assert me_data["group_name"] == "Group A"
    assert me_data["section"] is None
    assert "date_of_birth" not in me_data
    assert "password_hash" not in me_data

    # Group A student cannot pick Section A4 (Group B) even though section is unassigned
    wrong_section_resp = client.post(
        "/api/teams/submit",
        headers={"Authorization": f"Bearer {leader_tok}"},
        json={
            "team_size": 2,
            "terms_accepted": True,
            "members": [
                {
                    "student_name": "SHAIK ABDUL MOEES",
                    "registration_number": "24091A0501",
                    "gender": "Male",
                    "mobile_number": "9876543210",
                    "email": "moees@college.edu",
                    "cgpa": 8.5,
                    "section": "A4",
                    "github_url": "https://github.com/moees",
                    "linkedin_url": "https://www.linkedin.com/in/moees",
                },
                {
                    "student_name": "BONTHA AKHILA",
                    "registration_number": "24091A0512",
                    "gender": "Female",
                    "mobile_number": "9876543211",
                    "email": "akhila@college.edu",
                    "cgpa": 9.0,
                    "section": "A4",
                    "github_url": "https://github.com/akhila",
                    "linkedin_url": "https://www.linkedin.com/in/akhila",
                },
            ],
        },
    )
    assert wrong_section_resp.status_code == 400

    # Valid Group A submission works when picking Group A section (A1)
    valid_resp = client.post(
        "/api/teams/submit",
        headers={"Authorization": f"Bearer {leader_tok}"},
        json={
            "team_size": 2,
            "terms_accepted": True,
            "members": [
                {
                    "student_name": "SHAIK ABDUL MOEES",
                    "registration_number": "24091A0501",
                    "gender": "Male",
                    "mobile_number": "9876543210",
                    "email": "moees@college.edu",
                    "cgpa": 8.5,
                    "section": "A1",
                    "github_url": "https://github.com/moees",
                    "linkedin_url": "https://www.linkedin.com/in/moees",
                },
                {
                    "student_name": "BONTHA AKHILA",
                    "registration_number": "24091A0512",
                    "gender": "Female",
                    "mobile_number": "9876543211",
                    "email": "akhila@college.edu",
                    "cgpa": 9.0,
                    "section": "A2",
                    "github_url": "https://github.com/akhila",
                    "linkedin_url": "https://www.linkedin.com/in/akhila",
                },
            ],
        },
    )
    assert valid_resp.status_code == 201, valid_resp.text
    assert valid_resp.json()["team_number"] == "24CSE001"

    # Re-running the exact same import is idempotent and preserves private password & team registration
    resp2 = client.post(
        "/api/admin/students/import-excel",
        headers={"Authorization": f"Bearer {admin_token}"},
        files={
            "file": (
                "nominal.xlsx",
                xlsx_bytes,
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert resp2.status_code == 200
    s2 = resp2.json()
    assert s2["imported_count"] == 0
    assert s2["updated_count"] == 0
    assert s2["skipped_count"] == 4
    assert s2["failed_count"] == 0

    # Student 24091A0501 can STILL log in with DOB & still owns 24CSE001
    relogin = client.post(
        "/api/auth/student/login",
        json={"registration_number": "24091A0501", "password": "18-08-2007"},
    )
    assert relogin.status_code == 200
    assert relogin.json()["user"]["has_submitted_team"] is True


