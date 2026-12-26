import logging

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.dependencies import get_current_student
from app.models import Student
from app.rate_limit import rate_limit
from app.schemas import (
    CheckContactRequest,
    CheckContactResponse,
    StudentFacultyGuideSelectRequest,
    StudentFacultyGuideSelectResponse,
    StudentFacultyGuideStatusResponse,
    TeamResponse,
    TeamSubmitRequest,
    VerifyMemberRequest,
    VerifyMemberResponse,
)
from app.services.email_service import (
    dispatch_faculty_allocation_emails_background,
    dispatch_team_confirmation_emails_background,
    ensure_team_email_logs,
)
from app.services.faculty_service import (
    get_student_faculty_guide_status,
    select_student_faculty_guide,
)
from app.services.team_service import (
    check_contact_uniqueness,
    get_student_team,
    serialize_team,
    submit_team,
    verify_member_eligibility,
)

logger = logging.getLogger(__name__)
settings = get_settings()
router = APIRouter(prefix="/api/teams", tags=["Teams"])


@router.post(
    "/verify-member",
    response_model=VerifyMemberResponse,
    dependencies=[
        Depends(
            rate_limit(
                "student_lookup",
                settings.RATE_LIMIT_LOOKUP_PER_MIN,
                60,
                key_by="user_or_ip",
            )
        )
    ],
)
def verify_member(
    payload: VerifyMemberRequest,
    student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    if get_student_team(db, student.id) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Your team registration is already submitted and locked.",
        )
    return verify_member_eligibility(db, student, payload)


@router.post(
    "/check-contact",
    response_model=CheckContactResponse,
    dependencies=[
        Depends(
            rate_limit(
                "student_lookup",
                settings.RATE_LIMIT_LOOKUP_PER_MIN,
                60,
                key_by="user_or_ip",
            )
        )
    ],
)
def check_contact(
    payload: CheckContactRequest,
    _student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    return check_contact_uniqueness(db, payload)


@router.post(
    "/submit",
    response_model=TeamResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[
        Depends(
            rate_limit(
                "submit_team",
                settings.RATE_LIMIT_SUBMIT_TEAM_PER_MIN,
                60,
                key_by="user_or_ip",
            )
        )
    ],
)
def submit_team_registration(
    payload: TeamSubmitRequest,
    request: Request,
    student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    if get_student_team(db, student.id) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You are already registered in a submitted team. Registrations cannot be edited.",
        )
    client_ip = request.client.host if request.client else None
    team = submit_team(db, student, payload, client_ip=client_ip)
    try:
        created_logs = ensure_team_email_logs(db, team)
        if created_logs:
            team.email_logs = created_logs
        dispatch_team_confirmation_emails_background(team.id)
    except Exception:
        logger.exception("Failed while initializing email logs for team %s", team.id)
    return serialize_team(team)


@router.get(
    "/my-team",
    response_model=TeamResponse,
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
def get_my_team(
    student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    team = get_student_team(db, student.id)
    if team is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No submitted team found for your account.",
        )
    return serialize_team(team)


@router.get(
    "/faculty-guide",
    response_model=StudentFacultyGuideStatusResponse,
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
def get_faculty_guide_status(
    student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    return get_student_faculty_guide_status(db, student)


@router.post(
    "/faculty-guide",
    response_model=StudentFacultyGuideSelectResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[
        Depends(
            rate_limit(
                "faculty_guide_select",
                settings.RATE_LIMIT_SUBMIT_TEAM_PER_MIN,
                60,
                key_by="user_or_ip",
            )
        )
    ],
)
def submit_faculty_guide_selection(
    payload: StudentFacultyGuideSelectRequest,
    student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    res = select_student_faculty_guide(db, student, payload.faculty_id)
    try:
        team = get_student_team(db, student.id)
        if team is not None:
            dispatch_faculty_allocation_emails_background(
                team.id, res.selection.faculty_name
            )
    except Exception:
        logger.exception("Failed to enqueue faculty allocation email")
    return res
