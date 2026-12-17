"""Add independent faculty_selection_status columns to portal_server_config.

Revision ID: 0017_faculty_server_status
Revises: 0016_faculty_editable_counts
Create Date: 2026-12-17
"""

from alembic import op
import sqlalchemy as sa


revision = "0017_faculty_server_status"
down_revision = "0016_faculty_editable_counts"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "portal_server_config",
        sa.Column(
            "faculty_selection_status",
            sa.String(length=20),
            nullable=False,
            server_default=sa.text("'RUNNING'"),
        ),
    )
    op.add_column(
        "portal_server_config",
        sa.Column(
            "faculty_last_started_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
    )
    op.add_column(
        "portal_server_config",
        sa.Column(
            "faculty_last_stopped_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
    )
    op.create_check_constraint(
        "ck_portal_server_config_faculty_status",
        "portal_server_config",
        "faculty_selection_status IN ('RUNNING', 'STOPPED', 'STARTING', 'STOPPING')",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_portal_server_config_faculty_status",
        "portal_server_config",
        type_="check",
    )
    op.drop_column("portal_server_config", "faculty_last_stopped_at")
    op.drop_column("portal_server_config", "faculty_last_started_at")
    op.drop_column("portal_server_config", "faculty_selection_status")
