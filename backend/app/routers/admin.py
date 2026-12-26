import logging
from math import ceil

from fastapi import APIRouter, Body, Depends, File, HTTPException, Query, Response, UploadFile, status
from sqlalchemy import case, func
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session, joinedload, selectinload

from app.cache import cache_delete, cache_get_json, cache_get_or_set_json, cache_set_json
from app.config import get_settings
from app.database import get_db
from app.dependencies import get_current_admin
from app.models import Admin, EmailLog, Faculty, FacultyTeamAllocation, Student, Team, TeamMember
from app.rate_limit import rate_limit
from app.schemas import (
    AdminDashboardStats,
    AdminEmailOverviewResponse,
    AdminStudentCreateRequest,
    AdminStudentListItem,
    BulkEmailRetryResponse,
    ClearAllTeamsResponse,
    EmailConfigStatusResponse,
    EmailConfigUpdateRequest,
    EmailLogItem,
    ResendTestRequest,
    ResendTestResponse,
    ResendVerifyResponse,
    ServerActionResponse,
    ServerStatusResponse,
    StudentDataManagementOverview,
    StudentUploadResponse,
    TeamClearResponse,
    TeamEmailRetryResponse,
    TeamResponse,
)
from app.security import hash_secret
from app.services.email_service import (
    get_email_config_status,
    resend_single_email_log,
    retry_all_failed_emails,
    save_email_config,
    send_all_registered_team_emails,
    send_resend_test_email,
    send_team_confirmation_emails,
    verify_resend_configuration,
)
from app.services.excel_service import (
    REPORT_BUILDERS,
    build_all_reports_zip,
    build_report_bytes,
)
from app.services.server_management_service import (
    get_portal_availability,
    get_server_status,
    trigger_faculty_server_start,
    trigger_faculty_server_stop,
    trigger_server_start,
    trigger_server_stop,
)
from app.services.student_import_service import (
    _compute_file_hash,
    generate_sample_template_xlsx,
    get_student_data_management_overview,
    import_latest_from_data_dir,
    import_students_from_file,
    record_student_import_log,
)
from app.services.team_service import (
    clear_all_team_registrations,
    clear_team_registration,
    find_contact_conflicts,
    serialize_team,
)
from app.services.validation import (
    DUPLICATE_EMAIL_MESSAGE,
    DUPLICATE_MOBILE_MESSAGE,
    format_cgpa_display,
    normalize_email,
    normalize_mobile,
    parse_dob_ddmmyyyy,
    resolve_student_group_code,
    resolve_student_group_display,
)

settings = get_settings()
ADMIN_STATS_CACHE_KEY = "admin:stats:v1"
router = APIRouter(prefix="/api/admin", tags=["Admin"])


def _serialize_admin_student(student: Student) -> AdminStudentListItem:
    membership = student.team_membership
    is_registered = membership is not None
    team_num = membership.team.team_number if membership and membership.team else None
    group_code = resolve_student_group_code(student.group_name, student.section)
    group_display = resolve_student_group_display(student.group_name, student.section)
    resolved_mobile = (
        (membership.mobile_number or student.mobile_number) if is_registered else None
    )
    resolved_email = (
        (membership.email or student.email) if is_registered else None
    )
    return AdminStudentListItem(
        id=student.id,
        registration_number=student.registration_number,
        name=student.name,
        date_of_birth=student.date_of_birth,
        is_password_set=student.is_password_set,
        gender=student.gender,
        mobile_number=resolved_mobile,
        email=resolved_email,
        cgpa=float(student.cgpa) if student.cgpa is not None else None,
        cgpa_display=format_cgpa_display(student.cgpa),
        branch=student.branch or "CSE",
        year=student.year or "III Year",
        section=student.section,
        group_name=group_code,
        group_display=group_display,
        is_registered=is_registered,
        team_number=team_num,
        is_team_leader=membership.is_leader if membership else False,
        created_at=student.created_at,
    )


@router.get(
    "/stats",
    response_model=AdminDashboardStats,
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
def get_dashboard_stats(
    _admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    def _load_stats() -> dict:
        total_students = db.query(func.count(Student.id)).scalar() or 0
        team_agg = db.query(
            func.count(Team.id),
            func.coalesce(func.sum(case((Team.team_size == 2, 1), else_=0)), 0),
            func.coalesce(func.sum(case((Team.team_size == 3, 1), else_=0)), 0),
            func.coalesce(func.sum(case((Team.team_size == 4, 1), else_=0)), 0),
        ).one()

        total_teams = int(team_agg[0] or 0)
        two_member_teams = int(team_agg[1] or 0)
        three_member_teams = int(team_agg[2] or 0)
        four_member_teams = int(team_agg[3] or 0)

        total_registered_students = (
            db.query(func.count(func.distinct(TeamMember.student_id))).scalar() or 0
        )
        students_not_registered = max(0, total_students - total_registered_students)

        email_agg = db.query(
            func.coalesce(func.sum(case((EmailLog.status == "SENT", 1), else_=0)), 0),
            func.coalesce(func.sum(case((EmailLog.status == "FAILED", 1), else_=0)), 0),
            func.coalesce(func.sum(case((EmailLog.status == "PENDING", 1), else_=0)), 0),
        ).one()

        fac_agg = db.query(
            func.count(Faculty.id),
            func.coalesce(func.sum(case((Faculty.status == "Active", 1), else_=0)), 0),
        ).one()
        total_faculty = int(fac_agg[0] or 0)
        active_faculty = int(fac_agg[1] or 0)

        alloc_agg = (
            db.query(
                func.count(FacultyTeamAllocation.id),
                func.coalesce(func.sum(Team.team_size), 0),
            )
            .join(Team, Team.id == FacultyTeamAllocation.team_id)
            .one()
        )
        total_allocated_teams = int(alloc_agg[0] or 0)
        unallocated_teams = max(0, total_teams - total_allocated_teams)
        total_students_under_faculty = int(alloc_agg[1] or 0)

        availability = get_portal_availability(db)
        return AdminDashboardStats(
            total_students=total_students,
            total_teams=total_teams,
            two_member_teams=two_member_teams,
            three_member_teams=three_member_teams,
            four_member_teams=four_member_teams,
            students_not_registered=students_not_registered,
            total_registered_students=total_registered_students,
            portal_status=availability.portal_status,
            team_selection_status=availability.team_selection_status,
            faculty_selection_status=availability.faculty_selection_status,
            email_sent_count=int(email_agg[0] or 0),
            email_failed_count=int(email_agg[1] or 0),
            email_pending_count=int(email_agg[2] or 0),
            total_faculty=total_faculty,
            active_faculty=active_faculty,
            total_allocated_teams=total_allocated_teams,
            unallocated_teams=unallocated_teams,
            total_students_under_faculty=total_students_under_faculty,
        ).model_dump()

    payload = cache_get_or_set_json(
        ADMIN_STATS_CACHE_KEY,
        settings.CACHE_ADMIN_STATS_TTL_SECONDS,
        _load_stats,
        validator=lambda d: isinstance(d, dict) and "total_students" in d,
    )
    return AdminDashboardStats(**payload)


@router.get(
    "/students",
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
def list_students(
    search: str | None = Query(default=None),
    section: str | None = Query(default=None),
    group_name: str | None = Query(default=None),
    registration_status: str | None = Query(default=None, alias="status"),
    page: int | None = Query(default=None, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    _admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    query = db.query(Student).options(
        joinedload(Student.team_membership).joinedload(TeamMember.team)
    )

    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.filter(
            (Student.registration_number.ilike(term))
            | (Student.name.ilike(term))
        )

    if section and section.strip():
        query = query.filter(Student.section == section.strip().upper())

    if registration_status == "registered":
        query = query.filter(Student.team_membership.has())
    elif registration_status == "unregistered":
        query = query.filter(~Student.team_membership.has())

    ordered = query.order_by(Student.registration_number.asc())
    if page is None:
        students = ordered.all()
        return [_serialize_admin_student(s) for s in students]

    total = query.order_by(None).count()
    total_pages = max(1, ceil(total / page_size))
    offset = (page - 1) * page_size
    students = ordered.offset(offset).limit(page_size).all()
    return {
        "items": [_serialize_admin_student(s) for s in students],
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages,
    }


@router.post(
    "/students",
    response_model=AdminStudentListItem,
    status_code=status.HTTP_201_CREATED,
)
def add_student(
    payload: AdminStudentCreateRequest,
    _admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    existing = (
        db.query(Student)
        .filter(Student.registration_number == payload.registration_number)
        .first()
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Student {payload.registration_number} already exists.",
        )

    norm_email = normalize_email(str(payload.email)) if payload.email else None
    norm_mobile = normalize_mobile(payload.mobile_number) if payload.mobile_number else None
    email_conflict, mobile_conflict = find_contact_conflicts(
        db,
        email=norm_email,
        mobile_number=norm_mobile,
    )
    if email_conflict:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=DUPLICATE_EMAIL_MESSAGE,
        )
    if mobile_conflict:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=DUPLICATE_MOBILE_MESSAGE,
        )

    dob = parse_dob_ddmmyyyy(payload.date_of_birth)
    resolved_group = resolve_student_group_code(payload.group_name, payload.section)
    student = Student(
        registration_number=payload.registration_number,
        name=payload.name,
        date_of_birth=dob,
        password_hash=hash_secret(payload.date_of_birth),
        is_password_set=False,
        gender=payload.gender,
        mobile_number=norm_mobile or None,
        email=norm_email or None,
        cgpa=payload.cgpa,
        branch=payload.branch or "CSE",
        year=payload.year or "III Year",
        section=payload.section,
        group_name=resolved_group,
    )
    db.add(student)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        err_msg = str(exc.orig or exc).lower()
        if "email" in err_msg:
            detail = DUPLICATE_EMAIL_MESSAGE
        elif "mobile" in err_msg:
            detail = DUPLICATE_MOBILE_MESSAGE
        else:
            detail = f"Student {payload.registration_number} already exists."
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=detail,
        ) from exc
    db.refresh(student)
    cache_delete(ADMIN_STATS_CACHE_KEY)
    return _serialize_admin_student(student)


@router.post(
    "/students/upload",
    response_model=StudentUploadResponse,
    dependencies=[Depends(rate_limit("admin_student_upload", 10, 60))],
)
@router.post(
    "/students/import-excel",
    response_model=StudentUploadResponse,
    dependencies=[Depends(rate_limit("admin_student_upload", 10, 60))],
)
async def upload_students(
    file: UploadFile = File(...),
    dry_run: bool = Query(default=False),
    replace_missing: bool = Query(default=False),
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    if not file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No file uploaded.",
        )
    content = await file.read()
    file_hash = _compute_file_hash(content)
    try:
        res = import_students_from_file(
            db,
            file.filename,
            content,
            dry_run=dry_run,
            replace_missing=replace_missing,
        )
        if not dry_run:
            record_student_import_log(
                db,
                filename=file.filename,
                file_hash=file_hash,
                source_type="UPLOAD",
                admin_id=admin.id,
                admin_username=admin.username,
                summary=res,
            )
            cache_delete(ADMIN_STATS_CACHE_KEY)
        return res
    except ValueError as exc:
        if not dry_run:
            try:
                record_student_import_log(
                    db,
                    filename=file.filename,
                    file_hash=file_hash,
                    source_type="UPLOAD",
                    admin_id=admin.id,
                    admin_username=admin.username,
                    error_message=str(exc),
                )
            except Exception:
                pass
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
        ) from exc


@router.get(
    "/students/data-management",
    response_model=StudentDataManagementOverview,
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
def get_data_management_overview(
    _admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    return get_student_data_management_overview(db)


@router.post(
    "/students/data-dir/preview",
    response_model=StudentUploadResponse,
    dependencies=[Depends(rate_limit("admin_student_upload", 15, 60))],
)
def preview_latest_data_dir_excel(
    replace_missing: bool = Query(default=False),
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    try:
        return import_latest_from_data_dir(
            db,
            dry_run=True,
            replace_missing=replace_missing,
            admin_id=admin.id,
            admin_username=admin.username,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc


@router.post(
    "/students/data-dir/import",
    response_model=StudentUploadResponse,
    dependencies=[Depends(rate_limit("admin_student_upload", 10, 60))],
)
def import_latest_data_dir_excel(
    replace_missing: bool = Query(default=False),
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    try:
        res = import_latest_from_data_dir(
            db,
            dry_run=False,
            replace_missing=replace_missing,
            admin_id=admin.id,
            admin_username=admin.username,
        )
        cache_delete(ADMIN_STATS_CACHE_KEY)
        return res
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc


@router.get("/students/template")
def download_student_upload_template(
    _admin: Admin = Depends(get_current_admin),
):
    xlsx_bytes = generate_sample_template_xlsx()
    return Response(
        content=xlsx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": 'attachment; filename="students_upload_template.xlsx"'
        },
    )


@router.get(
    "/teams",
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
def list_teams(
    group_name: str | None = Query(default=None),
    team_size: int | None = Query(default=None, ge=2, le=4),
    section: str | None = Query(default=None),
    search: str | None = Query(default=None),
    page: int | None = Query(default=None, ge=1),
    page_size: int = Query(default=20, ge=1, le=200),
    _admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    query = db.query(Team).options(
        selectinload(Team.members).joinedload(TeamMember.student),
        joinedload(Team.terms_acceptance),
        selectinload(Team.email_logs),
        joinedload(Team.faculty_allocation).joinedload(FacultyTeamAllocation.faculty),
    )

    if team_size is not None:
        query = query.filter(Team.team_size == team_size)

    if section and section.strip():
        sec = section.strip().upper()
        query = query.filter(Team.members.any(TeamMember.section == sec))

    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.filter(
            (Team.team_number.ilike(term))
            | (Team.members.any(TeamMember.registration_number.ilike(term)))
            | (Team.members.any(TeamMember.student_name.ilike(term)))
        )

    ordered = query.order_by(Team.team_number.asc())
    if page is None:
        teams = ordered.all()
        return [serialize_team(t) for t in teams]

    total = query.order_by(None).count()
    total_pages = max(1, ceil(total / page_size))
    offset = (page - 1) * page_size
    teams = ordered.offset(offset).limit(page_size).all()
    return {
        "items": [serialize_team(t) for t in teams],
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages,
    }


@router.post(
    "/teams/clear-all",
    response_model=ClearAllTeamsResponse,
    dependencies=[Depends(rate_limit("admin_clear_team", 10, 60))],
)
def clear_all_teams_endpoint(
    reason: str | None = Query(default=None),
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    return clear_all_team_registrations(db, admin, reason=reason)


@router.get("/teams/{team_id}", response_model=TeamResponse)
def get_team_details(
    team_id: int,
    _admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    team = (
        db.query(Team)
        .options(
            joinedload(Team.members).joinedload(TeamMember.student),
            joinedload(Team.terms_acceptance),
            joinedload(Team.email_logs),
            joinedload(Team.faculty_allocation).joinedload(FacultyTeamAllocation.faculty),
        )
        .filter(Team.id == team_id)
        .first()
    )
    if team is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Team not found."
        )
    return serialize_team(team)


@router.post(
    "/teams/{team_id}/clear",
    response_model=TeamClearResponse,
    dependencies=[Depends(rate_limit("admin_clear_team", 15, 60))],
)
def clear_team_endpoint(
    team_id: int,
    reason: str | None = Query(default=None),
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    return clear_team_registration(db, team_id, admin, reason=reason)


@router.get("/emails/config", response_model=EmailConfigStatusResponse)
def get_admin_email_config(
    _admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    try:
        return EmailConfigStatusResponse(**get_email_config_status(db))
    except SQLAlchemyError as exc:
        logging.getLogger(__name__).exception("Database error in GET /api/admin/emails/config")
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to load email configuration due to a database error.",
        ) from exc


@router.post(
    "/emails/config",
    response_model=EmailConfigStatusResponse,
    dependencies=[Depends(rate_limit("admin_email_config", 15, 60))],
)
def update_admin_email_config(
    payload: EmailConfigUpdateRequest,
    _admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    try:
        return EmailConfigStatusResponse(**save_email_config(db, payload))
    except SQLAlchemyError as exc:
        logging.getLogger(__name__).exception("Database error in POST /api/admin/emails/config")
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to save email configuration due to a database error.",
        ) from exc


@router.get("/emails", response_model=AdminEmailOverviewResponse)
def list_email_logs(
    delivery_status: str | None = Query(default=None, alias="status"),
    team_id: int | None = Query(default=None),
    search: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    _admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    try:
        query = db.query(EmailLog).options(joinedload(EmailLog.team))
        if delivery_status and delivery_status.strip():
            query = query.filter(EmailLog.status == delivery_status.strip().upper())
        if team_id is not None:
            query = query.filter(EmailLog.team_id == team_id)
        if search and search.strip():
            term = f"%{search.strip()}%"
            query = query.filter(
                (EmailLog.recipient_email.ilike(term))
                | (EmailLog.recipient_name.ilike(term))
                | (EmailLog.subject.ilike(term))
                | (EmailLog.status.ilike(term))
            )

        total = query.count()
        total_pages = max(1, ceil(total / page_size))
        offset = (page - 1) * page_size
        logs = (
            query.order_by(EmailLog.updated_at.desc(), EmailLog.id.desc())
            .offset(offset)
            .limit(page_size)
            .all()
        )

        agg = db.query(
            func.count(EmailLog.id),
            func.coalesce(
                func.sum(
                    case(
                        (EmailLog.status.in_(("SENT", "ACCEPTED", "DELIVERED")), 1),
                        else_=0,
                    )
                ),
                0,
            ),
            func.coalesce(func.sum(case((EmailLog.status == "ACCEPTED", 1), else_=0)), 0),
            func.coalesce(func.sum(case((EmailLog.status == "DELIVERED", 1), else_=0)), 0),
            func.coalesce(
                func.sum(
                    case((EmailLog.last_webhook_event_type == "email.bounced", 1), else_=0)
                ),
                0,
            ),
            func.coalesce(func.sum(case((EmailLog.status == "FAILED", 1), else_=0)), 0),
            func.coalesce(
                func.sum(case((EmailLog.status.in_(("PENDING", "SENDING")), 1), else_=0)), 0
            ),
            func.max(
                case(
                    (EmailLog.status.in_(("SENT", "ACCEPTED", "DELIVERED")), EmailLog.sent_at),
                    else_=None,
                )
            ),
        ).one()

        cfg = get_email_config_status(db)
        eligible_students_count = (
            db.query(func.count(func.distinct(TeamMember.student_id)))
            .join(Student, Student.id == TeamMember.student_id)
            .filter(func.coalesce(Student.email, TeamMember.email).isnot(None))
            .filter(func.coalesce(Student.email, TeamMember.email) != "")
            .scalar()
            or 0
        )
    except SQLAlchemyError as exc:
        logging.getLogger(__name__).exception(
            "Database error in GET /api/admin/emails (page=%s, page_size=%s)",
            page,
            page_size,
        )
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to load email delivery logs due to a database schema or query error.",
        ) from exc

    return AdminEmailOverviewResponse(
        total_emails=int(agg[0] or 0),
        eligible_students_count=int(eligible_students_count),
        sent_count=int(agg[1] or 0),
        accepted_count=int(agg[2] or 0),
        delivered_count=int(agg[3] or 0),
        bounced_count=int(agg[4] or 0),
        failed_count=int(agg[5] or 0),
        pending_count=int(agg[6] or 0),
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
        resend_status=cfg["resend_status"],
        has_resend_api_key=cfg["has_resend_api_key"],
        has_webhook_secret=cfg["has_webhook_secret"],
        sender_email=cfg["sender_email"],
        sender_domain=cfg.get("sender_domain"),
        reply_to_email=cfg["reply_to_email"],
        domain_verification_warning=cfg.get("domain_verification_warning"),
        primary_provider="RESEND",
        last_successful_at=agg[7],
        logs=[
            EmailLogItem(
                id=l.id,
                team_id=l.team_id,
                team_number=l.team.team_number if l.team else None,
                team_member_id=l.team_member_id,
                recipient_name=l.recipient_name,
                recipient_email=l.recipient_email,
                subject=l.subject,
                primary_provider=getattr(l, "primary_provider", "RESEND") or "RESEND",
                fallback_provider=getattr(l, "fallback_provider", None),
                provider_used=getattr(l, "provider_used", None),
                provider_message_id=getattr(l, "provider_message_id", None),
                status=l.status,
                attempts=l.attempts,
                error_message=l.error_message,
                sent_at=l.sent_at,
                delivered_at=getattr(l, "delivered_at", None),
                last_webhook_event_type=getattr(l, "last_webhook_event_type", None),
                last_webhook_at=getattr(l, "last_webhook_at", None),
                created_at=l.created_at,
                updated_at=l.updated_at,
            )
            for l in logs
        ],
    )


@router.get("/emails/webhooks", response_model=list[EmailLogItem])
def list_recent_webhook_events(
    limit: int = Query(default=50, ge=1, le=200),
    _admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    try:
        logs = (
            db.query(EmailLog)
            .options(joinedload(EmailLog.team))
            .filter(EmailLog.last_webhook_event_type.isnot(None))
            .order_by(EmailLog.last_webhook_at.desc(), EmailLog.updated_at.desc())
            .limit(limit)
            .all()
        )
    except SQLAlchemyError as exc:
        logging.getLogger(__name__).exception("Database error in GET /api/admin/emails/webhooks")
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to load Resend webhook events due to a database error.",
        ) from exc
    return [
        EmailLogItem(
            id=l.id,
            team_id=l.team_id,
            team_number=l.team.team_number if l.team else None,
            team_member_id=l.team_member_id,
            recipient_name=l.recipient_name,
            recipient_email=l.recipient_email,
            subject=l.subject,
            primary_provider=getattr(l, "primary_provider", "RESEND") or "RESEND",
            fallback_provider=getattr(l, "fallback_provider", None),
            provider_used=getattr(l, "provider_used", None),
            provider_message_id=getattr(l, "provider_message_id", None),
            status=l.status,
            attempts=l.attempts,
            error_message=l.error_message,
            sent_at=l.sent_at,
            delivered_at=getattr(l, "delivered_at", None),
            last_webhook_event_type=getattr(l, "last_webhook_event_type", None),
            last_webhook_at=getattr(l, "last_webhook_at", None),
            created_at=l.created_at,
            updated_at=l.updated_at,
        )
        for l in logs
    ]


@router.get("/emails/{log_id}", response_model=EmailLogItem)
def get_email_log_detail(
    log_id: int,
    _admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    l = (
        db.query(EmailLog)
        .options(joinedload(EmailLog.team))
        .filter(EmailLog.id == log_id)
        .first()
    )
    if l is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Email log not found."
        )
    return EmailLogItem(
        id=l.id,
        team_id=l.team_id,
        team_number=l.team.team_number if l.team else None,
        team_member_id=l.team_member_id,
        recipient_name=l.recipient_name,
        recipient_email=l.recipient_email,
        subject=l.subject,
        primary_provider=getattr(l, "primary_provider", "RESEND") or "RESEND",
        fallback_provider=getattr(l, "fallback_provider", None),
        provider_used=getattr(l, "provider_used", None),
        provider_message_id=getattr(l, "provider_message_id", None),
        status=l.status,
        attempts=l.attempts,
        error_message=l.error_message,
        sent_at=l.sent_at,
        delivered_at=getattr(l, "delivered_at", None),
        last_webhook_event_type=getattr(l, "last_webhook_event_type", None),
        last_webhook_at=getattr(l, "last_webhook_at", None),
        created_at=l.created_at,
        updated_at=l.updated_at,
    )


@router.post(
    "/emails/{log_id}/resend",
    response_model=EmailLogItem,
    dependencies=[Depends(rate_limit("admin_email_send", 20, 60))],
)
def resend_single_email(
    log_id: int,
    _admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    try:
        l = resend_single_email_log(db, log_id)
        cache_delete(ADMIN_STATS_CACHE_KEY)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
        ) from exc
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=str(exc)
        ) from exc
    except SQLAlchemyError as exc:
        logging.getLogger(__name__).exception(
            "Database error in POST /api/admin/emails/%s/resend", log_id
        )
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to update email delivery log due to a database constraint or transaction error.",
        ) from exc
    return EmailLogItem(
        id=l.id,
        team_id=l.team_id,
        team_number=l.team.team_number if l.team else None,
        team_member_id=l.team_member_id,
        recipient_name=l.recipient_name,
        recipient_email=l.recipient_email,
        subject=l.subject,
        primary_provider=getattr(l, "primary_provider", "RESEND") or "RESEND",
        fallback_provider=getattr(l, "fallback_provider", None),
        provider_used=getattr(l, "provider_used", None),
        provider_message_id=getattr(l, "provider_message_id", None),
        status=l.status,
        attempts=l.attempts,
        error_message=l.error_message,
        sent_at=l.sent_at,
        delivered_at=getattr(l, "delivered_at", None),
        last_webhook_event_type=getattr(l, "last_webhook_event_type", None),
        last_webhook_at=getattr(l, "last_webhook_at", None),
        created_at=l.created_at,
        updated_at=l.updated_at,
    )


@router.post(
    "/teams/{team_id}/emails/send",
    response_model=TeamEmailRetryResponse,
    dependencies=[Depends(rate_limit("admin_email_send", 10, 60))],
)
@router.post(
    "/teams/{team_id}/emails/retry",
    response_model=TeamEmailRetryResponse,
    dependencies=[Depends(rate_limit("admin_email_send", 10, 60))],
)
def retry_team_emails(
    team_id: int,
    _admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    try:
        result = send_team_confirmation_emails(db, team_id)
        cache_delete(ADMIN_STATS_CACHE_KEY)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
        ) from exc
    return TeamEmailRetryResponse(**result)


@router.post(
    "/emails/send-all",
    response_model=BulkEmailRetryResponse,
    dependencies=[Depends(rate_limit("admin_email_send", 5, 60))],
)
def send_all_team_emails_bulk(
    limit_teams: int | None = Query(default=None, ge=1, le=500),
    _admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    try:
        result = send_all_registered_team_emails(db, limit_teams=limit_teams)
        cache_delete(ADMIN_STATS_CACHE_KEY)
        return BulkEmailRetryResponse(**result)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except SQLAlchemyError as exc:
        logging.getLogger(__name__).exception(
            "Database error in POST /api/admin/emails/send-all (limit_teams=%s)",
            limit_teams,
        )
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Bulk email delivery failed due to a database error.",
        ) from exc
    except Exception as exc:
        logging.getLogger(__name__).exception(
            "Unexpected error in POST /api/admin/emails/send-all (limit_teams=%s)",
            limit_teams,
        )
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Bulk email delivery failed: {str(exc)[:200]}",
        ) from exc


@router.post(
    "/emails/retry-failed",
    response_model=BulkEmailRetryResponse,
    dependencies=[Depends(rate_limit("admin_email_send", 10, 60))],
)
def retry_failed_emails_bulk(
    _admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    result = retry_all_failed_emails(db)
    cache_delete(ADMIN_STATS_CACHE_KEY)
    return BulkEmailRetryResponse(**result)


@router.post(
    "/emails/verify",
    response_model=ResendVerifyResponse,
    dependencies=[Depends(rate_limit("admin_email_config", 15, 60))],
)
def admin_verify_resend(
    _admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    return ResendVerifyResponse(**verify_resend_configuration(db))


@router.post(
    "/emails/test",
    response_model=ResendTestResponse,
    dependencies=[Depends(rate_limit("admin_email_test", 10, 60))],
)
def admin_test_resend_email(
    payload: ResendTestRequest | None = Body(default=None),
    _admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    recipient = (
        str(payload.recipient_email) if payload and payload.recipient_email else None
    )
    result = send_resend_test_email(db, recipient_email=recipient)
    if not result.get("ok"):
        msg = result.get("message") or "Test email delivery failed."
        lower = msg.lower()
        if "http 401" in lower or "invalid api key" in lower:
            code = status.HTTP_401_UNAUTHORIZED
        elif "http 403" in lower or "domain not verified" in lower:
            code = status.HTTP_403_FORBIDDEN
        elif (
            "not configured" in lower
            or "valid" in lower
            or "placeholder" in lower
            or "gmail.com" in lower
        ):
            code = status.HTTP_400_BAD_REQUEST
        else:
            code = status.HTTP_502_BAD_GATEWAY
        raise HTTPException(status_code=code, detail=msg)
    return ResendTestResponse(**result)


@router.get(
    "/reports/all/zip",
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
def download_all_reports_zip(
    _admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    zip_bytes = build_all_reports_zip(db)
    return Response(
        content=zip_bytes,
        media_type="application/zip",
        headers={
            "Content-Disposition": 'attachment; filename="College_Team_Reports.zip"'
        },
    )


@router.get(
    "/reports/{report_name}",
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
def download_single_excel_report(
    report_name: str,
    _admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    if report_name not in REPORT_BUILDERS:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Unknown report '{report_name}'.",
        )
    xlsx_bytes = build_report_bytes(db, report_name)
    return Response(
        content=xlsx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": f'attachment; filename="{report_name}"'
        },
    )


@router.get("/server/status", response_model=ServerStatusResponse)
def admin_server_status(
    _admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    return get_server_status(db)


@router.post(
    "/server/start",
    response_model=ServerActionResponse,
    dependencies=[
        Depends(
            rate_limit(
                "admin_server_control",
                settings.RATE_LIMIT_ADMIN_SERVER_PER_MIN,
                60,
                key_by="user_or_ip",
            )
        )
    ],
)
def admin_server_start(
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    return trigger_server_start(db, admin)


@router.post(
    "/server/stop",
    response_model=ServerActionResponse,
    dependencies=[
        Depends(
            rate_limit(
                "admin_server_control",
                settings.RATE_LIMIT_ADMIN_SERVER_PER_MIN,
                60,
                key_by="user_or_ip",
            )
        )
    ],
)
def admin_server_stop(
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    return trigger_server_stop(db, admin)


@router.post(
    "/server/team-selection/start",
    response_model=ServerActionResponse,
    dependencies=[
        Depends(
            rate_limit(
                "admin_server_control",
                settings.RATE_LIMIT_ADMIN_SERVER_PER_MIN,
                60,
                key_by="user_or_ip",
            )
        )
    ],
)
def admin_team_selection_server_start(
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    return trigger_server_start(db, admin)


@router.post(
    "/server/team-selection/stop",
    response_model=ServerActionResponse,
    dependencies=[
        Depends(
            rate_limit(
                "admin_server_control",
                settings.RATE_LIMIT_ADMIN_SERVER_PER_MIN,
                60,
                key_by="user_or_ip",
            )
        )
    ],
)
def admin_team_selection_server_stop(
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    return trigger_server_stop(db, admin)


@router.post(
    "/server/faculty-selection/start",
    response_model=ServerActionResponse,
    dependencies=[
        Depends(
            rate_limit(
                "admin_server_control",
                settings.RATE_LIMIT_ADMIN_SERVER_PER_MIN,
                60,
                key_by="user_or_ip",
            )
        )
    ],
)
def admin_faculty_selection_server_start(
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    return trigger_faculty_server_start(db, admin)


@router.post(
    "/server/faculty-selection/stop",
    response_model=ServerActionResponse,
    dependencies=[
        Depends(
            rate_limit(
                "admin_server_control",
                settings.RATE_LIMIT_ADMIN_SERVER_PER_MIN,
                60,
                key_by="user_or_ip",
            )
        )
    ],
)
def admin_faculty_selection_server_stop(
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    return trigger_faculty_server_stop(db, admin)
