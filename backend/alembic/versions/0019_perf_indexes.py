"""Add performance indexes for student search, faculty roster, and email status queries.

Revision ID: 0019_perf_indexes
Revises: 0018_faculty_max_teams
Create Date: 2026-12-19
"""

from alembic import op
import sqlalchemy as sa


revision = "0019_perf_indexes"
down_revision = "0018_faculty_max_teams"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index(
        "ix_students_section_reg",
        "students",
        ["section", "registration_number"],
        unique=False,
    )
    op.create_index(
        "ix_students_name_lower",
        "students",
        [sa.text("lower(name)")],
        unique=False,
    )
    op.create_index(
        "ix_email_logs_team_status",
        "email_logs",
        ["team_id", "status"],
        unique=False,
    )
    op.create_index(
        "ix_faculties_status_serial",
        "faculties",
        ["status", "original_serial_number"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_faculties_status_serial", table_name="faculties")
    op.drop_index("ix_email_logs_team_status", table_name="email_logs")
    op.drop_index("ix_students_name_lower", table_name="students")
    op.drop_index("ix_students_section_reg", table_name="students")
