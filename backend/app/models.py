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
    cgpa: Mapped[Decimal | None] = mapped_column(Numeric(4, 2), nullable=True)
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
            "cgpa >= 0 AND cgpa <= 10",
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
    cgpa: Mapped[Decimal] = mapped_column(Numeric(4, 2), nullable=False)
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
            "status IN ('PENDING', 'SENT', 'FAILED')",
            name="ck_email_logs_status",
        ),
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


class PortalServerConfig(Base):
    __tablename__ = "portal_server_config"
    __table_args__ = (
        CheckConstraint(
            "portal_status IN ('RUNNING', 'STOPPED', 'STARTING', 'STOPPING')",
            name="ck_portal_server_config_status",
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
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
    updated_by: Mapped[str | None] = mapped_column(String(80), nullable=True)
