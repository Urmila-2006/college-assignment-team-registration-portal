from __future__ import annotations

from decimal import Decimal
import json
import logging

from fastapi import HTTPException, status
from sqlalchemy import delete, func, select, text
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session, joinedload

from app.cache import cache_delete

logger = logging.getLogger(__name__)

from app.models import (
    Admin,
    AllocationHistory,
    EmailLog,
    FacultyTeamAllocation,
    Student,
    Team,
    TeamClearAuditLog,
    TeamCounter,
    TeamMember,
    TermsAcceptance,
)
from app.schemas import (
    CheckContactRequest,
    CheckContactResponse,
    EmailDeliverySummary,
    EmailLogItem,
    TeamMemberResponse,
    TeamResponse,
    TeamSubmitRequest,
    TermsAcceptanceResponse,
    VerifyMemberRequest,
    VerifyMemberResponse,
)
from app.services.validation import (
    DUPLICATE_EMAIL_MESSAGE,
    DUPLICATE_MOBILE_MESSAGE,
    TEAM_BATCH_COUNTER_KEY,
    TEAM_BATCH_PREFIX,
    build_terms_confirmation_text,
    format_cgpa_display,
    get_group_for_section,
    normalize_email,
    normalize_mobile,
    normalize_reg_no,
    resolve_student_group_display,
    validate_cgpa_value,
)


def _highest_team_batch_seq(db: Session) -> int:
    """Return the highest numeric suffix currently used by 24CSE### teams."""
    numbers = db.execute(select(Team.team_number)).scalars().all()
    max_num = 0
    for t_num in numbers:
        val = str(t_num or "").strip().upper()
        if val.startswith(TEAM_BATCH_PREFIX):
            suffix = val[len(TEAM_BATCH_PREFIX) :]
            if suffix.isdigit():
                max_num = max(max_num, int(suffix))
    return max_num


def serialize_team(team: Team) -> TeamResponse:
    members_sorted = sorted(team.members, key=lambda m: m.member_order)
    leader_member = next((m for m in members_sorted if m.is_leader), members_sorted[0])
    terms_resp = None
    if team.terms_acceptance is not None:
        terms_resp = TermsAcceptanceResponse(
            accepted=team.terms_acceptance.accepted,
            confirmation_text=team.terms_acceptance.confirmation_text,
            accepted_at=team.terms_acceptance.accepted_at,
        )

    logs_sorted = sorted(getattr(team, "email_logs", []) or [], key=lambda l: l.id)
    email_log_items = [
        EmailLogItem(
            id=l.id,
            team_id=l.team_id,
            team_number=team.team_number,
            team_member_id=l.team_member_id,
            recipient_name=l.recipient_name,
            recipient_email=l.recipient_email,
            subject=l.subject,
            status=l.status,
            attempts=l.attempts,
            error_message=l.error_message,
            sent_at=l.sent_at,
            updated_at=l.updated_at,
        )
        for l in logs_sorted
    ]
    email_summary = EmailDeliverySummary(
        total_recipients=len(email_log_items),
        sent_count=sum(1 for l in email_log_items if l.status == "SENT"),
        failed_count=sum(1 for l in email_log_items if l.status == "FAILED"),
        pending_count=sum(1 for l in email_log_items if l.status == "PENDING"),
    )

    alloc = getattr(team, "faculty_allocation", None)
    alloc_faculty = getattr(alloc, "faculty", None) if alloc is not None else None

    return TeamResponse(
        id=team.id,
        team_number=team.team_number,
        group_name=team.group_name,
        team_size=team.team_size,
        leader_name=leader_member.student_name,
        leader_registration_number=leader_member.registration_number,
        allocated_faculty_id=alloc_faculty.id if alloc_faculty else None,
        allocated_faculty_name=alloc_faculty.name if alloc_faculty else None,
        allocated_faculty_code=alloc_faculty.faculty_code if alloc_faculty else None,
        is_locked=team.is_locked,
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
                branch=(m.student.branch if getattr(m, "student", None) and m.student.branch else "CSE"),
                year=(m.student.year if getattr(m, "student", None) and m.student.year else "III Year"),
                section=m.section,
                group_name=m.group_name,
                github_url=m.github_url,
                linkedin_url=m.linkedin_url,
            )
            for m in members_sorted
        ],
        terms_acceptance=terms_resp,
        email_logs=email_log_items,
        email_summary=email_summary,
    )


def get_student_team(db: Session, student_id: int) -> Team | None:
    membership = (
        db.query(TeamMember)
        .options(
            joinedload(TeamMember.team).joinedload(Team.members).joinedload(TeamMember.student),
            joinedload(TeamMember.team).joinedload(Team.terms_acceptance),
            joinedload(TeamMember.team).joinedload(Team.email_logs),
            joinedload(TeamMember.team).joinedload(Team.faculty_allocation).joinedload(FacultyTeamAllocation.faculty),
        )
        .populate_existing()
        .filter(TeamMember.student_id == student_id)
        .first()
    )
    return membership.team if membership is not None else None


VALID_GENDERS = ("Male", "Female")
NOT_FOUND_MESSAGE = (
    "Student registration number not found. Please enter a valid III CSE student registration number."
)
ALREADY_REGISTERED_MESSAGE = (
    "Member is already registered. Please select another member."
)


def find_contact_conflicts(
    db: Session,
    *,
    email: str | None = None,
    mobile_number: str | None = None,
    exclude_student_id: int | None = None,
) -> tuple[bool, bool]:
    """Return (email_conflict, mobile_conflict) across all teams and students."""
    email_conflict = False
    mobile_conflict = False

    norm_email = normalize_email(email)
    if norm_email:
        # Match functional lower(email) index directly (values are stored trimmed & lowercased)
        tm_email_query = select(TeamMember.id).where(
            func.lower(TeamMember.email) == norm_email
        )
        st_email_query = select(Student.id).where(
            Student.email.isnot(None),
            func.lower(Student.email) == norm_email,
        )
        if exclude_student_id is not None:
            tm_email_query = tm_email_query.where(TeamMember.student_id != exclude_student_id)
            st_email_query = st_email_query.where(Student.id != exclude_student_id)
        email_conflict = (
            db.execute(tm_email_query.limit(1)).scalar_one_or_none() is not None
            or db.execute(st_email_query.limit(1)).scalar_one_or_none() is not None
        )

    norm_mobile = normalize_mobile(mobile_number)
    if norm_mobile:
        tm_mobile_query = select(TeamMember.id).where(
            TeamMember.mobile_number == norm_mobile
        )
        st_mobile_query = select(Student.id).where(
            Student.mobile_number.isnot(None),
            Student.mobile_number == norm_mobile,
        )
        if exclude_student_id is not None:
            tm_mobile_query = tm_mobile_query.where(TeamMember.student_id != exclude_student_id)
            st_mobile_query = st_mobile_query.where(Student.id != exclude_student_id)
        mobile_conflict = (
            db.execute(tm_mobile_query.limit(1)).scalar_one_or_none() is not None
            or db.execute(st_mobile_query.limit(1)).scalar_one_or_none() is not None
        )

    return email_conflict, mobile_conflict


def check_contact_uniqueness(db: Session, req: CheckContactRequest) -> CheckContactResponse:
    exclude_student_id: int | None = None
    if req.registration_number:
        matched = (
            db.query(Student.id)
            .filter(Student.registration_number == normalize_reg_no(req.registration_number))
            .first()
        )
        if matched is not None:
            exclude_student_id = matched[0]

    email_conflict, mobile_conflict = find_contact_conflicts(
        db,
        email=req.email,
        mobile_number=req.mobile_number,
        exclude_student_id=exclude_student_id,
    )
    return CheckContactResponse(
        email_available=not email_conflict,
        email_message=DUPLICATE_EMAIL_MESSAGE if email_conflict else None,
        mobile_available=not mobile_conflict,
        mobile_message=DUPLICATE_MOBILE_MESSAGE if mobile_conflict else None,
    )


def verify_member_eligibility(
    db: Session, current_student: Student, req: VerifyMemberRequest
) -> VerifyMemberResponse:
    student = (
        db.query(Student)
        .filter(Student.registration_number == req.registration_number)
        .first()
    )
    if student is None:
        return VerifyMemberResponse(
            valid=False,
            message=NOT_FOUND_MESSAGE,
            registration_number=req.registration_number,
            not_found=True,
        )

    existing_membership = (
        db.query(TeamMember).filter(TeamMember.student_id == student.id).first()
    )
    if existing_membership is not None:
        return VerifyMemberResponse(
            valid=False,
            message=ALREADY_REGISTERED_MESSAGE,
            registration_number=student.registration_number,
            already_registered=True,
        )

    preloaded_group = resolve_student_group_display(
        student.group_name, student.section
    )
    is_self = student.id == current_student.id

    return VerifyMemberResponse(
        valid=True,
        message=(
            "Team leader verified against college records."
            if is_self
            else "Student verified and eligible to join the team."
        ),
        registration_number=student.registration_number,
        student_name=student.name,
        preloaded_section=student.section,
        preloaded_group=preloaded_group,
        preloaded_gender=student.gender,
        preloaded_cgpa=float(student.cgpa) if student.cgpa is not None else None,
        preloaded_cgpa_display=format_cgpa_display(student.cgpa),
        preloaded_branch=student.branch or "CSE",
        preloaded_year=student.year or "III Year",
    )


def submit_team(
    db: Session,
    leader: Student,
    req: TeamSubmitRequest,
    client_ip: str | None = None,
) -> Team:
    if req.members[0].registration_number != leader.registration_number:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Team Member 1 must be the logged-in team leader.",
        )

    reg_numbers = [m.registration_number for m in req.members]

    try:
        # Lock all matching student rows in deterministic order to prevent races/deadlocks
        locked_students = (
            db.execute(
                select(Student)
                .where(Student.registration_number.in_(reg_numbers))
                .order_by(Student.id)
                .with_for_update()
            )
            .scalars()
            .all()
        )
        students_by_reg = {s.registration_number: s for s in locked_students}

        missing_regs = [r for r in reg_numbers if r not in students_by_reg]
        if missing_regs:
            detail_msg = (
                NOT_FOUND_MESSAGE
                if len(missing_regs) == 1
                else f"{NOT_FOUND_MESSAGE} Invalid: {', '.join(missing_regs)}"
            )
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=detail_msg,
            )

        # Always resolve authoritative student identity (name, gender, section & CGPA) from DB records
        resolved_sections: dict[str, str] = {}
        resolved_cgpas: dict[str, Decimal | None] = {}
        for idx, member in enumerate(req.members, start=1):
            db_student = students_by_reg[member.registration_number]
            if db_student.gender not in VALID_GENDERS:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=(
                        f"Member {idx} ({member.registration_number}) is missing an official gender in college records."
                    ),
                )
            if db_student.section and member.section and db_student.section != member.section:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=(
                        f"Member {idx} ({member.registration_number}): section does not match college records "
                        f"(expected {db_student.section})."
                    ),
                )
            effective_section = db_student.section or member.section
            if not effective_section:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=(
                        f"Member {idx} ({member.registration_number}) is missing a section (A1-A6)."
                    ),
                )
            if not db_student.section:
                official_group = resolve_student_group_display(
                    db_student.group_name, db_student.section
                )
                chosen_group = get_group_for_section(effective_section)
                if official_group and official_group != chosen_group:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=(
                            f"Member {idx} ({member.registration_number}) belongs to {official_group} in college records "
                            f"and cannot select Section {effective_section}."
                        ),
                    )
            resolved_sections[member.registration_number] = effective_section

            if db_student.cgpa is not None:
                official_cgpa = validate_cgpa_value(db_student.cgpa)
                if member.cgpa is not None:
                    submitted_cgpa = validate_cgpa_value(member.cgpa)
                    if abs(submitted_cgpa - official_cgpa) > Decimal("0.0001"):
                        raise HTTPException(
                            status_code=status.HTTP_400_BAD_REQUEST,
                            detail=(
                                f"Member {idx} ({member.registration_number}): CGPA is read-only "
                                f"and must match college records ({format_cgpa_display(official_cgpa)})."
                            ),
                        )
                resolved_cgpas[member.registration_number] = official_cgpa
            else:
                resolved_cgpas[member.registration_number] = (
                    validate_cgpa_value(member.cgpa) if member.cgpa is not None else None
                )

        student_ids = [students_by_reg[r].id for r in reg_numbers]
        existing_memberships = (
            db.execute(
                select(TeamMember).where(TeamMember.student_id.in_(student_ids))
            )
            .scalars()
            .all()
        )
        if existing_memberships:
            taken_regs = sorted({m.registration_number for m in existing_memberships})
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"{ALREADY_REGISTERED_MESSAGE} ({', '.join(taken_regs)})",
            )

        # Normalize & validate uniqueness of email and mobile across team and database
        normalized_emails = [normalize_email(m.email) for m in req.members]
        normalized_mobiles = [normalize_mobile(m.mobile_number) for m in req.members]
        if len(set(normalized_emails)) != len(normalized_emails):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=DUPLICATE_EMAIL_MESSAGE,
            )
        if len(set(normalized_mobiles)) != len(normalized_mobiles):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=DUPLICATE_MOBILE_MESSAGE,
            )

        for member, norm_email, norm_mobile in zip(
            req.members, normalized_emails, normalized_mobiles
        ):
            db_student = students_by_reg[member.registration_number]
            email_conflict, mobile_conflict = find_contact_conflicts(
                db,
                email=norm_email,
                mobile_number=norm_mobile,
                exclude_student_id=db_student.id,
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

        github_urls = [m.github_url.lower() for m in req.members if m.github_url]
        if github_urls:
            dup_github = (
                db.execute(
                    select(TeamMember).where(
                        func.lower(TeamMember.github_url).in_(github_urls)
                    )
                )
                .scalars()
                .all()
            )
            if dup_github:
                taken = ", ".join(sorted({m.github_url for m in dup_github}))
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"GitHub profile URL is already registered to another student: {taken}",
                )

        linkedin_urls = [m.linkedin_url.lower() for m in req.members if m.linkedin_url]
        if linkedin_urls:
            dup_linkedin = (
                db.execute(
                    select(TeamMember).where(
                        func.lower(TeamMember.linkedin_url).in_(linkedin_urls)
                    )
                )
                .scalars()
                .all()
            )
            if dup_linkedin:
                taken = ", ".join(sorted({m.linkedin_url for m in dup_linkedin}))
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"LinkedIn profile URL is already registered to another student: {taken}",
                )

        group_name = get_group_for_section(resolved_sections[req.members[0].registration_number])

        # Atomic SQL increment inside transaction (24CSE001 series)
        inc_row = db.execute(
            text(
                "UPDATE team_counters "
                "SET last_number = last_number + 1 "
                "WHERE group_name = :k "
                "RETURNING prefix, last_number"
            ),
            {"k": TEAM_BATCH_COUNTER_KEY},
        ).first()

        if inc_row is None:
            counter = TeamCounter(
                group_name=TEAM_BATCH_COUNTER_KEY,
                prefix=TEAM_BATCH_PREFIX,
                last_number=_highest_team_batch_seq(db) + 1,
            )
            db.add(counter)
            db.flush()
            team_number = f"{counter.prefix}{counter.last_number:03d}"
        else:
            team_number = f"{inc_row[0]}{int(inc_row[1]):03d}"

        team = Team(
            team_number=team_number,
            group_name=group_name,
            team_size=req.team_size,
            leader_student_id=leader.id,
            is_locked=True,
        )
        db.add(team)
        db.flush()

        for order, member in enumerate(req.members, start=1):
            db_student = students_by_reg[member.registration_number]
            member_section = resolved_sections[member.registration_number]
            norm_mobile = normalize_mobile(member.mobile_number)
            norm_email = normalize_email(member.email)

            # Synchronize registered contact details to the master Student record (keep authoritative DB CGPA intact)
            db_student.mobile_number = norm_mobile
            db_student.email = norm_email
            member_cgpa = resolved_cgpas[member.registration_number]

            db.add(
                TeamMember(
                    team_id=team.id,
                    student_id=db_student.id,
                    is_leader=(order == 1),
                    member_order=order,
                    student_name=db_student.name,
                    registration_number=db_student.registration_number,
                    gender=db_student.gender,
                    mobile_number=norm_mobile,
                    email=norm_email,
                    cgpa=member_cgpa,
                    section=member_section,
                    group_name=get_group_for_section(member_section),
                    github_url=member.github_url,
                    linkedin_url=member.linkedin_url,
                )
            )

        db.add(
            TermsAcceptance(
                team_id=team.id,
                leader_student_id=leader.id,
                accepted=True,
                confirmation_text=build_terms_confirmation_text(req.team_size),
                ip_address=client_ip,
            )
        )

        db.commit()
        cache_delete("admin:stats:v1", "faculty:dashboard:v1")
    except HTTPException:
        db.rollback()
        raise
    except IntegrityError as exc:
        db.rollback()
        err_msg = str(exc.orig or exc).lower()
        if "email" in err_msg:
            detail = DUPLICATE_EMAIL_MESSAGE
        elif "mobile" in err_msg:
            detail = DUPLICATE_MOBILE_MESSAGE
        elif "github" in err_msg:
            detail = "GitHub profile URL is already registered to another student."
        elif "linkedin" in err_msg:
            detail = "LinkedIn profile URL is already registered to another student."
        else:
            detail = ALREADY_REGISTERED_MESSAGE
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=detail,
        ) from exc
    except OperationalError as exc:
        db.rollback()
        logger.warning("Database concurrency lock during team submission: %s", type(exc).__name__)
        # Re-check whether a competing transaction already claimed one of the members
        try:
            taken = (
                db.execute(
                    select(TeamMember.registration_number).where(
                        TeamMember.registration_number.in_(reg_numbers)
                    )
                )
                .scalars()
                .all()
            )
            if taken:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"{ALREADY_REGISTERED_MESSAGE} ({', '.join(sorted(set(taken)))})",
                ) from exc
        except HTTPException:
            raise
        except Exception:
            pass
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The registration service is experiencing high concurrent load. Please retry in a moment.",
        ) from exc
    except Exception as exc:
        db.rollback()
        logger.exception("Unexpected error during team submission: %s", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to submit team registration. No changes were saved.",
        ) from exc

    created_team = (
        db.query(Team)
        .options(
            joinedload(Team.members).joinedload(TeamMember.student),
            joinedload(Team.terms_acceptance),
        )
        .filter(Team.id == team.id)
        .one()
    )
    return created_team


def clear_team_registration(
    db: Session, team_id: int, admin: Admin, reason: str | None = None
) -> dict:
    """Clear an active team registration in one transaction while preserving Student rows."""
    try:
        # Lock Team row alone first (PostgreSQL forbids FOR UPDATE with LEFT OUTER JOIN)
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

        members_sorted = (
            db.execute(
                select(TeamMember)
                .where(TeamMember.team_id == team.id)
                .order_by(TeamMember.member_order.asc())
                .with_for_update()
            )
            .scalars()
            .all()
        )

        team_number = team.team_number
        group_name = team.group_name
        team_size = team.team_size
        released_regs = [m.registration_number for m in members_sorted]
        snapshot = json.dumps(
            [
                {
                    "registration_number": m.registration_number,
                    "student_name": m.student_name,
                    "section": m.section,
                    "is_leader": m.is_leader,
                }
                for m in members_sorted
            ]
        )

        # Lock unified 24CSE batch counter before deleting team so counter stays consistent
        counter = (
            db.execute(
                select(TeamCounter)
                .where(TeamCounter.group_name == TEAM_BATCH_COUNTER_KEY)
                .with_for_update()
            )
            .scalars()
            .first()
        )

        # Release synced contact fields on cleared students so they revert to Not Registered (—)
        released_ids = [m.student_id for m in members_sorted]
        if released_ids:
            released_students = (
                db.execute(
                    select(Student).where(Student.id.in_(released_ids)).with_for_update()
                )
                .scalars()
                .all()
            )
            members_by_student_id = {m.student_id: m for m in members_sorted}
            for st in released_students:
                tm = members_by_student_id.get(st.id)
                if tm is not None:
                    if st.email and normalize_email(st.email) == normalize_email(tm.email):
                        st.email = None
                    if st.mobile_number and normalize_mobile(st.mobile_number) == normalize_mobile(tm.mobile_number):
                        st.mobile_number = None

        # Release any faculty team allocation while preserving audit history snapshot
        existing_alloc = (
            db.execute(
                select(FacultyTeamAllocation)
                .where(FacultyTeamAllocation.team_id == team.id)
                .with_for_update()
            )
            .scalars()
            .first()
        )
        if existing_alloc is not None:
            db.add(
                AllocationHistory(
                    team_id=None,
                    team_number=team_number,
                    previous_faculty_id=existing_alloc.faculty_id,
                    new_faculty_id=None,
                    action="UNALLOCATE",
                    reason=f"Team {team_number} cleared by admin ({admin.username}).",
                    changed_by=admin.username,
                )
            )
            db.execute(
                delete(FacultyTeamAllocation).where(
                    FacultyTeamAllocation.team_id == team.id
                )
            )

        # Delete child rows in explicit FK dependency order without deleting students
        db.execute(delete(EmailLog).where(EmailLog.team_id == team.id))
        db.execute(delete(TermsAcceptance).where(TermsAcceptance.team_id == team.id))
        db.execute(delete(TeamMember).where(TeamMember.team_id == team.id))
        db.execute(delete(Team).where(Team.id == team.id))
        db.flush()

        # Recompute counter last_number from highest remaining 24CSE### team number
        if counter is not None:
            counter.last_number = _highest_team_batch_seq(db)

        db.add(
            TeamClearAuditLog(
                admin_id=admin.id,
                admin_username=admin.username,
                previous_team_number=team_number,
                group_name=group_name,
                team_size=team_size,
                members_snapshot=snapshot,
                reason=(reason or "").strip() or None,
            )
        )
        db.commit()
        cache_delete("admin:stats:v1", "faculty:dashboard:v1")
    except HTTPException:
        db.rollback()
        raise
    except Exception as exc:
        db.rollback()
        logger.exception("Failed to clear team registration %s", team_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to clear team registration: {type(exc).__name__}",
        ) from exc

    return {
        "cleared_team_number": team_number,
        "group_name": group_name,
        "released_students": released_regs,
        "message": (
            f"Team {team_number} has been cleared. All {len(released_regs)} student(s) "
            "are now Not Registered and available to form a new team."
        ),
    }


def clear_all_team_registrations(
    db: Session,
    admin: Admin,
    reason: str | None = None,
) -> dict:
    """Transactionally clear all team registrations and faculty allocations while preserving student & faculty records."""
    try:
        teams = (
            db.execute(select(Team).order_by(Team.id.asc()).with_for_update())
            .scalars()
            .all()
        )
        if not teams:
            db.rollback()
            return {
                "cleared_teams_count": 0,
                "cleared_allocations_count": 0,
                "released_students_count": 0,
                "message": "There are currently no registered teams to clear.",
            }

        members = (
            db.execute(
                select(TeamMember)
                .order_by(TeamMember.team_id.asc(), TeamMember.member_order.asc())
                .with_for_update()
            )
            .scalars()
            .all()
        )
        members_by_team: dict[int, list[TeamMember]] = {}
        for m in members:
            members_by_team.setdefault(m.team_id, []).append(m)

        # Lock unified 24CSE batch counter
        counter = (
            db.execute(
                select(TeamCounter)
                .where(TeamCounter.group_name == TEAM_BATCH_COUNTER_KEY)
                .with_for_update()
            )
            .scalars()
            .first()
        )

        # Reset synced contact fields on cleared students while keeping student master records intact
        released_ids = [m.student_id for m in members]
        if released_ids:
            released_students = (
                db.execute(
                    select(Student).where(Student.id.in_(released_ids)).with_for_update()
                )
                .scalars()
                .all()
            )
            members_by_student_id = {m.student_id: m for m in members}
            for st in released_students:
                tm = members_by_student_id.get(st.id)
                if tm is not None:
                    if st.email and normalize_email(st.email) == normalize_email(tm.email):
                        st.email = None
                    if (
                        st.mobile_number
                        and normalize_mobile(st.mobile_number)
                        == normalize_mobile(tm.mobile_number)
                    ):
                        st.mobile_number = None

        # Record allocation history and audit logs before deleting rows
        allocations = (
            db.execute(select(FacultyTeamAllocation).with_for_update())
            .scalars()
            .all()
        )
        team_number_by_id = {t.id: t.team_number for t in teams}
        for alloc in allocations:
            t_num = team_number_by_id.get(alloc.team_id, str(alloc.team_id))
            db.add(
                AllocationHistory(
                    team_id=None,
                    team_number=t_num,
                    previous_faculty_id=alloc.faculty_id,
                    new_faculty_id=None,
                    action="UNALLOCATE",
                    reason=(reason or "").strip()
                    or f"All teams cleared by admin ({admin.username}).",
                    changed_by=admin.username,
                )
            )

        for t in teams:
            t_members = members_by_team.get(t.id, [])
            snapshot = json.dumps(
                [
                    {
                        "registration_number": m.registration_number,
                        "student_name": m.student_name,
                        "section": m.section,
                        "is_leader": m.is_leader,
                    }
                    for m in t_members
                ]
            )
            db.add(
                TeamClearAuditLog(
                    admin_id=admin.id,
                    admin_username=admin.username,
                    previous_team_number=t.team_number,
                    group_name=t.group_name,
                    team_size=t.team_size,
                    members_snapshot=snapshot,
                    reason=(reason or "").strip() or "Clear All Teams",
                )
            )

        # Delete child rows in explicit FK dependency order without deleting students or faculties
        db.execute(delete(FacultyTeamAllocation))
        db.execute(delete(EmailLog))
        db.execute(delete(TermsAcceptance))
        db.execute(delete(TeamMember))
        db.execute(delete(Team))
        db.flush()

        if counter is not None:
            counter.last_number = 0

        db.commit()
        cache_delete("admin:stats:v1", "faculty:dashboard:v1")
    except HTTPException:
        db.rollback()
        raise
    except Exception as exc:
        db.rollback()
        logger.exception("Failed to clear all team registrations")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to clear all teams: {type(exc).__name__}",
        ) from exc

    return {
        "cleared_teams_count": len(teams),
        "cleared_allocations_count": len(allocations),
        "released_students_count": len(released_ids),
        "message": (
            f"Successfully cleared {len(teams)} team(s) and released {len(released_ids)} student(s) "
            "for fresh team registration."
        ),
    }
