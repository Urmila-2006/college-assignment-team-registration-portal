"""Add group_name column to students table.

Revision ID: 0002_add_student_group_name
Revises: 0001_initial_schema
Create Date: 2026-12-14 22:50:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0002_add_student_group_name"
down_revision: Union[str, Sequence[str], None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "students",
        sa.Column("group_name", sa.String(length=10), nullable=True),
    )
    op.create_index(
        "ix_students_group_name", "students", ["group_name"], unique=False
    )
    op.create_check_constraint(
        "ck_students_group_name",
        "students",
        "group_name IS NULL OR group_name IN ('A', 'B')",
    )


def downgrade() -> None:
    op.drop_constraint("ck_students_group_name", "students", type_="check")
    op.drop_index("ix_students_group_name", table_name="students")
    op.drop_column("students", "group_name")
