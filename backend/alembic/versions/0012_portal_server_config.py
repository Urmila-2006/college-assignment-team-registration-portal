"""Create persistent portal_server_config table for application-level Student Portal control.

Revision ID: 0012_portal_server_config
Revises: 0011_sync_student_contacts
Create Date: 2026-12-17 19:15:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0012_portal_server_config"
down_revision: Union[str, Sequence[str], None] = "0011_sync_student_contacts"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "portal_server_config",
        sa.Column("id", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column(
            "portal_status",
            sa.String(length=20),
            nullable=False,
            server_default=sa.text("'RUNNING'"),
        ),
        sa.Column("last_started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_stopped_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("updated_by", sa.String(length=80), nullable=True),
        sa.CheckConstraint(
            "portal_status IN ('RUNNING', 'STOPPED', 'STARTING', 'STOPPING')",
            name="ck_portal_server_config_status",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.execute(
        sa.text(
            """
            INSERT INTO portal_server_config (id, portal_status, last_started_at, updated_at)
            VALUES (1, 'RUNNING', NOW(), NOW())
            ON CONFLICT (id) DO NOTHING
            """
        )
    )


def downgrade() -> None:
    op.drop_table("portal_server_config")
