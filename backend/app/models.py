from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Student(Base):
    __tablename__ = "students"
    __table_args__ = (
        CheckConstraint(
            "gender IS NULL OR gender IN ('Male', 'Female')",
            name="ck_students_gender",
        ),
        CheckConstraint(
            "section IS NULL OR section IN ('A1', 'A2', 'A3', 'A4', 'A5', 'A6')",
            name="ck_students_section",
        ),
        CheckConstraint(
            "group_name IS NULL OR group_name IN ('A', 'B')",
            name="ck_students_group_name",
        ),
        CheckConstraint(
            "cgpa IS NULL OR (cgpa >= 0 AND cgpa <= 10)",
            name="ck_students_cgpa",
        ),
        Index(
            "uq_students_email_lower_not_null",
            text("lower(email)"),
            unique=True,
            postgresql_where=text("email IS NOT NULL AND email <> ''"),
            sqlite_where=text("email IS NOT NULL AND email <> ''"),
        ),
        Index(
            "uq_students_mobile_not_null",
            "mobile_number",
            unique=True,
            postgresql_where=text("mobile_number IS NOT NULL AND mobile_number <> ''"),
            sqlite_where=text("mobile_number IS NOT NULL AND mobile_number <> ''"),
        ),
        Index("ix_students_section_reg", "section", "registration_number"),
        Index("ix_students_name_lower", text("lower(name)")),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    registration_number: Mapped[str] = mapped_column(
        String(32), unique=True, nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    date_of_birth: Mapped[date] = mapped_column(Date, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    is_password_set: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    gender: Mapped[str | None] = mapped_column(String(10), nullable=True)
    mobile_number: Mapped[str | None] = mapped_column(String(20), nullable=True)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    cgpa: Mapped[Decimal | None] = mapped_column(Numeric(6, 4), nullable=True)
    branch: Mapped[str | None] = mapped_column(String(40), nullable=True)
    year: Mapped[str | None] = mapped_column(String(20), nullable=True)
    section: Mapped[str | None] = mapped_column(String(10), nullable=True, index=True)
    group_name: Mapped[str | None] = mapped_column(String(10), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    team_membership: Mapped["TeamMember | None"] = relationship(
        back_populates="student", uselist=False
    )
    led_team: Mapped["Team | None"] = relationship(
        back_populates="leader", uselist=False
    )


class Team(Base):
    __tablename__ = "teams"
    __table_args__ = (
        CheckConstraint(
            "group_name IN ('Group A', 'Group B')",
            name="ck_teams_group_name",
        ),
        CheckConstraint(
            "team_size BETWEEN 2 AND 4",
            name="ck_teams_team_size",
        ),
        Index("ix_teams_group_size", "group_name", "team_size"),
        Index("ix_teams_submitted_at", "submitted_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    team_number: Mapped[str] = mapped_column(
        String(20), unique=True, nullable=False, index=True
    )
    group_name: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    team_size: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    leader_student_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("students.id", ondelete="RESTRICT"),
        unique=True,
        nullable=False,
    )
    is_locked: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    leader: Mapped["Student"] = relationship(back_populates="led_team")
    members: Mapped[list["TeamMember"]] = relationship(
        back_populates="team",
        cascade="all, delete-orphan",
        order_by="TeamMember.member_order",
    )
    terms_acceptance: Mapped["TermsAcceptance | None"] = relationship(
        back_populates="team", uselist=False, cascade="all, delete-orphan"
    )
    email_logs: Mapped[list["EmailLog"]] = relationship(
        back_populates="team",
        cascade="all, delete-orphan",
        order_by="EmailLog.id",
    )
    faculty_allocation: Mapped["FacultyTeamAllocation | None"] = relationship(
        back_populates="team", uselist=False, cascade="all, delete-orphan"
    )


class TeamMember(Base):
    __tablename__ = "team_members"
    __table_args__ = (
        UniqueConstraint("team_id", "member_order", name="uq_team_member_order"),
        CheckConstraint("gender IN ('Male', 'Female')", name="ck_team_members_gender"),
        CheckConstraint(
            "section IN ('A1', 'A2', 'A3', 'A4', 'A5', 'A6')",
            name="ck_team_members_section",
        ),
        CheckConstraint(
            "group_name IN ('Group A', 'Group B')",
            name="ck_team_members_group_name",
        ),
        CheckConstraint(
            "cgpa IS NULL OR (cgpa >= 0 AND cgpa <= 10)",
            name="ck_team_members_cgpa",
        ),
        CheckConstraint(
            "member_order BETWEEN 1 AND 4",
            name="ck_team_members_order",
        ),
        Index("uq_team_members_github_url_lower", text("lower(github_url)"), unique=True),
        Index("uq_team_members_linkedin_url_lower", text("lower(linkedin_url)"), unique=True),
        Index("uq_team_members_email_lower", text("lower(email)"), unique=True),
        Index("uq_team_members_mobile_number", "mobile_number", unique=True),
        Index("ix_team_members_section_team_id", "section", "team_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    team_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("teams.id", ondelete="CASCADE"), nullable=False, index=True
    )
    student_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("students.id", ondelete="RESTRICT"),
        unique=True,
        nullable=False,
        index=True,
    )
    is_leader: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    member_order: Mapped[int] = mapped_column(Integer, nullable=False)
    student_name: Mapped[str] = mapped_column(String(150), nullable=False)
    registration_number: Mapped[str] = mapped_column(
        String(32), unique=True, nullable=False, index=True
    )
    gender: Mapped[str] = mapped_column(String(10), nullable=False)
    mobile_number: Mapped[str] = mapped_column(String(20), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    cgpa: Mapped[Decimal | None] = mapped_column(Numeric(6, 4), nullable=True)
    section: Mapped[str] = mapped_column(String(10), nullable=False, index=True)
    group_name: Mapped[str] = mapped_column(String(20), nullable=False)
    github_url: Mapped[str] = mapped_column(String(500), nullable=False)
    linkedin_url: Mapped[str] = mapped_column(String(500), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    team: Mapped["Team"] = relationship(back_populates="members")
    student: Mapped["Student"] = relationship(back_populates="team_membership")


class TeamCounter(Base):
    __tablename__ = "team_counters"
    __table_args__ = (
        CheckConstraint("last_number >= 0", name="ck_team_counters_non_negative"),
    )

    group_name: Mapped[str] = mapped_column(String(20), primary_key=True)
    prefix: Mapped[str] = mapped_column(String(10), nullable=False)
    last_number: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class Admin(Base):
    __tablename__ = "admins"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    username: Mapped[str] = mapped_column(
        String(80), unique=True, nullable=False, index=True
    )
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class TermsAcceptance(Base):
    __tablename__ = "terms_acceptance"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    team_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("teams.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    leader_student_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("students.id", ondelete="RESTRICT"), nullable=False
    )
    accepted: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    confirmation_text: Mapped[str] = mapped_column(Text, nullable=False)
    accepted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)

    team: Mapped["Team"] = relationship(back_populates="terms_acceptance")


class EmailLog(Base):
    __tablename__ = "email_logs"
    __table_args__ = (
        UniqueConstraint(
            "team_id", "recipient_email", name="uq_email_logs_team_recipient"
        ),
        CheckConstraint(
            "status IN ('PENDING', 'SENDING', 'ACCEPTED', 'DELIVERED', 'SENT', 'FAILED')",
            name="ck_email_logs_status",
        ),
        Index("ix_email_logs_status_updated_at", "status", "updated_at"),
        Index("ix_email_logs_team_status", "team_id", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    team_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("teams.id", ondelete="CASCADE"), nullable=False, index=True
    )
    team_member_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("team_members.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    recipient_name: Mapped[str] = mapped_column(String(150), nullable=False)
    recipient_email: Mapped[str] = mapped_column(String(255), nullable=False)
    subject: Mapped[str] = mapped_column(
        String(255), nullable=False, default="Assignment Team Members"
    )
    primary_provider: Mapped[str] = mapped_column(
        String(20), nullable=False, default="SMTP", server_default=text("'SMTP'")
    )
    fallback_provider: Mapped[str | None] = mapped_column(
        String(20), nullable=True, default="RESEND", server_default=text("'RESEND'")
    )
    provider_used: Mapped[str | None] = mapped_column(String(20), nullable=True)
    provider_message_id: Mapped[str | None] = mapped_column(
        String(120), nullable=True, index=True
    )
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="PENDING", index=True
    )
    attempts: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    sent_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    delivered_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_webhook_event_id: Mapped[str | None] = mapped_column(
        String(120), nullable=True, index=True
    )
    last_webhook_event_type: Mapped[str | None] = mapped_column(
        String(50), nullable=True
    )
    last_webhook_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    team: Mapped["Team"] = relationship(back_populates="email_logs")
    member: Mapped["TeamMember"] = relationship()


class RateLimitBucket(Base):
    __tablename__ = "rate_limit_buckets"
    __table_args__ = (
        Index("ix_rate_limit_buckets_window_start", "window_start"),
    )

    bucket_key: Mapped[str] = mapped_column(String(255), primary_key=True)
    window_start: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default=text("1")
    )


class TeamClearAuditLog(Base):
    __tablename__ = "team_clear_audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    admin_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("admins.id", ondelete="SET NULL"), nullable=True
    )
    admin_username: Mapped[str] = mapped_column(String(80), nullable=False)
    previous_team_number: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    group_name: Mapped[str] = mapped_column(String(20), nullable=False)
    team_size: Mapped[int] = mapped_column(Integer, nullable=False)
    members_snapshot: Mapped[str] = mapped_column(Text, nullable=False)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    cleared_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class ServerControlAuditLog(Base):
    __tablename__ = "server_control_audit_logs"
    __table_args__ = (
        CheckConstraint(
            "action IN ('START', 'STOP', 'STATUS_CHECK')",
            name="ck_server_control_action",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    admin_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("admins.id", ondelete="SET NULL"), nullable=True
    )
    admin_username: Mapped[str] = mapped_column(String(80), nullable=False)
    action: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False)
    deployment_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    service_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    details: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )


class SystemEmailSetting(Base):
    __tablename__ = "system_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    sender_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    sender_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    reply_to_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    resend_api_key_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    config_status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="UNCONFIGURED",
        server_default=text("'UNCONFIGURED'"),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class PortalServerConfig(Base):
    __tablename__ = "portal_server_config"
    __table_args__ = (
        CheckConstraint(
            "portal_status IN ('RUNNING', 'STOPPED', 'STARTING', 'STOPPING')",
            name="ck_portal_server_config_status",
        ),
        CheckConstraint(
            "faculty_selection_status IN ('RUNNING', 'STOPPED', 'STARTING', 'STOPPING')",
            name="ck_portal_server_config_faculty_status",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    portal_status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="RUNNING", server_default=text("'RUNNING'")
    )
    last_started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_stopped_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    faculty_selection_status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="RUNNING", server_default=text("'RUNNING'")
    )
    faculty_last_started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    faculty_last_stopped_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
    updated_by: Mapped[str | None] = mapped_column(String(80), nullable=True)


class Faculty(Base):
    __tablename__ = "faculties"
    __table_args__ = (
        CheckConstraint(
            "status IN ('Active', 'Inactive')",
            name="ck_faculties_status",
        ),
        CheckConstraint(
            "two_p_teams_count IS NULL OR two_p_teams_count >= 0",
            name="ck_faculties_two_p_count",
        ),
        CheckConstraint(
            "three_p_teams_count IS NULL OR three_p_teams_count >= 0",
            name="ck_faculties_three_p_count",
        ),
        CheckConstraint(
            "four_p_teams_count IS NULL OR four_p_teams_count >= 0",
            name="ck_faculties_four_p_count",
        ),
        CheckConstraint(
            "max_teams >= 0",
            name="ck_faculties_max_teams",
        ),
        Index(
            "uq_faculties_email_lower_not_null",
            text("lower(email)"),
            unique=True,
            postgresql_where=text("email IS NOT NULL AND email <> ''"),
            sqlite_where=text("email IS NOT NULL AND email <> ''"),
        ),
        Index(
            "uq_faculties_mobile_not_null",
            "mobile",
            unique=True,
            postgresql_where=text("mobile IS NOT NULL AND mobile <> ''"),
            sqlite_where=text("mobile IS NOT NULL AND mobile <> ''"),
        ),
        Index("ix_faculties_status_serial", "status", "original_serial_number"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    faculty_code: Mapped[str] = mapped_column(
        String(20), unique=True, nullable=False, index=True
    )
    original_serial_number: Mapped[int] = mapped_column(
        Integer, unique=True, nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    department: Mapped[str] = mapped_column(
        String(80), nullable=False, default="CSE", server_default=text("'CSE'")
    )
    designation: Mapped[str | None] = mapped_column(String(120), nullable=True)
    subjects_assigned: Mapped[str | None] = mapped_column(Text, nullable=True)
    year: Mapped[str | None] = mapped_column(String(40), nullable=True)
    semester: Mapped[str | None] = mapped_column(String(40), nullable=True)
    section: Mapped[str | None] = mapped_column(String(80), nullable=True)
    admin_responsibilities: Mapped[str | None] = mapped_column(Text, nullable=True)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    mobile: Mapped[str | None] = mapped_column(String(20), nullable=True)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="Active", server_default=text("'Active'"), index=True
    )
    two_p_teams_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    three_p_teams_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    four_p_teams_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    max_teams: Mapped[int] = mapped_column(
        Integer, nullable=False, default=4, server_default=text("4")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    subject_allocations: Mapped[list["FacultySubjectAllocation"]] = relationship(
        back_populates="faculty",
        cascade="all, delete-orphan",
        order_by="FacultySubjectAllocation.subject_order",
    )
    team_allocations: Mapped[list["FacultyTeamAllocation"]] = relationship(
        back_populates="faculty",
        order_by="FacultyTeamAllocation.allocated_at.desc()",
    )


class FacultySubjectAllocation(Base):
    __tablename__ = "faculty_subject_allocations"
    __table_args__ = (
        UniqueConstraint(
            "faculty_id",
            "subject_order",
            "subject_name",
            name="uq_faculty_subject_slot",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    faculty_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("faculties.id", ondelete="CASCADE"), nullable=False, index=True
    )
    subject_order: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    subject_name: Mapped[str] = mapped_column(String(255), nullable=False)
    year: Mapped[str | None] = mapped_column(String(40), nullable=True)
    semester: Mapped[str | None] = mapped_column(String(40), nullable=True)
    section: Mapped[str | None] = mapped_column(String(80), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    faculty: Mapped["Faculty"] = relationship(back_populates="subject_allocations")


class FacultyTeamAllocation(Base):
    __tablename__ = "faculty_team_allocations"
    __table_args__ = (
        Index("ix_faculty_team_alloc_faculty_team", "faculty_id", "team_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    faculty_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("faculties.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    team_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("teams.id", ondelete="CASCADE"), unique=True, nullable=False, index=True
    )
    allocated_by: Mapped[str] = mapped_column(String(80), nullable=False)
    allocated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    faculty: Mapped["Faculty"] = relationship(back_populates="team_allocations")
    team: Mapped["Team"] = relationship(back_populates="faculty_allocation")


class AllocationHistory(Base):
    __tablename__ = "allocation_history"
    __table_args__ = (
        CheckConstraint(
            "action IN ('ALLOCATE', 'REASSIGN', 'UNALLOCATE')",
            name="ck_allocation_history_action",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    team_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("teams.id", ondelete="SET NULL"), nullable=True, index=True
    )
    team_number: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    previous_faculty_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("faculties.id", ondelete="SET NULL"), nullable=True, index=True
    )
    new_faculty_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("faculties.id", ondelete="SET NULL"), nullable=True, index=True
    )
    action: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    changed_by: Mapped[str] = mapped_column(String(80), nullable=False)
    changed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )


class FacultyAuditLog(Base):
    __tablename__ = "faculty_audit_logs"
    __table_args__ = (
        CheckConstraint(
            "action IN ('CREATE', 'UPDATE', 'ACTIVATE', 'DEACTIVATE', 'IMPORT', 'ALLOCATE', 'REASSIGN', 'UNALLOCATE')",
            name="ck_faculty_audit_logs_action",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    admin_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("admins.id", ondelete="SET NULL"), nullable=True
    )
    admin_username: Mapped[str] = mapped_column(String(80), nullable=False)
    faculty_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("faculties.id", ondelete="SET NULL"), nullable=True, index=True
    )
    action: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    details: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )


class StudentImportLog(Base):
    __tablename__ = "student_import_logs"
    __table_args__ = (
        CheckConstraint(
            "source_type IN ('DATA_DIR', 'UPLOAD', 'CLI')",
            name="ck_student_import_logs_source_type",
        ),
        CheckConstraint(
            "status IN ('SUCCESS', 'PARTIAL', 'FAILED')",
            name="ck_student_import_logs_status",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    admin_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("admins.id", ondelete="SET NULL"), nullable=True
    )
    admin_username: Mapped[str] = mapped_column(
        String(80), nullable=False, default="system"
    )
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    source_type: Mapped[str] = mapped_column(
        String(20), nullable=False, default="DATA_DIR", index=True
    )
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="SUCCESS", index=True
    )
    total_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    inserted_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    updated_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    unchanged_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    invalid_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    duplicate_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    manual_verification_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0
    )
    details: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )
