"""Upgrade student/team CGPA precision to Numeric(6, 4), add branch/year, and create student_import_logs table.

Revision ID: 0015_cgpa_and_student_import
Revises: 0014_faculty_management
Create Date: 2026-12-17 22:10:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0015_cgpa_and_student_import"
down_revision: Union[str, Sequence[str], None] = "0014_faculty_management"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("students", sa.Column("branch", sa.String(length=40), nullable=True))
    op.add_column("students", sa.Column("year", sa.String(length=20), nullable=True))
    op.execute(sa.text("UPDATE students SET branch = 'CSE' WHERE branch IS NULL"))
    op.execute(sa.text("UPDATE students SET year = 'III Year' WHERE year IS NULL"))

    op.alter_column(
        "students",
        "cgpa",
        existing_type=sa.Numeric(precision=4, scale=2),
        type_=sa.Numeric(precision=6, scale=4),
        existing_nullable=True,
    )

    op.drop_constraint("ck_team_members_cgpa", "team_members", type_="check")
    op.alter_column(
        "team_members",
        "cgpa",
        existing_type=sa.Numeric(precision=4, scale=2),
        type_=sa.Numeric(precision=6, scale=4),
        existing_nullable=False,
        nullable=True,
    )
    op.create_check_constraint(
        "ck_team_members_cgpa",
        "team_members",
        "cgpa IS NULL OR (cgpa >= 0 AND cgpa <= 10)",
    )

    op.create_table(
        "student_import_logs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("admin_id", sa.Integer(), nullable=True),
        sa.Column(
            "admin_username",
            sa.String(length=80),
            nullable=False,
            server_default=sa.text("'system'"),
        ),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("file_hash", sa.String(length=64), nullable=True),
        sa.Column(
            "source_type",
            sa.String(length=20),
            nullable=False,
            server_default=sa.text("'DATA_DIR'"),
        ),
        sa.Column(
            "status",
            sa.String(length=20),
            nullable=False,
            server_default=sa.text("'SUCCESS'"),
        ),
        sa.Column("total_rows", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("inserted_count", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("updated_count", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("unchanged_count", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("invalid_count", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("duplicate_count", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column(
            "manual_verification_count",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column("details", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "source_type IN ('DATA_DIR', 'UPLOAD', 'CLI')",
            name="ck_student_import_logs_source_type",
        ),
        sa.CheckConstraint(
            "status IN ('SUCCESS', 'PARTIAL', 'FAILED')",
            name="ck_student_import_logs_status",
        ),
        sa.ForeignKeyConstraint(["admin_id"], ["admins.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_student_import_logs_id", "student_import_logs", ["id"])
    op.create_index(
        "ix_student_import_logs_file_hash", "student_import_logs", ["file_hash"]
    )
    op.create_index(
        "ix_student_import_logs_source_type", "student_import_logs", ["source_type"]
    )
    op.create_index("ix_student_import_logs_status", "student_import_logs", ["status"])
    op.create_index(
        "ix_student_import_logs_created_at", "student_import_logs", ["created_at"]
    )


def downgrade() -> None:
    op.drop_index("ix_student_import_logs_created_at", table_name="student_import_logs")
    op.drop_index("ix_student_import_logs_status", table_name="student_import_logs")
    op.drop_index("ix_student_import_logs_source_type", table_name="student_import_logs")
    op.drop_index("ix_student_import_logs_file_hash", table_name="student_import_logs")
    op.drop_index("ix_student_import_logs_id", table_name="student_import_logs")
    op.drop_table("student_import_logs")

    op.drop_constraint("ck_team_members_cgpa", "team_members", type_="check")
    op.execute(sa.text("UPDATE team_members SET cgpa = 0.00 WHERE cgpa IS NULL"))
    op.alter_column(
        "team_members",
        "cgpa",
        existing_type=sa.Numeric(precision=6, scale=4),
        type_=sa.Numeric(precision=4, scale=2),
        existing_nullable=True,
        nullable=False,
    )
    op.create_check_constraint(
        "ck_team_members_cgpa",
        "team_members",
        "cgpa >= 0 AND cgpa <= 10",
    )

    op.alter_column(
        "students",
        "cgpa",
        existing_type=sa.Numeric(precision=6, scale=4),
        type_=sa.Numeric(precision=4, scale=2),
        existing_nullable=True,
    )
    op.drop_column("students", "year")
    op.drop_column("students", "branch")
