"""Integration tests for automatic backend/data/ Excel refresh and read-only auto-CGPA."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from io import BytesIO
import time

from fastapi.testclient import TestClient
from openpyxl import Workbook
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import get_settings
from app.database import Base, get_db
from app.main import app
from app.models import Student, StudentImportLog
import app.rate_limit as rate_limit_mod
from app.security import hash_secret
from app.seed import ensure_seed_data


def _make_excel_bytes(rows: list[list[object]], *, sheet_name: str = "Sheet1") -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = sheet_name
    ws.append(["RGMCET - Automation"])
    ws.append(["S.No", "Reg.No", "Name", "Gender", "DoB", "Section", "CGPA"])
    for idx, row in enumerate(rows, start=1):
        ws.append([idx, *row])
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


@pytest.fixture()
def isolated_env(monkeypatch, tmp_path):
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

    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(get_settings(), "STUDENT_DATA_DIR", str(data_dir))
    import app.services.student_import_service as import_svc

    monkeypatch.setattr(import_svc.settings, "STUDENT_DATA_DIR", str(data_dir))

    rate_limit_mod.clear_memory_rate_limits()
    monkeypatch.setattr(
        rate_limit_mod,
        "_consume_postgres",
        lambda key, max_requests, window_seconds: (True, max_requests, window_seconds),
    )
    monkeypatch.setattr(rate_limit_mod.settings, "RATE_LIMIT_ENABLED", False)

    with TestingSessionLocal() as db:
        ensure_seed_data(db)
        db.add_all(
            [
                Student(
                    registration_number="24091A0501",
                    name="ORIGINAL LEADER ONE",
                    date_of_birth=date(2007, 8, 18),
                    password_hash=hash_secret("18-08-2007"),
                    gender="Male",
                    section="A1",
                    group_name="A",
                    branch="CSE",
                    year="III Year",
                    cgpa=Decimal("7.1200"),
                ),
                Student(
                    registration_number="24091A0502",
                    name="ORIGINAL MEMBER TWO",
                    date_of_birth=date(2006, 5, 28),
                    password_hash=hash_secret("28-05-2006"),
                    gender="Female",
                    section="A2",
                    group_name="A",
                    branch="CSE",
                    year="III Year",
                    cgpa=Decimal("8.2500"),
                ),
                Student(
                    registration_number="24091A0503",
                    name="EXISTING REGISTERED LEADER",
                    date_of_birth=date(2006, 6, 25),
                    password_hash=hash_secret("25-06-2006"),
                    gender="Male",
                    section="A3",
                    group_name="A",
                    branch="CSE",
                    year="III Year",
                    cgpa=Decimal("7.5000"),
                ),
                Student(
                    registration_number="24091A0504",
                    name="EXISTING REGISTERED FEMALE",
                    date_of_birth=date(2005, 10, 17),
                    password_hash=hash_secret("17-10-2005"),
                    gender="Female",
                    section="A4",
                    group_name="B",
                    branch="CSE",
                    year="III Year",
                    cgpa=Decimal("8.0000"),
                ),
            ]
        )
        db.commit()

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app)
    yield client, TestingSessionLocal, data_dir
    app.dependency_overrides.clear()


def _admin_login(client: TestClient) -> str:
    s = get_settings()
    res = client.post(
        "/api/auth/admin/login",
        json={"username": s.DEFAULT_ADMIN_USERNAME, "password": s.DEFAULT_ADMIN_PASSWORD},
    )
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


def _student_login(client: TestClient, reg_no: str, dob: str) -> str:
    res = client.post(
        "/api/auth/student/login",
        json={"registration_number": reg_no, "password": dob},
    )
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


def test_data_dir_preview_confirm_and_auto_cgpa_flow(isolated_env):
    client, TestingSessionLocal, data_dir = isolated_env
    admin_token = _admin_login(client)
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    # Register Team 1 before refresh to verify existing team registrations stay intact
    tok_existing = _student_login(client, "24091A0503", "25/06/2006")
    submit_existing = client.post(
        "/api/teams/submit",
        headers={"Authorization": f"Bearer {tok_existing}"},
        json={
            "team_size": 2,
            "terms_accepted": True,
            "members": [
                {
                    "student_name": "EXISTING REGISTERED LEADER",
                    "registration_number": "24091A0503",
                    "gender": "Male",
                    "mobile_number": "9876500003",
                    "email": "reg3@college.edu",
                    "cgpa": 7.5,
                    "section": "A3",
                    "github_url": "https://github.com/regstudent3",
                    "linkedin_url": "https://www.linkedin.com/in/regstudent3",
                },
                {
                    "student_name": "EXISTING REGISTERED FEMALE",
                    "registration_number": "24091A0504",
                    "gender": "Female",
                    "mobile_number": "9876500004",
                    "email": "reg4@college.edu",
                    "cgpa": 8.0,
                    "section": "A4",
                    "github_url": "https://github.com/regstudent4",
                    "linkedin_url": "https://www.linkedin.com/in/regstudent4",
                },
            ],
        },
    )
    assert submit_existing.status_code == 201, submit_existing.text
    original_team_number = submit_existing.json()["team_number"]

    # Place initial Excel inside configured data_dir with:
    # - Updated name & 4-decimal CGPA for 24091A0501
    # - Blank CGPA for 24091A0502 (must preserve 8.2500 & flag manual verification!)
    # - New student 24091A0505 with missing CGPA ("Not Available")
    # - New student 24091A0506 with 4-decimal CGPA 6.358
    # - Duplicate row 24091A0501
    # - Invalid row (bad CGPA 12.50)
    file1 = data_dir / "Initial_Nominal_Roll.xlsx"
    file1.write_bytes(
        _make_excel_bytes(
            [
                ["24091A0501", "SHAIK ABDUL MOEES", "Male", "18-08-2007", "A1", 5.6049],
                ["24091A0502", "ORIGINAL MEMBER TWO", "Female", "28-05-2006", "A2", ""],
                ["24091A0505", "NEW MISSING CGPA", "Female", "11-02-2006", "A5", "-"],
                ["24091A0506", "NEW FOUR DECIMALS", "Male", "19-09-2006", "A6", 6.358],
                ["24091A0501", "DUPLICATE ENTRY", "Male", "18-08-2007", "A1", 5.6049],
                ["24091A0599", "BAD CGPA STUDENT", "Male", "19-09-2006", "A1", 12.5],
            ]
        )
    )

    # Check Admin Overview detects the new file
    overview = client.get("/api/admin/students/data-management", headers=admin_headers)
    assert overview.status_code == 200, overview.text
    ov_data = overview.json()
    assert ov_data["latest_data_file"]["found"] is True
    assert ov_data["latest_data_file"]["filename"] == "Initial_Nominal_Roll.xlsx"
    assert ov_data["latest_data_file"]["is_new_or_modified"] is True

    # Student auth is rejected from Admin Data Management endpoints
    assert (
        client.post(
            "/api/admin/students/data-dir/import",
            headers={"Authorization": f"Bearer {tok_existing}"},
        ).status_code
        == 403
    )

    # Preview import (dry run must NOT modify DB)
    prev = client.post("/api/admin/students/data-dir/preview", headers=admin_headers)
    assert prev.status_code == 200, prev.text
    prev_data = prev.json()
    assert prev_data["dry_run"] is True
    assert prev_data["total_rows"] == 6
    assert prev_data["imported_count"] == 2  # 0505 and 0506
    assert prev_data["updated_count"] == 1   # 0501 (0502 unchanged because blank CGPA preserved!)
    assert prev_data["unchanged_count"] == 1  # 0502
    assert prev_data["duplicate_count"] == 1  # dup 0501
    assert prev_data["invalid_count"] == 1    # 0599 bad CGPA
    assert prev_data["manual_verification_count"] == 3  # 0502 blank preserved, 0505 N/A, dup 0501

    with TestingSessionLocal() as db:
        assert db.query(Student).filter(Student.registration_number == "24091A0505").first() is None
        assert db.query(StudentImportLog).count() == 0

    # Confirm & Import
    imp = client.post("/api/admin/students/data-dir/import", headers=admin_headers)
    assert imp.status_code == 200, imp.text
    imp_data = imp.json()
    assert imp_data["dry_run"] is False
    assert imp_data["imported_count"] == 2
    assert imp_data["updated_count"] == 1

    # Verify DB preserved existing students 0503 & 0504 even though omitted from Excel
    # AND preserved 0502's valid 8.2500 CGPA instead of overwriting with blank
    # AND created StudentImportLog
    with TestingSessionLocal() as db:
        s1 = db.query(Student).filter(Student.registration_number == "24091A0501").one()
        assert s1.name == "SHAIK ABDUL MOEES"
        assert s1.cgpa == Decimal("5.6049")
        s2 = db.query(Student).filter(Student.registration_number == "24091A0502").one()
        assert s2.cgpa == Decimal("8.2500")
        s3 = db.query(Student).filter(Student.registration_number == "24091A0503").one()
        assert s3 is not None
        assert db.query(StudentImportLog).count() == 1

    # Existing team remains completely intact
    my_team_resp = client.get(
        "/api/teams/my-team", headers={"Authorization": f"Bearer {tok_existing}"}
    )
    assert my_team_resp.status_code == 200
    assert my_team_resp.json()["team_number"] == original_team_number

    # Now replace Excel with a BRAND NEW filename updating 24091A0502 CGPA to 8.9125
    time.sleep(0.05)
    file2 = data_dir / "Updated_Roll_V2_CustomName.xlsx"
    file2.write_bytes(
        _make_excel_bytes(
            [
                ["24091A0501", "SHAIK ABDUL MOEES", "Male", "18-08-2007", "A1", 5.6049],
                ["24091A0502", "YALLURI JAVYA UPDATED", "Female", "28-05-2006", "A2", 8.9125],
            ]
        )
    )
    imp2 = client.post("/api/admin/students/data-dir/import", headers=admin_headers)
    assert imp2.status_code == 200, imp2.text
    assert imp2.json()["filename"] == "Updated_Roll_V2_CustomName.xlsx"
    assert imp2.json()["updated_count"] == 1
    assert imp2.json()["unchanged_count"] == 1

    # Student 24091A0501 logs in -> /api/student/me shows latest 5.6049 CGPA, Branch CSE, Year III Year
    tok1 = _student_login(client, "24091A0501", "18/08/2007")
    me1 = client.get("/api/student/me", headers={"Authorization": f"Bearer {tok1}"})
    assert me1.status_code == 200
    assert me1.json()["cgpa"] == 5.6049
    assert me1.json()["cgpa_display"] == "5.6049"
    assert me1.json()["branch"] == "CSE"
    assert me1.json()["year"] == "III Year"

    # Lookup teammate 24091A0502 -> shows latest name and 8.9125 CGPA
    v2 = client.post(
        "/api/teams/verify-member",
        headers={"Authorization": f"Bearer {tok1}"},
        json={"registration_number": "24091A0502"},
    )
    assert v2.status_code == 200
    assert v2.json()["student_name"] == "YALLURI JAVYA UPDATED"
    assert v2.json()["preloaded_cgpa"] == 8.9125
    assert v2.json()["preloaded_cgpa_display"] == "8.9125"

    # Lookup teammate 24091A0505 (missing CGPA) -> shows preloaded_cgpa None & "Not Available"
    v5 = client.post(
        "/api/teams/verify-member",
        headers={"Authorization": f"Bearer {tok1}"},
        json={"registration_number": "24091A0505"},
    )
    assert v5.status_code == 200
    assert v5.json()["preloaded_cgpa"] is None
    assert v5.json()["preloaded_cgpa_display"] == "Not Available"

    # Backend rejects tampered CGPA submission on /api/teams/submit
    tampered = client.post(
        "/api/teams/submit",
        headers={"Authorization": f"Bearer {tok1}"},
        json={
            "team_size": 2,
            "terms_accepted": True,
            "members": [
                {
                    "student_name": "SHAIK ABDUL MOEES",
                    "registration_number": "24091A0501",
                    "gender": "Male",
                    "mobile_number": "9876540001",
                    "email": "moees.new@college.edu",
                    "cgpa": 9.99,  # Spoofed CGPA!
                    "section": "A1",
                    "github_url": "https://github.com/moeesnew",
                    "linkedin_url": "https://www.linkedin.com/in/moeesnew",
                },
                {
                    "student_name": "NEW MISSING CGPA",
                    "registration_number": "24091A0505",
                    "gender": "Female",
                    "mobile_number": "9876540005",
                    "email": "na.cgpa@college.edu",
                    "cgpa": None,
                    "section": "A5",
                    "github_url": "https://github.com/nacgpa",
                    "linkedin_url": "https://www.linkedin.com/in/nacgpa",
                },
            ],
        },
    )
    assert tampered.status_code == 400
    assert "CGPA is read-only" in tampered.json()["detail"]

    # Valid submission succeeds with authoritative 5.6049 CGPA & "Not Available" (None) CGPA
    valid_submit = client.post(
        "/api/teams/submit",
        headers={"Authorization": f"Bearer {tok1}"},
        json={
            "team_size": 2,
            "terms_accepted": True,
            "members": [
                {
                    "student_name": "SHAIK ABDUL MOEES",
                    "registration_number": "24091A0501",
                    "gender": "Male",
                    "mobile_number": "9876540001",
                    "email": "moees.new@college.edu",
                    "cgpa": 5.6049,
                    "section": "A1",
                    "github_url": "https://github.com/moeesnew",
                    "linkedin_url": "https://www.linkedin.com/in/moeesnew",
                },
                {
                    "student_name": "NEW MISSING CGPA",
                    "registration_number": "24091A0505",
                    "gender": "Female",
                    "mobile_number": "9876540005",
                    "email": "na.cgpa@college.edu",
                    "cgpa": None,
                    "section": "A5",
                    "github_url": "https://github.com/nacgpa",
                    "linkedin_url": "https://www.linkedin.com/in/nacgpa",
                },
            ],
        },
    )
    assert valid_submit.status_code == 201, valid_submit.text
    members_res = valid_submit.json()["members"]
    assert members_res[0]["cgpa"] == 5.6049
    assert members_res[0]["cgpa_display"] == "5.6049"
    assert members_res[1]["cgpa"] is None
    assert members_res[1]["cgpa_display"] == "Not Available"

    # Admin Student Management API returns clean name and separate CGPA field
    stu_list = client.get("/api/admin/students", headers=admin_headers).json()
    by_reg = {s["registration_number"]: s for s in stu_list}
    assert by_reg["24091A0501"]["name"] == "SHAIK ABDUL MOEES"
    assert by_reg["24091A0501"]["cgpa"] == 5.6049
    assert by_reg["24091A0502"]["name"] == "YALLURI JAVYA UPDATED"
    assert by_reg["24091A0502"]["cgpa"] == 8.9125
    assert by_reg["24091A0505"]["cgpa"] is None

    # Student search, section filter, and status filter remain accurate
    assert len(client.get("/api/admin/students?search=MOEES", headers=admin_headers).json()) == 1
    assert len(client.get("/api/admin/students?section=A1", headers=admin_headers).json()) == 1
    assert (
        len(client.get("/api/admin/students?status=unregistered", headers=admin_headers).json())
        >= 1
    )

    # Verify Excel exports have Student Name alone and separate CGPA column after Section
    from openpyxl import load_workbook

    rep_all = client.get("/api/admin/reports/Complete_Student_Database.xlsx", headers=admin_headers)
    assert rep_all.status_code == 200
    ws_all = load_workbook(BytesIO(rep_all.content)).active
    assert [ws_all.cell(row=1, column=c).value for c in range(1, 9)] == [
        "S.No",
        "Registration Number",
        "Student Name",
        "Gender",
        "Section",
        "CGPA",
        "Date of Birth",
        "Registration Status",
    ]
    rows_all = {
        ws_all.cell(row=r, column=2).value: (
            ws_all.cell(row=r, column=3).value,
            ws_all.cell(row=r, column=6).value,
        )
        for r in range(2, ws_all.max_row + 1)
    }
    assert rows_all["24091A0501"] == ("SHAIK ABDUL MOEES", 5.6049)
    assert rows_all["24091A0502"] == ("YALLURI JAVYA UPDATED", 8.9125)
    assert rows_all["24091A0505"] == ("NEW MISSING CGPA", "—")

    rep_unreg = client.get("/api/admin/reports/Not_Registered_Students.xlsx", headers=admin_headers)
    assert rep_unreg.status_code == 200
    ws_unreg = load_workbook(BytesIO(rep_unreg.content)).active
    assert [ws_unreg.cell(row=1, column=c).value for c in range(1, 8)] == [
        "S.No",
        "Registration Number",
        "Student Name",
        "Gender",
        "Section",
        "CGPA",
        "Registration Status",
    ]
    rows_unreg = {
        ws_unreg.cell(row=r, column=2).value: (
            ws_unreg.cell(row=r, column=3).value,
            ws_unreg.cell(row=r, column=6).value,
        )
        for r in range(2, ws_unreg.max_row + 1)
    }
    assert rows_unreg["24091A0502"] == ("YALLURI JAVYA UPDATED", 8.9125)
