from __future__ import annotations

import json
import logging

from fastapi import HTTPException, status
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

logger = logging.getLogger(__name__)

from app.models import (
    Admin,
    EmailLog,
    Student,
    Team,
    TeamClearAuditLog,
    TeamCounter,
    TeamMember,
    TermsAcceptance,
)
from app.schemas import (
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
    CONFIRMATION_STATEMENT,
    GROUP_PREFIXES,
    get_group_for_section,
    names_match,
    resolve_student_group_display,
)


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

    return TeamResponse(
        id=team.id,
        team_number=team.team_number,
        group_name=team.group_name,
        team_size=team.team_size,
        leader_name=leader_member.student_name,
        leader_registration_number=leader_member.registration_number,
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
                cgpa=float(m.cgpa),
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
            joinedload(TeamMember.team).joinedload(Team.members),
            joinedload(TeamMember.team).joinedload(Team.terms_acceptance),
            joinedload(TeamMember.team).joinedload(Team.email_logs),
        )
        .populate_existing()
        .filter(TeamMember.student_id == student_id)
        .first()
    )
    return membership.team if membership is not None else None


def verify_member_eligibility(
    db: Session, current_student: Student, req: VerifyMemberRequest
) -> VerifyMemberResponse:
    if req.registration_number == current_student.registration_number:
        if not names_match(current_student.name, req.student_name):
            return VerifyMemberResponse(
                valid=False,
                message="Entered name does not match your college record.",
                registration_number=req.registration_number,
            )
        existing = (
            db.query(TeamMember)
            .filter(TeamMember.student_id == current_student.id)
            .first()
        )
        if existing is not None:
            return VerifyMemberResponse(
                valid=False,
                message="You are already registered in a submitted team.",
                registration_number=req.registration_number,
            )
        preloaded_group = resolve_student_group_display(
            current_student.group_name, current_student.section
        )
        return VerifyMemberResponse(
            valid=True,
            message="Team leader verified against college records.",
            registration_number=current_student.registration_number,
            student_name=current_student.name,
            preloaded_section=current_student.section,
            preloaded_group=preloaded_group,
            preloaded_gender=current_student.gender,
        )

    student = (
        db.query(Student)
        .filter(Student.registration_number == req.registration_number)
        .first()
    )
    if student is None or not names_match(student.name, req.student_name):
        return VerifyMemberResponse(
            valid=False,
            message="Registration number and student name do not match college records.",
            registration_number=req.registration_number,
        )

    existing_membership = (
        db.query(TeamMember).filter(TeamMember.student_id == student.id).first()
    )
    if existing_membership is not None:
        return VerifyMemberResponse(
            valid=False,
            message=f"Student {student.registration_number} is already part of another registered team.",
            registration_number=student.registration_number,
        )

    preloaded_group = resolve_student_group_display(
        student.group_name, student.section
    )
    if (
        req.expected_group
        and preloaded_group is not None
        and preloaded_group != req.expected_group
    ):
        sec_note = f" (Section {student.section})" if student.section else ""
        return VerifyMemberResponse(
            valid=False,
            message=(
                f"Student {student.registration_number} belongs to {preloaded_group}"
                f"{sec_note}, which conflicts with {req.expected_group}."
            ),
            registration_number=student.registration_number,
        )

    return VerifyMemberResponse(
        valid=True,
        message="Student verified and eligible to join the team.",
        registration_number=student.registration_number,
        student_name=student.name,
        preloaded_section=student.section,
        preloaded_group=preloaded_group,
        preloaded_gender=student.gender,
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
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    "The following registration numbers were not found in college records: "
                    + ", ".join(missing_regs)
                ),
            )

        # Validate each member against authoritative college record
        for idx, member in enumerate(req.members, start=1):
            db_student = students_by_reg[member.registration_number]
            if not names_match(db_student.name, member.student_name):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=(
                        f"Member {idx} ({member.registration_number}): name does not match college records."
                    ),
                )
            if db_student.gender and db_student.gender != member.gender:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=(
                        f"Member {idx} ({member.registration_number}): gender does not match college records."
                    ),
                )
            if db_student.section and db_student.section != member.section:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=(
                        f"Member {idx} ({member.registration_number}): section does not match college records "
                        f"(expected {db_student.section})."
                    ),
                )
            official_group = resolve_student_group_display(
                db_student.group_name, db_student.section
            )
            chosen_group = get_group_for_section(member.section)
            if official_group and official_group != chosen_group:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=(
                        f"Member {idx} ({member.registration_number}) belongs to {official_group} in college records "
                        f"and cannot select Section {member.section} ({chosen_group})."
                    ),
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
                detail=(
                    "One or more students are already registered in another team: "
                    + ", ".join(taken_regs)
                ),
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

        group_name = get_group_for_section(req.members[0].section)
        prefix = GROUP_PREFIXES[group_name]

        # Atomic counter lock inside the same DB transaction
        counter = (
            db.execute(
                select(TeamCounter)
                .where(TeamCounter.group_name == group_name)
                .with_for_update()
            )
            .scalars()
            .first()
        )
        if counter is None:
            counter = TeamCounter(group_name=group_name, prefix=prefix, last_number=0)
            db.add(counter)
            db.flush()
            counter = (
                db.execute(
                    select(TeamCounter)
                    .where(TeamCounter.group_name == group_name)
                    .with_for_update()
                )
                .scalars()
                .one()
            )

        counter.last_number += 1
        team_number = f"{counter.prefix}-{counter.last_number:03d}"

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
            db.add(
                TeamMember(
                    team_id=team.id,
                    student_id=db_student.id,
                    is_leader=(order == 1),
                    member_order=order,
                    student_name=db_student.name,
                    registration_number=db_student.registration_number,
                    gender=member.gender,
                    mobile_number=member.mobile_number,
                    email=member.email,
                    cgpa=member.cgpa,
                    section=member.section,
                    group_name=get_group_for_section(member.section),
                    github_url=member.github_url,
                    linkedin_url=member.linkedin_url,
                )
            )

        db.add(
            TermsAcceptance(
                team_id=team.id,
                leader_student_id=leader.id,
                accepted=True,
                confirmation_text=CONFIRMATION_STATEMENT,
                ip_address=client_ip,
            )
        )

        db.commit()
    except HTTPException:
        db.rollback()
        raise
    except IntegrityError as exc:
        db.rollback()
        err_msg = str(exc.orig or exc).lower()
        if "github" in err_msg:
            detail = "GitHub profile URL is already registered to another student."
        elif "linkedin" in err_msg:
            detail = "LinkedIn profile URL is already registered to another student."
        else:
            detail = "Registration conflict: one or more students are already assigned to a team."
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=detail,
        ) from exc
    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to submit team registration. No changes were saved.",
        ) from exc

    created_team = (
        db.query(Team)
        .options(joinedload(Team.members), joinedload(Team.terms_acceptance))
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

        # Lock group counter before deleting team so counter stays consistent
        counter = (
            db.execute(
                select(TeamCounter)
                .where(TeamCounter.group_name == group_name)
                .with_for_update()
            )
            .scalars()
            .first()
        )

        # Delete child rows in explicit FK dependency order without touching students
        db.execute(delete(EmailLog).where(EmailLog.team_id == team.id))
        db.execute(delete(TermsAcceptance).where(TermsAcceptance.team_id == team.id))
        db.execute(delete(TeamMember).where(TeamMember.team_id == team.id))
        db.execute(delete(Team).where(Team.id == team.id))
        db.flush()

        # Recompute counter last_number from highest remaining team number in this group
        if counter is not None:
            remaining_numbers = (
                db.execute(
                    select(Team.team_number).where(Team.group_name == group_name)
                )
                .scalars()
                .all()
            )
            max_num = 0
            for t_num in remaining_numbers:
                try:
                    max_num = max(max_num, int(str(t_num).rsplit("-", 1)[-1]))
                except ValueError:
                    continue
            counter.last_number = max_num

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
