from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.cache import cache_delete
from app.config import get_settings
from app.database import get_db
from app.dependencies import get_current_admin
from app.models import Admin
from app.rate_limit import rate_limit
from app.schemas import (
    AllocationHistoryItem,
    FacultyCreateRequest,
    FacultyDashboardOverview,
    FacultyDetailResponse,
    FacultyImportResponse,
    FacultySummaryItem,
    FacultyTeamAssignRequest,
    FacultyTeamCountsUpdateRequest,
    FacultyTeamReassignRequest,
    FacultyUpdateRequest,
)
from app.services.email_service import dispatch_faculty_allocation_emails_background
from app.services.faculty_import_service import import_faculty_from_excel
from app.services.server_management_service import ensure_faculty_selection_available
from app.services.faculty_report_service import (
    FACULTY_REPORT_DEFINITIONS,
    build_faculty_report_pdf,
    build_faculty_report_xlsx,
)
from app.services.faculty_service import (
    assign_team_to_faculty,
    create_faculty,
    deactivate_or_delete_faculty,
    get_faculty_dashboard_overview,
    get_faculty_details,
    list_allocation_history,
    list_faculties,
    list_team_allocations_overview,
    reassign_team_to_faculty,
    reset_all_faculty_team_counts,
    unallocate_team_from_faculty,
    update_faculty,
    update_faculty_team_counts,
)

settings = get_settings()
router = APIRouter(prefix="/api/admin/faculty", tags=["Faculty Management"])


@router.get(
    "/overview",
    response_model=FacultyDashboardOverview,
    dependencies=[
        Depends(
            rate_limit(
                "general_read",
                settings.RATE_LIMIT_GENERAL_USER_PER_MIN,
                60,
                key_by="user_or_ip",
            )
        )
    ],
)
def admin_faculty_overview(
    _admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    return get_faculty_dashboard_overview(db)


@router.get(
    "",
    dependencies=[
        Depends(
            rate_limit(
                "general_read",
                settings.RATE_LIMIT_GENERAL_USER_PER_MIN,
                60,
                key_by="user_or_ip",
            )
        )
    ],
)
def admin_list_faculties(
    search: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    has_teams: str | None = Query(default=None),
    sort_by: str = Query(default="serial"),
    sort_dir: str = Query(default="asc"),
    page: int | None = Query(default=None, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    _admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    return list_faculties(
        db,
        search=search,
        status_filter=status_filter,
        has_teams=has_teams,
        sort_by=sort_by,
        sort_dir=sort_dir,
        page=page,
        page_size=page_size,
    )


@router.post(
    "",
    response_model=FacultySummaryItem,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit("admin_faculty_write", 30, 60, key_by="user_or_ip"))],
)
def admin_create_faculty(
    payload: FacultyCreateRequest,
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    return create_faculty(db, payload, admin)


@router.post(
    "/import-excel",
    response_model=FacultyImportResponse,
    dependencies=[Depends(rate_limit("admin_faculty_write", 10, 60, key_by="user_or_ip"))],
)
async def admin_import_faculty_excel(
    file: UploadFile = File(...),
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    if not file.filename or not file.filename.lower().endswith((".xlsx", ".xlsm")):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please upload a valid .xlsx Excel workbook.",
        )
    content = await file.read()
    try:
        res = import_faculty_from_excel(db, content, admin=admin)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
        ) from exc
    cache_delete("admin:stats:v1", "faculty:dashboard:v1")
    return res


@router.get(
    "/allocations",
    dependencies=[
        Depends(
            rate_limit(
                "general_read",
                settings.RATE_LIMIT_GENERAL_USER_PER_MIN,
                60,
                key_by="user_or_ip",
            )
        )
    ],
)
def admin_list_team_allocations(
    allocation_status: str | None = Query(default=None),
    faculty_id: int | None = Query(default=None, ge=1),
    team_size: int | None = Query(default=None, ge=2, le=4),
    search: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=200),
    _admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    return list_team_allocations_overview(
        db,
        allocation_status=allocation_status,
        faculty_id=faculty_id,
        team_size=team_size,
        search=search,
        page=page,
        page_size=page_size,
    )


@router.post(
    "/allocations",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit("admin_faculty_write", 60, 60, key_by="user_or_ip"))],
)
def admin_assign_team_to_faculty(
    payload: FacultyTeamAssignRequest,
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    ensure_faculty_selection_available(db)
    res = assign_team_to_faculty(db, payload, admin)
    if res.get("team_id") and res.get("faculty_name"):
        dispatch_faculty_allocation_emails_background(
            res["team_id"], res["faculty_name"]
        )
    return res


@router.put(
    "/allocations/{team_id}/reassign",
    dependencies=[Depends(rate_limit("admin_faculty_write", 60, 60, key_by="user_or_ip"))],
)
def admin_reassign_team(
    team_id: int,
    payload: FacultyTeamReassignRequest,
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    ensure_faculty_selection_available(db)
    res = reassign_team_to_faculty(db, team_id, payload, admin)
    if res.get("faculty_name"):
        dispatch_faculty_allocation_emails_background(team_id, res["faculty_name"])
    return res


@router.delete(
    "/allocations/{team_id}",
    dependencies=[Depends(rate_limit("admin_faculty_write", 60, 60, key_by="user_or_ip"))],
)
def admin_unallocate_team(
    team_id: int,
    reason: str | None = Query(default=None),
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    ensure_faculty_selection_available(db)
    return unallocate_team_from_faculty(db, team_id, admin, reason=reason)


@router.get(
    "/history",
    response_model=list[AllocationHistoryItem],
    dependencies=[
        Depends(
            rate_limit(
                "general_read",
                settings.RATE_LIMIT_GENERAL_USER_PER_MIN,
                60,
                key_by="user_or_ip",
            )
        )
    ],
)
def admin_faculty_allocation_history(
    team_id: int | None = Query(default=None, ge=1),
    limit: int = Query(default=100, ge=1, le=500),
    _admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    return list_allocation_history(db, team_id=team_id, limit=limit)


@router.get(
    "/reports/{report_key}",
    dependencies=[
        Depends(
            rate_limit(
                "admin_reports",
                settings.RATE_LIMIT_ADMIN_REPORTS_PER_MIN,
                60,
                key_by="user_or_ip",
            )
        )
    ],
)
def admin_download_faculty_report(
    report_key: str,
    format: Literal["xlsx", "pdf"] = Query(default="xlsx"),
    search: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    has_teams: str | None = Query(default=None),
    sort_by: str = Query(default="serial"),
    sort_dir: str = Query(default="asc"),
    faculty_id: int | None = Query(default=None, ge=1),
    _admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    if report_key not in FACULTY_REPORT_DEFINITIONS:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Unknown faculty report '{report_key}'.",
        )
    if format == "pdf":
        filename, data = build_faculty_report_pdf(
            db,
            report_key,
            search=search,
            status_filter=status_filter,
            has_teams=has_teams,
            sort_by=sort_by,
            sort_dir=sort_dir,
            faculty_id=faculty_id,
        )
        media_type = "application/pdf"
    else:
        filename, data = build_faculty_report_xlsx(
            db,
            report_key,
            search=search,
            status_filter=status_filter,
            has_teams=has_teams,
            sort_by=sort_by,
            sort_dir=sort_dir,
            faculty_id=faculty_id,
        )
        media_type = (
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
    return Response(
        content=data,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post(
    "/reset-counts",
    dependencies=[Depends(rate_limit("admin_faculty_write", 20, 60, key_by="user_or_ip"))],
)
def admin_reset_faculty_team_counts(
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    ensure_faculty_selection_available(db)
    return reset_all_faculty_team_counts(db, admin)


@router.get(
    "/{faculty_id}",
    response_model=FacultyDetailResponse,
    dependencies=[
        Depends(
            rate_limit(
                "general_read",
                settings.RATE_LIMIT_GENERAL_USER_PER_MIN,
                60,
                key_by="user_or_ip",
            )
        )
    ],
)
def admin_get_faculty_details(
    faculty_id: int,
    team_size: int | None = Query(default=None, ge=2, le=4),
    _admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    return get_faculty_details(db, faculty_id, team_size=team_size)


@router.patch(
    "/{faculty_id}/team-counts",
    response_model=FacultySummaryItem,
    dependencies=[Depends(rate_limit("admin_faculty_write", 120, 60, key_by="user_or_ip"))],
)
def admin_update_faculty_team_counts(
    faculty_id: int,
    payload: FacultyTeamCountsUpdateRequest,
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    ensure_faculty_selection_available(db)
    return update_faculty_team_counts(db, faculty_id, payload, admin)


@router.patch(
    "/{faculty_id}",
    response_model=FacultySummaryItem,
    dependencies=[Depends(rate_limit("admin_faculty_write", 30, 60, key_by="user_or_ip"))],
)
def admin_update_faculty(
    faculty_id: int,
    payload: FacultyUpdateRequest,
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    return update_faculty(db, faculty_id, payload, admin)


@router.delete(
    "/{faculty_id}",
    dependencies=[Depends(rate_limit("admin_faculty_write", 20, 60, key_by="user_or_ip"))],
)
def admin_deactivate_faculty(
    faculty_id: int,
    safe_deactivate: bool = Query(default=False),
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    return deactivate_or_delete_faculty(
        db, faculty_id, admin, safe_deactivate=safe_deactivate
    )
