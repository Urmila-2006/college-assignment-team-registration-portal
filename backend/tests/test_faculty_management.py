from __future__ import annotations

from datetime import date
from io import BytesIO

from fastapi.testclient import TestClient
from openpyxl import Workbook, load_workbook
import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.config import get_settings
from app.database import Base, get_db
from app.main import app
from app.models import FacultyAuditLog, Student
import app.rate_limit as rate_limit_mod
from app.security import hash_secret
from app.seed import ensure_seed_data
from app.services.validation import TERMS_VERSION, build_terms_confirmation_text


@pytest.fixture()
def faculty_env(monkeypatch, tmp_path):
    db_file = tmp_path / "faculty_test.sqlite3"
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
        for idx in range(1, 10):
            students.append(
                Student(
                    registration_number=f"24091A05{idx:02d}",
                    name=f"Student {'ABCDEFGHI'[idx - 1]}",
                    date_of_birth=date(2006, 5, idx),
                    password_hash=hash_secret(f"{idx:02d}-05-2006"),
                    gender="Male" if idx % 2 == 1 else "Female",
                    section=f"A{(idx - 1) % 6 + 1}",
                    group_name="A" if ((idx - 1) % 6 + 1) <= 3 else "B",
                )
            )
        db.add_all(students)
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


def _admin_login(client: TestClient) -> str:
    s = get_settings()
    resp = client.post(
        "/api/auth/admin/login",
        json={"username": s.DEFAULT_ADMIN_USERNAME, "password": s.DEFAULT_ADMIN_PASSWORD},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def _student_login(client: TestClient, reg: str, dob: str) -> str:
    resp = client.post(
        "/api/auth/student/login",
        json={"registration_number": reg, "password": dob},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def _make_sample_faculty_workbook_43() -> bytes:
    """Build workbook with 43 faculty rows (S.No 1, 3..44; S.No 2 omitted)."""
    wb = Workbook()
    ws = wb.active
    ws.append([
        "Serial Number",
        "Faculty Name",
        "Subject 1",
        "Subject 2",
        "Subject 3",
        "Year",
        "Semester",
        "Section",
        "Additional Administrative Responsibilities",
    ])
    for sn in range(1, 45):
        if sn == 2:
            continue
        ws.append([
            sn,
            f"Dr. Faculty Member {sn:02d}",
            f"Subject A{sn}",
            f"Subject B{sn}" if sn % 2 == 0 else None,
            f"Lab C{sn}" if sn % 3 == 0 else None,
            "III",
            "II",
            f"A{(sn % 6) + 1}",
            "Department Coordinator" if sn % 5 == 0 else None,
        ])
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _register_team(client: TestClient, student_indices: list[int]) -> int:
    leader_idx = student_indices[0]
    tok = _student_login(client, f"24091A05{leader_idx:02d}", f"{leader_idx:02d}-05-2006")
    members = []
    for idx in student_indices:
        members.append({
            "student_name": f"Student {'ABCDEFGHI'[idx - 1]}",
            "registration_number": f"24091A05{idx:02d}",
            "gender": "Male" if idx % 2 == 1 else "Female",
            "mobile_number": f"987654321{idx}",
            "email": f"stu{idx}@college.edu",
            "cgpa": 8.75,
            "section": f"A{(idx - 1) % 6 + 1}",
            "github_url": f"https://github.com/stu{idx}",
            "linkedin_url": f"https://www.linkedin.com/in/stu{idx}",
        })
    resp = client.post(
        "/api/teams/submit",
        headers={"Authorization": f"Bearer {tok}"},
        json={
            "team_size": len(student_indices),
            "terms_accepted": True,
            "terms_version": TERMS_VERSION,
            "confirmation_text": build_terms_confirmation_text(len(student_indices)),
            "members": members,
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


def test_faculty_management_end_to_end(faculty_env):
    client, SessionLocal = faculty_env

    # 1. RBAC: Unauthenticated (401) & Student tokens (403) are rejected cleanly
    assert client.get("/api/admin/faculty/overview").status_code == 401

    admin_token = _admin_login(client)
    hdrs = {"Authorization": f"Bearer {admin_token}"}
    student_tok = _student_login(client, "24091A0501", "01-05-2006")
    assert (
        client.get(
            "/api/admin/faculty/overview",
            headers={"Authorization": f"Bearer {student_tok}"},
        ).status_code
        == 403
    )

    # 2. Import 43 verified faculty rows (S.No 2 missing -> pending verification), idempotent re-import
    xlsx_bytes = _make_sample_faculty_workbook_43()
    imp1 = client.post(
        "/api/admin/faculty/import-excel",
        headers=hdrs,
        files={
            "file": (
                "AY 2026-27 - II Semester - CSE - Subject Allocation_v2.xlsx",
                xlsx_bytes,
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert imp1.status_code == 200, imp1.text
    imp1_data = imp1.json()
    assert imp1_data["total_rows_read"] == 43
    assert imp1_data["imported_count"] == 43
    assert imp1_data["missing_serial_numbers"] == [2]

    # Idempotent second upload creates zero duplicates
    imp2 = client.post(
        "/api/admin/faculty/import-excel",
        headers=hdrs,
        files={"file": ("faculty.xlsx", xlsx_bytes, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    assert imp2.status_code == 200
    assert imp2.json()["imported_count"] == 0
    assert imp2.json()["skipped_count"] == 43

    # 3. Verify original serial preservation, search, update, deactivate/reactivate
    lst = client.get("/api/admin/faculty?page=1&page_size=25", headers=hdrs).json()
    assert lst["total"] == 43
    assert lst["items"][0]["original_serial_number"] == 1
    assert lst["items"][1]["original_serial_number"] == 3  # S.No 2 not invented!

    fac1_id = lst["items"][0]["id"]
    fac3_id = lst["items"][1]["id"]

    searched = client.get("/api/admin/faculty?search=Member%2044", headers=hdrs).json()
    assert len(searched) == 1
    assert searched[0]["original_serial_number"] == 44

    upd = client.patch(
        f"/api/admin/faculty/{fac1_id}",
        headers=hdrs,
        json={"designation": "Professor & HOD", "email": "fac01@college.edu"},
    )
    assert upd.status_code == 200
    assert upd.json()["designation"] == "Professor & HOD"

    # Inactive faculty cannot be allocated teams; reactivate after verifying block
    assert (
        client.patch(f"/api/admin/faculty/{fac1_id}", headers=hdrs, json={"status": "Inactive"}).status_code
        == 200
    )

    # 4. Register 2P, 3P, 4P student teams (2 + 3 + 4 = 9 students)
    team_2p_id = _register_team(client, [1, 2])
    team_3p_id = _register_team(client, [3, 4, 5])
    team_4p_id = _register_team(client, [6, 7, 8, 9])

    # Inactive faculty rejected for assignment
    assert (
        client.post(
            "/api/admin/faculty/allocations",
            headers=hdrs,
            json={"faculty_id": fac1_id, "team_id": team_2p_id},
        ).status_code
        == 400
    )
    assert (
        client.patch(f"/api/admin/faculty/{fac1_id}", headers=hdrs, json={"status": "Active"}).status_code
        == 200
    )

    # Allocate all 3 teams (2P, 3P, 4P) to fac1_id -> verify 2+3+4 = 9 students!
    for tid in (team_2p_id, team_3p_id, team_4p_id):
        ar = client.post(
            "/api/admin/faculty/allocations",
            headers=hdrs,
            json={"faculty_id": fac1_id, "team_id": tid},
        )
        assert ar.status_code == 201, ar.text

    # Duplicate team allocation blocked (409)
    dup_alloc = client.post(
        "/api/admin/faculty/allocations",
        headers=hdrs,
        json={"faculty_id": fac3_id, "team_id": team_2p_id},
    )
    assert dup_alloc.status_code == 409

    # Cannot delete faculty with assigned teams
    assert client.delete(f"/api/admin/faculty/{fac1_id}", headers=hdrs).status_code == 409

    # Verify automatic 2P/3P/4P and student count calculation
    det1 = client.get(f"/api/admin/faculty/{fac1_id}", headers=hdrs).json()
    assert det1["two_p_teams"] == 1
    assert det1["three_p_teams"] == 1
    assert det1["four_p_teams"] == 1
    assert det1["total_teams"] == 3
    assert det1["total_students"] == 9
    assert len(det1["assigned_teams"]) == 3

    # Size filter on faculty details works
    det1_4p = client.get(f"/api/admin/faculty/{fac1_id}?team_size=4", headers=hdrs).json()
    assert len(det1_4p["assigned_teams"]) == 1
    assert det1_4p["assigned_teams"][0]["team_size"] == 4

    # Reassign 4P team from fac1 -> fac3 and confirm history + updated counts
    re_resp = client.put(
        f"/api/admin/faculty/allocations/{team_4p_id}/reassign",
        headers=hdrs,
        json={"new_faculty_id": fac3_id, "reason": "Workload balance"},
    )
    assert re_resp.status_code == 200

    det1_after = client.get(f"/api/admin/faculty/{fac1_id}", headers=hdrs).json()
    det3_after = client.get(f"/api/admin/faculty/{fac3_id}", headers=hdrs).json()
    assert det1_after["total_teams"] == 2
    assert det1_after["total_students"] == 5
    assert det3_after["total_teams"] == 1
    assert det3_after["total_students"] == 4

    hist = client.get("/api/admin/faculty/history", headers=hdrs).json()
    assert any(h["action"] == "REASSIGN" and h["team_id"] == team_4p_id for h in hist)

    # 5. Admin Dashboard stats & overview consistency
    dash = client.get("/api/admin/stats", headers=hdrs).json()
    assert dash["total_faculty"] == 43
    assert dash["active_faculty"] == 43
    assert dash["total_allocated_teams"] == 3
    assert dash["unallocated_teams"] == 0
    assert dash["total_students_under_faculty"] == 9

    # 6. All 8 Excel & PDF reports download cleanly with exact headers
    for key in (
        "faculty_master",
        "subject_allocation",
        "team_allocation",
        "two_p_teams",
        "three_p_teams",
        "four_p_teams",
        "unallocated_teams",
        "faculty_workload",
    ):
        rx = client.get(f"/api/admin/faculty/reports/{key}?format=xlsx", headers=hdrs)
        assert rx.status_code == 200, key
        wb = load_workbook(BytesIO(rx.content))
        if key == "team_allocation":
            headers_row = [c.value for c in wb.active[1]]
            assert headers_row == [
                "S.No",
                "Faculty Name",
                "2P Teams",
                "3P Teams",
                "4P Teams",
                "Total Teams",
                "Total Students",
            ]
            assert wb.active.cell(row=2, column=6).value == 2  # fac1 Total Teams
            assert wb.active.cell(row=2, column=7).value == 5  # fac1 Total Students

        rp = client.get(f"/api/admin/faculty/reports/{key}?format=pdf", headers=hdrs)
        assert rp.status_code == 200, key
        assert rp.content[:4] == b"%PDF"

    # 7. Clearing an allocated team releases allocation safely & records UNALLOCATE history
    clr = client.post(f"/api/admin/teams/{team_2p_id}/clear", headers=hdrs)
    assert clr.status_code == 200, clr.text
    det1_post_clear = client.get(f"/api/admin/faculty/{fac1_id}", headers=hdrs).json()
    assert det1_post_clear["total_teams"] == 1
    assert det1_post_clear["total_students"] == 3

    with SessionLocal() as db:
        assert db.query(FacultyAuditLog).count() >= 5


def test_faculty_add_and_safe_remove_lifecycle(faculty_env):
    client, _ = faculty_env

    # 1. Unauthenticated (401) and student users (403) cannot add or remove faculty
    assert client.post("/api/admin/faculty", json={"name": "Dr. Unauth"}).status_code == 401

    admin_token = _admin_login(client)
    hdrs = {"Authorization": f"Bearer {admin_token}"}
    student_tok = _student_login(client, "24091A0501", "01-05-2006")
    stu_hdrs = {"Authorization": f"Bearer {student_tok}"}

    assert (
        client.post("/api/admin/faculty", headers=stu_hdrs, json={"name": "Dr. Unauth"}).status_code
        == 403
    )

    # 2. Empty or whitespace-only faculty name rejected
    assert client.post("/api/admin/faculty", headers=hdrs, json={"name": ""}).status_code == 422
    assert client.post("/api/admin/faculty", headers=hdrs, json={"name": "    "}).status_code == 422

    # 3. Add multiple faculty members (with space normalization & custom/auto Faculty ID)
    f1_res = client.post(
        "/api/admin/faculty",
        headers=hdrs,
        json={
            "name": "  Dr.   K.   Rajasekhar  ",
            "faculty_code": "fac-custom-01",
            "email": "Rajasekhar@College.EDU",
        },
    )
    assert f1_res.status_code == 201, f1_res.text
    f1 = f1_res.json()
    assert f1["name"] == "Dr. K. Rajasekhar"
    assert f1["faculty_code"] == "FAC-CUSTOM-01"
    assert f1["email"] == "rajasekhar@college.edu"

    f2_res = client.post(
        "/api/admin/faculty",
        headers=hdrs,
        json={"name": "Prof. P. Sravani", "email": "sravani@college.edu"},
    )
    assert f2_res.status_code == 201, f2_res.text
    f2 = f2_res.json()

    # 4. Duplicate faculty name / ID / email rejected cleanly (409)
    dup_name = client.post(
        "/api/admin/faculty",
        headers=hdrs,
        json={"name": "dr. k. rajasekhar"},
    )
    assert dup_name.status_code == 409
    dup_code = client.post(
        "/api/admin/faculty",
        headers=hdrs,
        json={"name": "Dr. Unique Name", "faculty_code": "FAC-CUSTOM-01"},
    )
    assert dup_code.status_code == 409

    # Total faculty = 2
    ov1 = client.get("/api/admin/faculty/overview", headers=hdrs).json()
    assert ov1["total_faculty"] == 2
    assert ov1["active_faculty"] == 2

    # 5. Unauthorized removal rejected
    assert client.delete(f"/api/admin/faculty/{f2['id']}?safe_deactivate=true", headers=stu_hdrs).status_code == 403

    # 6. Remove unassigned faculty -> deletes cleanly and updates Total Faculty count
    del_unassigned = client.delete(
        f"/api/admin/faculty/{f2['id']}?safe_deactivate=true", headers=hdrs
    )
    assert del_unassigned.status_code == 200, del_unassigned.text
    assert del_unassigned.json()["action"] == "deleted"

    ov2 = client.get("/api/admin/faculty/overview", headers=hdrs).json()
    assert ov2["total_faculty"] == 1
    assert ov2["active_faculty"] == 1

    # 7. Assign a team to f1, then remove f1 -> safely deactivated (Inactive), team preserved!
    team_id = _register_team(client, [1, 2])
    alloc = client.post(
        "/api/admin/faculty/allocations",
        headers=hdrs,
        json={"faculty_id": f1["id"], "team_id": team_id},
    )
    assert alloc.status_code == 201

    del_assigned = client.delete(
        f"/api/admin/faculty/{f1['id']}?safe_deactivate=true", headers=hdrs
    )
    assert del_assigned.status_code == 200, del_assigned.text
    assert del_assigned.json()["action"] == "deactivated"

    det_f1 = client.get(f"/api/admin/faculty/{f1['id']}", headers=hdrs).json()
    assert det_f1["status"] == "Inactive"
    assert det_f1["total_teams"] == 1

    # Inactive faculty cannot receive new team allocations
    team2_id = _register_team(client, [3, 4])
    blocked = client.post(
        "/api/admin/faculty/allocations",
        headers=hdrs,
        json={"faculty_id": f1["id"], "team_id": team2_id},
    )
    assert blocked.status_code == 400
    assert "Inactive" in blocked.json()["detail"]

    # Persistence check across fresh list/stats queries; student/team records untouched
    dash = client.get("/api/admin/stats", headers=hdrs).json()
    assert dash["total_teams"] == 2
    assert dash["total_faculty"] == 1
    assert dash["active_faculty"] == 0

    # 8. Test manual allocation removal (unallocate) preserves team + student records & logs UNALLOCATE history
    f3 = client.post(
        "/api/admin/faculty",
        headers=hdrs,
        json={"name": "Dr. Unallocate Test"},
    ).json()
    assert (
        client.post(
            "/api/admin/faculty/allocations",
            headers=hdrs,
            json={"faculty_id": f3["id"], "team_id": team2_id},
        ).status_code
        == 201
    )

    # Admin teams list shows allocated faculty mentor
    teams_list = client.get("/api/admin/teams", headers=hdrs).json()
    t2_item = next(t for t in teams_list if t["id"] == team2_id)
    assert t2_item["allocated_faculty_name"] == "Dr. Unallocate Test"

    # Unallocate team manually -> removes allocation while preserving team & recording UNALLOCATE history
    unalloc_res = client.delete(
        f"/api/admin/faculty/allocations/{team2_id}", headers=stu_hdrs
    )
    assert unalloc_res.status_code == 403
    unalloc_ok = client.delete(
        f"/api/admin/faculty/allocations/{team2_id}", headers=hdrs
    )
    assert unalloc_ok.status_code == 200, unalloc_ok.text

    alloc_overview = client.get(
        "/api/admin/faculty/allocations?allocation_status=unallocated", headers=hdrs
    ).json()
    assert any(item["team_id"] == team2_id for item in alloc_overview["items"])
    hist = client.get(f"/api/admin/faculty/history?team_id={team2_id}", headers=hdrs).json()
    assert any(h["action"] == "UNALLOCATE" for h in hist)

    # 9. Verify Start/Stop Server control alongside Faculty Management
    stop_res = client.post("/api/admin/server/stop", headers=hdrs)
    assert stop_res.status_code == 200
    assert (
        client.post(
            "/api/auth/student/login",
            json={"registration_number": "24091A0505", "password": "05-05-2006"},
        ).status_code
        == 503
    )
    # Faculty Management remains operational while Student Portal is stopped
    assert client.get("/api/admin/faculty/overview", headers=hdrs).status_code == 200

    start_res = client.post("/api/admin/server/start", headers=hdrs)
    assert start_res.status_code == 200
    assert (
        client.post(
            "/api/auth/student/login",
            json={"registration_number": "24091A0505", "password": "05-05-2006"},
        ).status_code
        == 200
    )

    # 10. Editable 2P/3P/4P team counts persist in DB & recalculate Total Teams and Total Students
    cnt_res = client.patch(
        f"/api/admin/faculty/{f3['id']}/team-counts",
        headers=hdrs,
        json={"two_p_teams": 2, "three_p_teams": 1, "four_p_teams": 1},
    )
    assert cnt_res.status_code == 200, cnt_res.text
    cnt_data = cnt_res.json()
    assert cnt_data["two_p_teams"] == 2
    assert cnt_data["three_p_teams"] == 1
    assert cnt_data["four_p_teams"] == 1
    assert cnt_data["total_teams"] == 4
    assert cnt_data["total_students"] == 11  # (2*2) + (3*1) + (4*1)

    # Overview reflects persisted editable counts (1 from f1 + 4 from f3 = 5 teams, 2 + 11 = 13 students)
    ov_after_edit = client.get("/api/admin/faculty/overview", headers=hdrs).json()
    assert ov_after_edit["total_allocated_teams"] == 5
    assert ov_after_edit["total_students_under_faculty"] == 13

    # Negative count rejected (422) & student unauthorized rejected (403)
    assert (
        client.patch(
            f"/api/admin/faculty/{f3['id']}/team-counts",
            headers=hdrs,
            json={"two_p_teams": -1, "three_p_teams": 0, "four_p_teams": 0},
        ).status_code
        == 422
    )
    assert (
        client.patch(
            f"/api/admin/faculty/{f3['id']}/team-counts",
            headers=stu_hdrs,
            json={"two_p_teams": 1, "three_p_teams": 0, "four_p_teams": 0},
        ).status_code
        == 403
    )

    # Reset counts reverts manual overrides back to live allocated counts (1 on f1, 0 on f3)
    rst_res = client.post("/api/admin/faculty/reset-counts", headers=hdrs)
    assert rst_res.status_code == 200, rst_res.text
    ov_after_reset = client.get("/api/admin/faculty/overview", headers=hdrs).json()
    assert ov_after_reset["total_allocated_teams"] == 1
