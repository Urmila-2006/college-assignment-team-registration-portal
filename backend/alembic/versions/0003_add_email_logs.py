"""Add email_logs table for individual confirmation email tracking.

Revision ID: 0003_add_email_logs
Revises: 0002_add_student_group_name
Create Date: 2026-12-15 12:00:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0003_add_email_logs"
down_revision: Union[str, Sequence[str], None] = "0002_add_student_group_name"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "email_logs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("team_id", sa.Integer(), nullable=False),
        sa.Column("team_member_id", sa.Integer(), nullable=False),
        sa.Column("recipient_name", sa.String(length=150), nullable=False),
        sa.Column("recipient_email", sa.String(length=255), nullable=False),
        sa.Column(
            "subject",
            sa.String(length=255),
            nullable=False,
            server_default="Assignment Team Members",
        ),
        sa.Column(
            "status",
            sa.String(length=20),
            nullable=False,
            server_default="PENDING",
        ),
        sa.Column(
            "attempts",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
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
            "status IN ('PENDING', 'SENT', 'FAILED')",
            name="ck_email_logs_status",
        ),
        sa.ForeignKeyConstraint(["team_id"], ["teams.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["team_member_id"], ["team_members.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "team_id", "recipient_email", name="uq_email_logs_team_recipient"
        ),
    )
    op.create_index("ix_email_logs_id", "email_logs", ["id"], unique=False)
    op.create_index("ix_email_logs_team_id", "email_logs", ["team_id"], unique=False)
    op.create_index(
        "ix_email_logs_team_member_id",
        "email_logs",
        ["team_member_id"],
        unique=False,
    )
    op.create_index("ix_email_logs_status", "email_logs", ["status"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_email_logs_status", table_name="email_logs")
    op.drop_index("ix_email_logs_team_member_id", table_name="email_logs")
    op.drop_index("ix_email_logs_team_id", table_name="email_logs")
    op.drop_index("ix_email_logs_id", table_name="email_logs")
    op.drop_table("email_logs")
