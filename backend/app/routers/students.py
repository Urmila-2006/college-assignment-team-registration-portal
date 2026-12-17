from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session, joinedload

from app.config import get_settings
from app.database import get_db
from app.dependencies import get_current_student
from app.models import Student, TeamMember
from app.rate_limit import rate_limit
from app.schemas import StudentProfileResponse
from app.services.validation import format_cgpa_display, resolve_student_group_display

settings = get_settings()
router = APIRouter(prefix="/api/student", tags=["Student"])


@router.get(
    "/me",
    response_model=StudentProfileResponse,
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
def get_my_profile(
    student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    membership = (
        db.query(TeamMember)
        .options(joinedload(TeamMember.team))
        .filter(TeamMember.student_id == student.id)
        .first()
    )
    group_name = resolve_student_group_display(student.group_name, student.section)

    return StudentProfileResponse(
        id=student.id,
        registration_number=student.registration_number,
        name=student.name,
        is_password_set=student.is_password_set,
        gender=student.gender,
        mobile_number=student.mobile_number,
        email=student.email,
        cgpa=float(student.cgpa) if student.cgpa is not None else None,
        cgpa_display=format_cgpa_display(student.cgpa),
        branch=student.branch or "CSE",
        year=student.year or "III Year",
        section=student.section,
        group_name=group_name,
        has_submitted_team=membership is not None,
        team_number=membership.team.team_number if membership else None,
        is_team_leader=membership.is_leader if membership else False,
    )
