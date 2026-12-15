from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.dependencies import get_current_student
from app.models import Student, TeamMember
from app.schemas import StudentProfileResponse
from app.services.validation import resolve_student_group_display

router = APIRouter(prefix="/api/student", tags=["Student"])


@router.get("/me", response_model=StudentProfileResponse)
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
        section=student.section,
        group_name=group_name,
        has_submitted_team=membership is not None,
        team_number=membership.team.team_number if membership else None,
        is_team_leader=membership.is_leader if membership else False,
    )
