from __future__ import annotations

from math import ceil

from fastapi import HTTPException, status
from sqlalchemy import case, delete, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload, selectinload

from app.cache import cache_delete, cache_get_or_set_json
from app.models import (
    Admin,
    AllocationHistory,
    Faculty,
    FacultyAuditLog,
    FacultySubjectAllocation,
    FacultyTeamAllocation,
    Student,
    Team,
    TeamMember,
)
from app.schemas import (
    AllocationHistoryItem,
    FacultyAllocatedTeamItem,
    FacultyCreateRequest,
    FacultyDashboardOverview,
    FacultyDetailResponse,
    FacultyGuideOptionItem,
    FacultyGuideSelectionInfo,
    FacultySubjectItem,
    FacultySummaryItem,
    FacultyTeamAssignRequest,
    FacultyTeamCountsUpdateRequest,
    FacultyTeamReassignRequest,
    FacultyUpdateRequest,
    StudentFacultyGuideSelectResponse,
    StudentFacultyGuideStatusResponse,
    TeamMemberResponse,
)
from app.services.faculty_import_service import detect_missing_serial_numbers
from app.services.server_management_service import (
    ensure_faculty_selection_available,
    get_portal_availability,
)
from app.services.team_service import get_student_team, serialize_team
from app.services.validation import format_cgpa_display


def _invalidate_faculty_caches() -> None:
    cache_delete("admin:stats:v1", "faculty:dashboard:v1", "faculty:guide_roster:v1")


def _compute_faculty_counts_map(
    db: Session, faculty_ids: list[int] | None = None
) -> dict[int, tuple[int, int, int]]:
    """Aggregate (2P, 3P, 4P) team counts directly from FacultyTeamAllocation JOIN Team."""
    stmt = (
        select(
            FacultyTeamAllocation.faculty_id,
            func.coalesce(func.sum(case((Team.team_size == 2, 1), else_=0)), 0),
            func.coalesce(func.sum(case((Team.team_size == 3, 1), else_=0)), 0),
            func.coalesce(func.sum(case((Team.team_size == 4, 1), else_=0)), 0),
        )
        .join(Team, Team.id == FacultyTeamAllocation.team_id)
        .group_by(FacultyTeamAllocation.faculty_id)
    )
    if faculty_ids:
        stmt = stmt.where(FacultyTeamAllocation.faculty_id.in_(faculty_ids))
    rows = db.execute(stmt).all()
    return {
        int(fid): (int(c2 or 0), int(c3 or 0), int(c4 or 0))
        for fid, c2, c3, c4 in rows
    }


def _serialize_faculty_summary(
    fac: Faculty, counts: tuple[int, int, int] = (0, 0, 0)
) -> FacultySummaryItem:
    c2_alloc, c3_alloc, c4_alloc = counts
    allocated_teams = c2_alloc + c3_alloc + c4_alloc
    c2 = fac.two_p_teams_count if fac.two_p_teams_count is not None else c2_alloc
    c3 = fac.three_p_teams_count if fac.three_p_teams_count is not None else c3_alloc
    c4 = fac.four_p_teams_count if fac.four_p_teams_count is not None else c4_alloc
    total_teams = c2 + c3 + c4
    total_students = (2 * c2) + (3 * c3) + (4 * c4)
    max_teams = int(fac.max_teams if fac.max_teams is not None else 4)
    remaining_slots = max(0, max_teams - allocated_teams)
    return FacultySummaryItem(
        id=fac.id,
        faculty_code=fac.faculty_code,
        original_serial_number=fac.original_serial_number,
        name=fac.name,
        department=fac.department,
        designation=fac.designation,
        subjects_assigned=fac.subjects_assigned,
        year=fac.year,
        semester=fac.semester,
        section=fac.section,
        admin_responsibilities=fac.admin_responsibilities,
        email=fac.email,
        mobile=fac.mobile,
        status=fac.status,
        two_p_teams=c2,
        three_p_teams=c3,
        four_p_teams=c4,
        total_teams=total_teams,
        total_students=total_students,
        max_teams=max_teams,
        allocated_teams=allocated_teams,
        remaining_slots=remaining_slots,
        subjects=[
            FacultySubjectItem(
                id=s.id,
                subject_order=s.subject_order,
                subject_name=s.subject_name,
                year=s.year,
                semester=s.semester,
                section=s.section,
            )
            for s in sorted(fac.subject_allocations or [], key=lambda x: x.subject_order)
        ],
        created_at=fac.created_at,
        updated_at=fac.updated_at,
    )


def list_faculties(
    db: Session,
    *,
    search: str | None = None,
    status_filter: str | None = None,
    has_teams: str | None = None,
    sort_by: str = "serial",
    sort_dir: str = "asc",
    page: int | None = None,
    page_size: int = 25,
) -> dict | list[FacultySummaryItem]:
    query = db.query(Faculty).options(selectinload(Faculty.subject_allocations))

    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.filter(
            (Faculty.name.ilike(term))
            | (Faculty.faculty_code.ilike(term))
            | (Faculty.subjects_assigned.ilike(term))
            | (Faculty.section.ilike(term))
        )
    if status_filter and status_filter.strip() in ("Active", "Inactive"):
        query = query.filter(Faculty.status == status_filter.strip())

    all_faculties = query.order_by(Faculty.original_serial_number.asc()).all()
    counts_map = _compute_faculty_counts_map(db, [f.id for f in all_faculties])
    items = [
        _serialize_faculty_summary(f, counts_map.get(f.id, (0, 0, 0)))
        for f in all_faculties
    ]

    if has_teams == "with_teams":
        items = [i for i in items if i.total_teams > 0]
    elif has_teams == "without_teams":
        items = [i for i in items if i.total_teams == 0]

    reverse = sort_dir.lower() == "desc"
    if sort_by == "total_teams":
        items.sort(key=lambda i: (i.total_teams, -i.original_serial_number), reverse=reverse)
    elif sort_by == "total_students":
        items.sort(key=lambda i: (i.total_students, -i.original_serial_number), reverse=reverse)
    elif sort_by == "name":
        items.sort(key=lambda i: i.name.casefold(), reverse=reverse)
    else:
        items.sort(key=lambda i: i.original_serial_number, reverse=reverse)

    if page is None:
        return items

    total = len(items)
    total_pages = max(1, ceil(total / page_size))
    start = (page - 1) * page_size
    return {
        "items": items[start : start + page_size],
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages,
    }


def get_faculty_details(
    db: Session, faculty_id: int, *, team_size: int | None = None
) -> FacultyDetailResponse:
    fac = (
        db.query(Faculty)
        .options(joinedload(Faculty.subject_allocations))
        .filter(Faculty.id == faculty_id)
        .first()
    )
    if fac is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Faculty not found.")

    counts = _compute_faculty_counts_map(db, [fac.id]).get(fac.id, (0, 0, 0))
    summary = _serialize_faculty_summary(fac, counts)

    alloc_query = (
        db.query(FacultyTeamAllocation)
        .options(
            joinedload(FacultyTeamAllocation.team)
            .joinedload(Team.members)
            .joinedload(TeamMember.student),
        )
        .filter(FacultyTeamAllocation.faculty_id == fac.id)
    )
    if team_size in (2, 3, 4):
        alloc_query = alloc_query.join(Team).filter(Team.team_size == team_size)

    allocs = alloc_query.order_by(FacultyTeamAllocation.allocated_at.desc()).all()

    assigned_teams: list[FacultyAllocatedTeamItem] = []
    for alloc in allocs:
        team = alloc.team
        if team is None:
            continue
        members_sorted = sorted(team.members, key=lambda m: m.member_order)
        leader = next((m for m in members_sorted if m.is_leader), members_sorted[0])
        assigned_teams.append(
            FacultyAllocatedTeamItem(
                allocation_id=alloc.id,
                team_id=team.id,
                team_number=team.team_number,
                team_size=team.team_size,
                group_name=team.group_name,
                leader_name=leader.student_name,
                leader_registration_number=leader.registration_number,
                is_locked=team.is_locked,
                allocated_by=alloc.allocated_by,
                allocated_at=alloc.allocated_at,
                submitted_at=team.submitted_at,
                members=[
                    TeamMemberResponse(
                        id=m.id,
                        member_order=m.member_order,
                        is_leader=m.is_leader,
                        student_name=m.student_name,
                        registration_number=m.registration_number,
                        gender=m.gender,
                        mobile_number=m.mobile_number,
                        email=m.email,
                        cgpa=float(m.cgpa) if m.cgpa is not None else None,
                        cgpa_display=format_cgpa_display(m.cgpa),
                        branch=(
                            m.student.branch
                            if getattr(m, "student", None) and m.student.branch
                            else "CSE"
                        ),
                        year=(
                            m.student.year
                            if getattr(m, "student", None) and m.student.year
                            else "III Year"
                        ),
                        section=m.section,
                        group_name=m.group_name,
                        github_url=m.github_url,
                        linkedin_url=m.linkedin_url,
                    )
                    for m in members_sorted
                ],
            )
        )

    return FacultyDetailResponse(
        **summary.model_dump(),
        assigned_teams=assigned_teams,
    )


def create_faculty(
    db: Session, payload: FacultyCreateRequest, admin: Admin
) -> FacultySummaryItem:
    dup_name = (
        db.query(Faculty)
        .filter(func.lower(Faculty.name) == payload.name.lower())
        .first()
    )
    if dup_name is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Faculty '{payload.name}' already exists.",
        )

    max_serial = db.query(func.coalesce(func.max(Faculty.original_serial_number), 0)).scalar() or 0
    serial = payload.original_serial_number or (int(max_serial) + 1)

    if (
        db.query(Faculty)
        .filter(Faculty.original_serial_number == serial)
        .first()
        is not None
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Serial number {serial} is already assigned to another faculty member.",
        )

    if payload.faculty_code:
        if (
            db.query(Faculty)
            .filter(func.lower(Faculty.faculty_code) == payload.faculty_code.lower())
            .first()
            is not None
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Faculty ID '{payload.faculty_code}' is already assigned to another faculty member.",
            )
        faculty_code = payload.faculty_code
    else:
        seq = serial
        faculty_code = f"FAC{seq:03d}"
        while (
            db.query(Faculty)
            .filter(func.lower(Faculty.faculty_code) == faculty_code.lower())
            .first()
            is not None
        ):
            seq += 1
            faculty_code = f"FAC{seq:03d}"

    if payload.email:
        if (
            db.query(Faculty)
            .filter(func.lower(Faculty.email) == payload.email.lower())
            .first()
            is not None
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Email '{payload.email}' is already registered for another faculty member.",
            )

    subjects_list = payload.subjects or []
    subjects_summary = payload.subjects_assigned or (
        " | ".join(s.subject_name for s in subjects_list if s.subject_name.strip())
        or None
    )

    fac = Faculty(
        faculty_code=faculty_code,
        original_serial_number=serial,
        name=payload.name,
        department=payload.department,
        designation=payload.designation,
        subjects_assigned=subjects_summary,
        year=payload.year,
        semester=payload.semester,
        section=payload.section,
        admin_responsibilities=payload.admin_responsibilities,
        email=payload.email,
        mobile=payload.mobile,
        status=payload.status,
        max_teams=payload.max_teams,
    )
    db.add(fac)
    try:
        db.flush()
        for item in subjects_list:
            if item.subject_name.strip():
                db.add(
                    FacultySubjectAllocation(
                        faculty_id=fac.id,
                        subject_order=item.subject_order,
                        subject_name=item.subject_name.strip(),
                        year=item.year or payload.year,
                        semester=item.semester or payload.semester,
                        section=item.section or payload.section,
                    )
                )
        db.add(
            FacultyAuditLog(
                admin_id=admin.id,
                admin_username=admin.username,
                faculty_id=fac.id,
                action="CREATE",
                details=f"Created faculty {fac.faculty_code} ({fac.name}, S.No {fac.original_serial_number}).",
            )
        )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Duplicate faculty email, mobile, code, or serial number.",
        ) from exc

    _invalidate_faculty_caches()
    db.refresh(fac)
    return _serialize_faculty_summary(fac)


def update_faculty(
    db: Session, faculty_id: int, payload: FacultyUpdateRequest, admin: Admin
) -> FacultySummaryItem:
    fac = (
        db.query(Faculty)
        .options(joinedload(Faculty.subject_allocations))
        .filter(Faculty.id == faculty_id)
        .first()
    )
    if fac is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Faculty not found.")

    if payload.name is not None and payload.name.lower() != fac.name.lower():
        if (
            db.query(Faculty)
            .filter(func.lower(Faculty.name) == payload.name.lower(), Faculty.id != fac.id)
            .first()
            is not None
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Another faculty record already uses name '{payload.name}'.",
            )
        fac.name = payload.name

    for attr in (
        "department",
        "designation",
        "subjects_assigned",
        "year",
        "semester",
        "section",
        "admin_responsibilities",
        "email",
        "mobile",
    ):
        val = getattr(payload, attr)
        if val is not None:
            setattr(fac, attr, val if val != "" else None)

    action_type = "UPDATE"
    if payload.status is not None and payload.status != fac.status:
        action_type = "DEACTIVATE" if payload.status == "Inactive" else "ACTIVATE"
        fac.status = payload.status
    if payload.two_p_teams is not None:
        fac.two_p_teams_count = int(payload.two_p_teams)
    if payload.three_p_teams is not None:
        fac.three_p_teams_count = int(payload.three_p_teams)
    if payload.four_p_teams is not None:
        fac.four_p_teams_count = int(payload.four_p_teams)
    if payload.max_teams is not None:
        fac.max_teams = int(payload.max_teams)

    if payload.subjects is not None:
        db.execute(
            delete(FacultySubjectAllocation).where(
                FacultySubjectAllocation.faculty_id == fac.id
            )
        )
        for item in payload.subjects:
            if item.subject_name.strip():
                db.add(
                    FacultySubjectAllocation(
                        faculty_id=fac.id,
                        subject_order=item.subject_order,
                        subject_name=item.subject_name.strip(),
                        year=item.year or fac.year,
                        semester=item.semester or fac.semester,
                        section=item.section or fac.section,
                    )
                )
        if payload.subjects_assigned is None:
            fac.subjects_assigned = (
                " | ".join(s.subject_name.strip() for s in payload.subjects if s.subject_name.strip())
                or None
            )

    db.add(
        FacultyAuditLog(
            admin_id=admin.id,
            admin_username=admin.username,
            faculty_id=fac.id,
            action=action_type,
            details=f"{action_type} faculty {fac.faculty_code} ({fac.name}).",
        )
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Duplicate faculty email or mobile number.",
        ) from exc

    _invalidate_faculty_caches()
    db.refresh(fac)
    counts = _compute_faculty_counts_map(db, [fac.id]).get(fac.id, (0, 0, 0))
    return _serialize_faculty_summary(fac, counts)


def update_faculty_team_counts(
    db: Session,
    faculty_id: int,
    payload: FacultyTeamCountsUpdateRequest,
    admin: Admin,
) -> FacultySummaryItem:
    fac = (
        db.query(Faculty)
        .options(joinedload(Faculty.subject_allocations))
        .filter(Faculty.id == faculty_id)
        .first()
    )
    if fac is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Faculty not found."
        )

    fac.two_p_teams_count = int(payload.two_p_teams)
    fac.three_p_teams_count = int(payload.three_p_teams)
    fac.four_p_teams_count = int(payload.four_p_teams)
    if payload.max_teams is not None:
        fac.max_teams = int(payload.max_teams)

    total_teams = fac.two_p_teams_count + fac.three_p_teams_count + fac.four_p_teams_count
    total_students = (
        2 * fac.two_p_teams_count
        + 3 * fac.three_p_teams_count
        + 4 * fac.four_p_teams_count
    )

    db.add(
        FacultyAuditLog(
            admin_id=admin.id,
            admin_username=admin.username,
            faculty_id=fac.id,
            action="UPDATE",
            details=(
                f"Updated team counts for {fac.faculty_code} ({fac.name}): "
                f"2P={fac.two_p_teams_count}, 3P={fac.three_p_teams_count}, "
                f"4P={fac.four_p_teams_count}, Teams={total_teams}, Students={total_students}."
            ),
        )
    )
    db.commit()
    _invalidate_faculty_caches()
    db.refresh(fac)
    counts = _compute_faculty_counts_map(db, [fac.id]).get(fac.id, (0, 0, 0))
    return _serialize_faculty_summary(fac, counts)


def reset_all_faculty_team_counts(db: Session, admin: Admin) -> dict:
    """Clear manual 2P/3P/4P team count overrides so all faculty counts revert to live allocated teams."""
    updated = db.query(Faculty).update(
        {
            Faculty.two_p_teams_count: None,
            Faculty.three_p_teams_count: None,
            Faculty.four_p_teams_count: None,
        },
        synchronize_session=False,
    )
    db.add(
        FacultyAuditLog(
            admin_id=admin.id,
            admin_username=admin.username,
            faculty_id=None,
            action="UPDATE",
            details=f"Reset manual 2P/3P/4P team counts across {int(updated or 0)} faculty record(s).",
        )
    )
    db.commit()
    _invalidate_faculty_caches()
    return {
        "message": "Reset all editable team counts successfully.",
        "updated_faculty": int(updated or 0),
    }


def deactivate_or_delete_faculty(
    db: Session,
    faculty_id: int,
    admin: Admin,
    *,
    safe_deactivate: bool = False,
) -> dict:
    fac = db.query(Faculty).filter(Faculty.id == faculty_id).first()
    if fac is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Faculty not found.")

    active_alloc_count = (
        db.query(func.count(FacultyTeamAllocation.id))
        .filter(FacultyTeamAllocation.faculty_id == fac.id)
        .scalar()
        or 0
    )
    history_count = (
        db.query(func.count(AllocationHistory.id))
        .filter(
            or_(
                AllocationHistory.previous_faculty_id == fac.id,
                AllocationHistory.new_faculty_id == fac.id,
            )
        )
        .scalar()
        or 0
    )

    if active_alloc_count > 0 and not safe_deactivate:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Cannot delete {fac.name} because {active_alloc_count} team(s) are currently assigned. "
                "Deactivate this faculty record or reassign those teams first."
            ),
        )

    if active_alloc_count > 0 or history_count > 0:
        fac.status = "Inactive"
        db.add(
            FacultyAuditLog(
                admin_id=admin.id,
                admin_username=admin.username,
                faculty_id=fac.id,
                action="DEACTIVATE",
                details=(
                    f"Safely deactivated {fac.faculty_code} ({fac.name}) during removal "
                    f"(active_teams={active_alloc_count}, history_records={history_count})."
                ),
            )
        )
        db.commit()
        _invalidate_faculty_caches()
        return {
            "action": "deactivated",
            "id": fac.id,
            "status": "Inactive",
            "message": (
                f"Faculty {fac.name} has assigned teams or historical records, so it was marked "
                "Inactive instead of permanently deleted to preserve existing allocations."
            ),
        }

    fac_code = fac.faculty_code
    fac_name = fac.name
    db.delete(fac)
    db.flush()
    db.add(
        FacultyAuditLog(
            admin_id=admin.id,
            admin_username=admin.username,
            faculty_id=None,
            action="DEACTIVATE",
            details=f"Removed unassigned faculty {fac_code} ({fac_name}).",
        )
    )
    db.commit()
    _invalidate_faculty_caches()
    return {
        "action": "deleted",
        "id": faculty_id,
        "status": "Removed",
        "message": f"Faculty {fac_name} removed successfully.",
    }


def assign_team_to_faculty(
    db: Session, payload: FacultyTeamAssignRequest, admin: Admin
) -> dict:
    try:
        fac = (
            db.execute(
                select(Faculty).where(Faculty.id == payload.faculty_id).with_for_update()
            )
            .scalars()
            .first()
        )
        if fac is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Faculty not found.")
        if fac.status != "Active":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Faculty {fac.name} is Inactive and cannot receive new team allocations.",
            )

        team = (
            db.execute(select(Team).where(Team.id == payload.team_id).with_for_update())
            .scalars()
            .first()
        )
        if team is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Registered team not found.")

        existing = (
            db.execute(
                select(FacultyTeamAllocation)
                .where(FacultyTeamAllocation.team_id == team.id)
                .with_for_update()
            )
            .scalars()
            .first()
        )
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Team {team.team_number} is already allocated. Use Reassign to transfer to another faculty.",
            )

        alloc = FacultyTeamAllocation(
            faculty_id=fac.id,
            team_id=team.id,
            allocated_by=admin.username,
        )
        db.add(alloc)
        db.add(
            AllocationHistory(
                team_id=team.id,
                team_number=team.team_number,
                previous_faculty_id=None,
                new_faculty_id=fac.id,
                action="ALLOCATE",
                reason=(payload.reason or "").strip() or None,
                changed_by=admin.username,
            )
        )
        db.add(
            FacultyAuditLog(
                admin_id=admin.id,
                admin_username=admin.username,
                faculty_id=fac.id,
                action="ALLOCATE",
                details=f"Allocated team {team.team_number} to {fac.name}.",
            )
        )
        db.commit()
    except HTTPException:
        db.rollback()
        raise
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This team is already allocated to a faculty member.",
        ) from exc

    _invalidate_faculty_caches()
    return {
        "message": f"Team {team.team_number} allocated to {fac.name}.",
        "team_id": team.id,
        "team_number": team.team_number,
        "faculty_id": fac.id,
        "faculty_name": fac.name,
    }


def reassign_team_to_faculty(
    db: Session, team_id: int, payload: FacultyTeamReassignRequest, admin: Admin
) -> dict:
    try:
        new_fac = (
            db.execute(
                select(Faculty).where(Faculty.id == payload.new_faculty_id).with_for_update()
            )
            .scalars()
            .first()
        )
        if new_fac is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target faculty not found.")
        if new_fac.status != "Active":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Target faculty {new_fac.name} is Inactive.",
            )

        team = (
            db.execute(select(Team).where(Team.id == team_id).with_for_update())
            .scalars()
            .first()
        )
        if team is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Team not found.")

        alloc = (
            db.execute(
                select(FacultyTeamAllocation)
                .where(FacultyTeamAllocation.team_id == team.id)
                .with_for_update()
            )
            .scalars()
            .first()
        )
        prev_fac_id = alloc.faculty_id if alloc is not None else None
        if prev_fac_id == new_fac.id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Team {team.team_number} is already assigned to {new_fac.name}.",
            )

        if alloc is None:
            alloc = FacultyTeamAllocation(
                faculty_id=new_fac.id,
                team_id=team.id,
                allocated_by=admin.username,
            )
            db.add(alloc)
            action = "ALLOCATE"
        else:
            alloc.faculty_id = new_fac.id
            alloc.allocated_by = admin.username
            action = "REASSIGN"

        db.add(
            AllocationHistory(
                team_id=team.id,
                team_number=team.team_number,
                previous_faculty_id=prev_fac_id,
                new_faculty_id=new_fac.id,
                action=action,
                reason=(payload.reason or "").strip() or None,
                changed_by=admin.username,
            )
        )
        db.add(
            FacultyAuditLog(
                admin_id=admin.id,
                admin_username=admin.username,
                faculty_id=new_fac.id,
                action=action,
                details=f"{action} team {team.team_number} to {new_fac.name}.",
            )
        )
        db.commit()
    except HTTPException:
        db.rollback()
        raise

    _invalidate_faculty_caches()
    return {
        "message": f"Team {team.team_number} assigned to {new_fac.name}.",
        "team_id": team.id,
        "team_number": team.team_number,
        "previous_faculty_id": prev_fac_id,
        "new_faculty_id": new_fac.id,
        "new_faculty_name": new_fac.name,
    }


def unallocate_team_from_faculty(
    db: Session, team_id: int, admin: Admin, *, reason: str | None = None
) -> dict:
    """Remove an active faculty-team allocation while preserving team, student, and history records."""
    try:
        team = (
            db.execute(select(Team).where(Team.id == team_id).with_for_update())
            .scalars()
            .first()
        )
        if team is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Team not found.",
            )

        alloc = (
            db.execute(
                select(FacultyTeamAllocation)
                .where(FacultyTeamAllocation.team_id == team.id)
                .with_for_update()
            )
            .scalars()
            .first()
        )
        if alloc is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Team {team.team_number} does not have an active faculty allocation.",
            )

        prev_fac_id = alloc.faculty_id
        db.delete(alloc)
        db.add(
            AllocationHistory(
                team_id=team.id,
                team_number=team.team_number,
                previous_faculty_id=prev_fac_id,
                new_faculty_id=None,
                action="UNALLOCATE",
                reason=(reason or "").strip() or "Removed manually by administrator",
                changed_by=admin.username,
            )
        )
        db.add(
            FacultyAuditLog(
                admin_id=admin.id,
                admin_username=admin.username,
                faculty_id=prev_fac_id,
                action="UNALLOCATE",
                details=f"Removed faculty allocation for team {team.team_number}.",
            )
        )
        db.commit()
    except HTTPException:
        db.rollback()
        raise

    _invalidate_faculty_caches()
    return {
        "message": f"Removed faculty allocation for Team {team.team_number}.",
        "team_id": team.id,
        "team_number": team.team_number,
        "previous_faculty_id": prev_fac_id,
    }


def list_team_allocations_overview(
    db: Session,
    *,
    allocation_status: str | None = None,  # allocated | unallocated | all
    faculty_id: int | None = None,
    team_size: int | None = None,
    search: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> dict:
    query = (
        db.query(Team)
        .options(
            selectinload(Team.members),
            joinedload(Team.faculty_allocation).joinedload(FacultyTeamAllocation.faculty),
        )
    )
    if team_size in (2, 3, 4):
        query = query.filter(Team.team_size == team_size)

    if allocation_status == "allocated":
        query = query.filter(Team.faculty_allocation.has())
    elif allocation_status == "unallocated":
        query = query.filter(~Team.faculty_allocation.has())

    if faculty_id is not None:
        query = query.filter(
            Team.faculty_allocation.has(FacultyTeamAllocation.faculty_id == faculty_id)
        )

    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.filter(
            (Team.team_number.ilike(term))
            | (Team.members.any(TeamMember.registration_number.ilike(term)))
            | (Team.members.any(TeamMember.student_name.ilike(term)))
        )

    total = query.count()
    total_pages = max(1, ceil(total / page_size))
    offset = (page - 1) * page_size
    teams = query.order_by(Team.team_number.asc()).offset(offset).limit(page_size).all()

    items = []
    for t in teams:
        members_sorted = sorted(t.members, key=lambda m: m.member_order)
        leader = next((m for m in members_sorted if m.is_leader), members_sorted[0])
        alloc = t.faculty_allocation
        items.append(
            {
                "team_id": t.id,
                "team_number": t.team_number,
                "team_size": t.team_size,
                "group_name": t.group_name,
                "leader_name": leader.student_name,
                "leader_registration_number": leader.registration_number,
                "submitted_at": t.submitted_at,
                "is_allocated": alloc is not None,
                "faculty_id": alloc.faculty_id if alloc else None,
                "faculty_name": alloc.faculty.name if (alloc and alloc.faculty) else None,
                "faculty_code": alloc.faculty.faculty_code if (alloc and alloc.faculty) else None,
                "allocated_at": alloc.allocated_at if alloc else None,
                "members": [
                    {
                        "id": m.id,
                        "student_name": m.student_name,
                        "registration_number": m.registration_number,
                        "section": m.section,
                        "gender": m.gender,
                        "is_leader": m.is_leader,
                    }
                    for m in members_sorted
                ],
            }
        )

    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages,
    }


def list_allocation_history(
    db: Session, *, team_id: int | None = None, limit: int = 100
) -> list[AllocationHistoryItem]:
    query = db.query(AllocationHistory)
    if team_id is not None:
        query = query.filter(AllocationHistory.team_id == team_id)
    rows = query.order_by(AllocationHistory.changed_at.desc(), AllocationHistory.id.desc()).limit(limit).all()

    fac_ids = {
        fid
        for r in rows
        for fid in (r.previous_faculty_id, r.new_faculty_id)
        if fid is not None
    }
    fac_names = {}
    if fac_ids:
        fac_names = {
            f.id: f.name
            for f in db.query(Faculty).filter(Faculty.id.in_(fac_ids)).all()
        }

    return [
        AllocationHistoryItem(
            id=r.id,
            team_id=r.team_id,
            team_number=r.team_number,
            previous_faculty_id=r.previous_faculty_id,
            previous_faculty_name=fac_names.get(r.previous_faculty_id),
            new_faculty_id=r.new_faculty_id,
            new_faculty_name=fac_names.get(r.new_faculty_id),
            action=r.action,
            reason=r.reason,
            changed_by=r.changed_by,
            changed_at=r.changed_at,
        )
        for r in rows
    ]


def get_faculty_dashboard_overview(db: Session) -> FacultyDashboardOverview:
    def _load_overview() -> dict:
        all_faculties = (
            db.query(Faculty)
            .options(selectinload(Faculty.subject_allocations))
            .order_by(Faculty.original_serial_number.asc())
            .all()
        )
        counts_map = _compute_faculty_counts_map(db, [f.id for f in all_faculties])
        summaries = [
            _serialize_faculty_summary(f, counts_map.get(f.id, (0, 0, 0)))
            for f in all_faculties
        ]

        total_faculty = len(summaries)
        active_faculty = sum(1 for f in summaries if f.status == "Active")
        inactive_faculty = total_faculty - active_faculty
        assigned_faculty = sum(1 for f in summaries if f.total_teams > 0)

        total_teams = db.query(func.count(Team.id)).scalar() or 0
        total_allocated = sum(f.total_teams for f in summaries)
        unallocated = max(0, int(total_teams) - int(total_allocated))

        total_2p = sum(f.two_p_teams for f in summaries)
        total_3p = sum(f.three_p_teams for f in summaries)
        total_4p = sum(f.four_p_teams for f in summaries)
        total_students_under_faculty = sum(f.total_students for f in summaries)

        without_teams = [f for f in summaries if f.total_teams == 0]
        workload_sorted = sorted(
            summaries, key=lambda x: (-x.total_teams, -x.total_students, x.original_serial_number)
        )
        missing_serials = detect_missing_serial_numbers(
            [f.original_serial_number for f in all_faculties]
        )

        return FacultyDashboardOverview(
            total_faculty=total_faculty,
            active_faculty=active_faculty,
            inactive_faculty=inactive_faculty,
            assigned_faculty=assigned_faculty,
            total_registered_teams=int(total_teams),
            total_allocated_teams=total_allocated,
            unallocated_teams=unallocated,
            total_two_p_teams=total_2p,
            total_three_p_teams=total_3p,
            total_four_p_teams=total_4p,
            total_students_under_faculty=total_students_under_faculty,
            faculty_without_teams=without_teams,
            faculty_workload=workload_sorted,
            missing_serial_numbers=missing_serials,
        ).model_dump()

    payload = cache_get_or_set_json(
        "faculty:dashboard:v1",
        15,
        _load_overview,
        validator=lambda d: isinstance(d, dict) and "total_faculty" in d,
    )
    return FacultyDashboardOverview(**payload)


def _build_selection_info(team: Team, alloc: FacultyTeamAllocation, fac: Faculty) -> FacultyGuideSelectionInfo:
    team_resp = serialize_team(team)
    return FacultyGuideSelectionInfo(
        team_number=team.team_number,
        team_size=team.team_size,
        faculty_id=fac.id,
        faculty_name=fac.name,
        faculty_department=fac.department,
        faculty_designation=fac.designation,
        allocated_at=alloc.allocated_at,
        members=team_resp.members,
    )


def get_student_faculty_guide_status(
    db: Session, student: Student
) -> StudentFacultyGuideStatusResponse:
    """Return Faculty Guide Selection status, locked selection (if any), and eligible faculty options."""
    team = get_student_team(db, student.id)
    if team is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No registered team found for your account. Please complete team registration first.",
        )

    team_resp = serialize_team(team)
    existing_alloc = (
        db.query(FacultyTeamAllocation)
        .options(joinedload(FacultyTeamAllocation.faculty))
        .filter(FacultyTeamAllocation.team_id == team.id)
        .first()
    )

    availability = get_portal_availability(db)
    server_available = availability.faculty_selection_available

    if existing_alloc is not None and existing_alloc.faculty is not None:
        return StudentFacultyGuideStatusResponse(
            server_available=server_available,
            already_selected=True,
            message="Faculty Guide Successfully Selected!",
            team=team_resp,
            selection=_build_selection_info(team, existing_alloc, existing_alloc.faculty),
            faculties=[],
        )

    if not server_available:
        return StudentFacultyGuideStatusResponse(
            server_available=False,
            already_selected=False,
            message=(
                "Faculty guide selection has not been started by the college administration. "
                "Please wait. Once the Faculty Selection Server is activated, the administration will notify you."
            ),
            team=team_resp,
            selection=None,
            faculties=[],
        )

    active_faculties = cache_get_or_set_json(
        "faculty:guide_roster:v1",
        30,
        lambda: [
            {
                "id": f.id,
                "faculty_code": f.faculty_code,
                "original_serial_number": f.original_serial_number,
                "name": f.name,
                "department": f.department,
                "designation": f.designation,
                "max_teams": int(f.max_teams if f.max_teams is not None else 4),
            }
            for f in db.query(Faculty)
            .filter(Faculty.status == "Active", Faculty.max_teams > 0)
            .order_by(Faculty.original_serial_number.asc(), Faculty.id.asc())
            .all()
        ],
        validator=lambda rows: isinstance(rows, list),
    )
    alloc_counts_rows = (
        db.query(FacultyTeamAllocation.faculty_id, func.count(FacultyTeamAllocation.id))
        .group_by(FacultyTeamAllocation.faculty_id)
        .all()
    )
    alloc_map = {int(fid): int(cnt) for fid, cnt in alloc_counts_rows}

    options: list[FacultyGuideOptionItem] = []
    for fac in active_faculties:
        allocated = alloc_map.get(fac["id"], 0)
        max_t = int(fac["max_teams"])
        remaining = max(0, max_t - allocated)
        options.append(
            FacultyGuideOptionItem(
                id=fac["id"],
                faculty_code=fac["faculty_code"],
                original_serial_number=fac["original_serial_number"],
                name=fac["name"],
                department=fac["department"],
                designation=fac["designation"],
                max_teams=max_t,
                allocated_teams=allocated,
                remaining_slots=remaining,
                is_full=(allocated >= max_t),
            )
        )

    return StudentFacultyGuideStatusResponse(
        server_available=True,
        already_selected=False,
        message=None,
        team=team_resp,
        selection=None,
        faculties=options,
    )


def select_student_faculty_guide(
    db: Session, student: Student, faculty_id: int
) -> StudentFacultyGuideSelectResponse:
    """Transactionally lock Team & Faculty rows, validate capacity & server status, and record selection."""
    ensure_faculty_selection_available(db)

    team = get_student_team(db, student.id)
    if team is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No registered team found for your account. Please complete team registration first.",
        )

    # Lock Team and Faculty rows to prevent duplicate submissions or concurrent over-allocation
    locked_team = (
        db.execute(select(Team).where(Team.id == team.id).with_for_update())
        .scalars()
        .first()
    )
    if locked_team is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Team not found.")

    existing = (
        db.query(FacultyTeamAllocation)
        .filter(FacultyTeamAllocation.team_id == locked_team.id)
        .first()
    )
    if existing is not None:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Your team has already selected a faculty guide. Selection is locked.",
        )

    fac = (
        db.execute(select(Faculty).where(Faculty.id == faculty_id).with_for_update())
        .scalars()
        .first()
    )
    if fac is None:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Selected faculty member was not found.",
        )
    if fac.status != "Active":
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Selected faculty member is currently inactive and unavailable for selection.",
        )

    max_t = int(fac.max_teams if fac.max_teams is not None else 4)
    current_allocated = (
        db.query(func.count(FacultyTeamAllocation.id))
        .filter(FacultyTeamAllocation.faculty_id == fac.id)
        .scalar()
        or 0
    )
    if int(current_allocated) >= max_t:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Allocation Full: This faculty member has reached maximum team capacity. Please select another faculty guide.",
        )

    alloc = FacultyTeamAllocation(
        faculty_id=fac.id,
        team_id=locked_team.id,
        allocated_by=f"student:{student.registration_number}",
    )
    db.add(alloc)
    db.add(
        AllocationHistory(
            team_id=locked_team.id,
            team_number=locked_team.team_number,
            previous_faculty_id=None,
            new_faculty_id=fac.id,
            action="ALLOCATE",
            reason="Student portal faculty guide selection",
            changed_by=student.registration_number,
        )
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Your team has already selected a faculty guide.",
        ) from exc

    db.refresh(alloc)
    _invalidate_faculty_caches()

    return StudentFacultyGuideSelectResponse(
        ok=True,
        message="Faculty Guide Successfully Selected!",
        selection=_build_selection_info(team, alloc, fac),
    )
