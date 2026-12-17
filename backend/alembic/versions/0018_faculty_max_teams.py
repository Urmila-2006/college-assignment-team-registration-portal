"""Add max_teams capacity column to faculties table.

Revision ID: 0018_faculty_max_teams
Revises: 0017_faculty_server_status
Create Date: 2026-12-18
"""

from alembic import op
import sqlalchemy as sa


revision = "0018_faculty_max_teams"
down_revision = "0017_faculty_server_status"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "faculties",
        sa.Column(
            "max_teams",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("4"),
        ),
    )
    op.create_check_constraint(
        "ck_faculties_max_teams",
        "faculties",
        "max_teams >= 0",
    )


def downgrade() -> None:
    op.drop_constraint("ck_faculties_max_teams", "faculties", type_="check")
    op.drop_column("faculties", "max_teams")
