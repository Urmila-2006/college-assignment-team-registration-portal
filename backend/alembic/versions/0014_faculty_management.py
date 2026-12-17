"""Create faculty management, subject allocation, team allocation, and audit tables.

Revision ID: 0014_faculty_management
Revises: 0013_performance_indexes
Create Date: 2026-12-17 21:15:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0014_faculty_management"
down_revision: Union[str, Sequence[str], None] = "0013_performance_indexes"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "faculties",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("faculty_code", sa.String(length=20), nullable=False),
        sa.Column("original_serial_number", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column(
            "department",
            sa.String(length=80),
            nullable=False,
            server_default=sa.text("'CSE'"),
        ),
        sa.Column("designation", sa.String(length=120), nullable=True),
        sa.Column("subjects_assigned", sa.Text(), nullable=True),
        sa.Column("year", sa.String(length=40), nullable=True),
        sa.Column("semester", sa.String(length=40), nullable=True),
        sa.Column("section", sa.String(length=80), nullable=True),
        sa.Column("admin_responsibilities", sa.Text(), nullable=True),
        sa.Column("email", sa.String(length=255), nullable=True),
        sa.Column("mobile", sa.String(length=20), nullable=True),
        sa.Column(
            "status",
            sa.String(length=20),
            nullable=False,
            server_default=sa.text("'Active'"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('Active', 'Inactive')",
            name="ck_faculties_status",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_faculties_id", "faculties", ["id"], unique=False)
    op.create_index("ix_faculties_faculty_code", "faculties", ["faculty_code"], unique=True)
    op.create_index(
        "ix_faculties_original_serial_number",
        "faculties",
        ["original_serial_number"],
        unique=True,
    )
    op.create_index("ix_faculties_name", "faculties", ["name"], unique=False)
    op.create_index("ix_faculties_status", "faculties", ["status"], unique=False)
    op.create_index(
        "uq_faculties_email_lower_not_null",
        "faculties",
        [sa.text("lower(email)")],
        unique=True,
        postgresql_where=sa.text("email IS NOT NULL AND email <> ''"),
        sqlite_where=sa.text("email IS NOT NULL AND email <> ''"),
    )
    op.create_index(
        "uq_faculties_mobile_not_null",
        "faculties",
        ["mobile"],
        unique=True,
        postgresql_where=sa.text("mobile IS NOT NULL AND mobile <> ''"),
        sqlite_where=sa.text("mobile IS NOT NULL AND mobile <> ''"),
    )

    op.create_table(
        "faculty_subject_allocations",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("faculty_id", sa.Integer(), nullable=False),
        sa.Column("subject_order", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column("subject_name", sa.String(length=255), nullable=False),
        sa.Column("year", sa.String(length=40), nullable=True),
        sa.Column("semester", sa.String(length=40), nullable=True),
        sa.Column("section", sa.String(length=80), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["faculty_id"], ["faculties.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "faculty_id",
            "subject_order",
            "subject_name",
            name="uq_faculty_subject_slot",
        ),
    )
    op.create_index(
        "ix_faculty_subject_allocations_id",
        "faculty_subject_allocations",
        ["id"],
        unique=False,
    )
    op.create_index(
        "ix_faculty_subject_allocations_faculty_id",
        "faculty_subject_allocations",
        ["faculty_id"],
        unique=False,
    )

    op.create_table(
        "faculty_team_allocations",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("faculty_id", sa.Integer(), nullable=False),
        sa.Column("team_id", sa.Integer(), nullable=False),
        sa.Column("allocated_by", sa.String(length=80), nullable=False),
        sa.Column(
            "allocated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["faculty_id"], ["faculties.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["team_id"], ["teams.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("team_id"),
    )
    op.create_index(
        "ix_faculty_team_allocations_id",
        "faculty_team_allocations",
        ["id"],
        unique=False,
    )
    op.create_index(
        "ix_faculty_team_allocations_faculty_id",
        "faculty_team_allocations",
        ["faculty_id"],
        unique=False,
    )
    op.create_index(
        "ix_faculty_team_allocations_team_id",
        "faculty_team_allocations",
        ["team_id"],
        unique=True,
    )
    op.create_index(
        "ix_faculty_team_alloc_faculty_team",
        "faculty_team_allocations",
        ["faculty_id", "team_id"],
        unique=False,
    )

    op.create_table(
        "allocation_history",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("team_id", sa.Integer(), nullable=True),
        sa.Column("team_number", sa.String(length=20), nullable=False),
        sa.Column("previous_faculty_id", sa.Integer(), nullable=True),
        sa.Column("new_faculty_id", sa.Integer(), nullable=True),
        sa.Column("action", sa.String(length=20), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("changed_by", sa.String(length=80), nullable=False),
        sa.Column(
            "changed_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "action IN ('ALLOCATE', 'REASSIGN', 'UNALLOCATE')",
            name="ck_allocation_history_action",
        ),
        sa.ForeignKeyConstraint(["team_id"], ["teams.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(
            ["previous_faculty_id"], ["faculties.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(["new_faculty_id"], ["faculties.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_allocation_history_id", "allocation_history", ["id"], unique=False)
    op.create_index(
        "ix_allocation_history_team_id", "allocation_history", ["team_id"], unique=False
    )
    op.create_index(
        "ix_allocation_history_team_number",
        "allocation_history",
        ["team_number"],
        unique=False,
    )
    op.create_index(
        "ix_allocation_history_previous_faculty_id",
        "allocation_history",
        ["previous_faculty_id"],
        unique=False,
    )
    op.create_index(
        "ix_allocation_history_new_faculty_id",
        "allocation_history",
        ["new_faculty_id"],
        unique=False,
    )
    op.create_index(
        "ix_allocation_history_action", "allocation_history", ["action"], unique=False
    )
    op.create_index(
        "ix_allocation_history_changed_at",
        "allocation_history",
        ["changed_at"],
        unique=False,
    )

    op.create_table(
        "faculty_audit_logs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("admin_id", sa.Integer(), nullable=True),
        sa.Column("admin_username", sa.String(length=80), nullable=False),
        sa.Column("faculty_id", sa.Integer(), nullable=True),
        sa.Column("action", sa.String(length=30), nullable=False),
        sa.Column("details", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "action IN ('CREATE', 'UPDATE', 'ACTIVATE', 'DEACTIVATE', 'IMPORT', 'ALLOCATE', 'REASSIGN', 'UNALLOCATE')",
            name="ck_faculty_audit_logs_action",
        ),
        sa.ForeignKeyConstraint(["admin_id"], ["admins.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["faculty_id"], ["faculties.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_faculty_audit_logs_id", "faculty_audit_logs", ["id"], unique=False)
    op.create_index(
        "ix_faculty_audit_logs_faculty_id",
        "faculty_audit_logs",
        ["faculty_id"],
        unique=False,
    )
    op.create_index(
        "ix_faculty_audit_logs_action", "faculty_audit_logs", ["action"], unique=False
    )
    op.create_index(
        "ix_faculty_audit_logs_created_at",
        "faculty_audit_logs",
        ["created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_table("faculty_audit_logs")
    op.drop_table("allocation_history")
    op.drop_table("faculty_team_allocations")
    op.drop_table("faculty_subject_allocations")
    op.drop_table("faculties")
