"""Add editable 2P/3P/4P team count columns to faculties table.

Revision ID: 0016_faculty_editable_counts
Revises: 0015_cgpa_and_student_import
Create Date: 2026-12-17 23:05:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0016_faculty_editable_counts"
down_revision: Union[str, Sequence[str], None] = "0015_cgpa_and_student_import"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("faculties", sa.Column("two_p_teams_count", sa.Integer(), nullable=True))
    op.add_column("faculties", sa.Column("three_p_teams_count", sa.Integer(), nullable=True))
    op.add_column("faculties", sa.Column("four_p_teams_count", sa.Integer(), nullable=True))
    op.create_check_constraint(
        "ck_faculties_two_p_count",
        "faculties",
        "two_p_teams_count IS NULL OR two_p_teams_count >= 0",
    )
    op.create_check_constraint(
        "ck_faculties_three_p_count",
        "faculties",
        "three_p_teams_count IS NULL OR three_p_teams_count >= 0",
    )
    op.create_check_constraint(
        "ck_faculties_four_p_count",
        "faculties",
        "four_p_teams_count IS NULL OR four_p_teams_count >= 0",
    )


def downgrade() -> None:
    op.drop_constraint("ck_faculties_four_p_count", "faculties", type_="check")
    op.drop_constraint("ck_faculties_three_p_count", "faculties", type_="check")
    op.drop_constraint("ck_faculties_two_p_count", "faculties", type_="check")
    op.drop_column("faculties", "four_p_teams_count")
    op.drop_column("faculties", "three_p_teams_count")
    op.drop_column("faculties", "two_p_teams_count")
