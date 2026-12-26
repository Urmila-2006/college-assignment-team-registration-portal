"""Add provider_message_id and delivery lifecycle statuses to email_logs.

Revision ID: 0021_resend_delivery_tracking
Revises: 0020_system_email_settings
Create Date: 2026-12-23
"""

from alembic import op
import sqlalchemy as sa


revision = "0021_resend_delivery_tracking"
down_revision = "0020_system_email_settings"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "email_logs",
        sa.Column("provider_message_id", sa.String(length=120), nullable=True),
    )
    op.create_index(
        "ix_email_logs_provider_message_id",
        "email_logs",
        ["provider_message_id"],
        unique=False,
    )
    op.drop_constraint("ck_email_logs_status", "email_logs", type_="check")
    op.create_check_constraint(
        "ck_email_logs_status",
        "email_logs",
        "status IN ('PENDING', 'SENDING', 'ACCEPTED', 'DELIVERED', 'SENT', 'FAILED')",
    )


def downgrade() -> None:
    op.drop_constraint("ck_email_logs_status", "email_logs", type_="check")
    op.create_check_constraint(
        "ck_email_logs_status",
        "email_logs",
        "status IN ('PENDING', 'SENT', 'FAILED')",
    )
    op.drop_index("ix_email_logs_provider_message_id", table_name="email_logs")
    op.drop_column("email_logs", "provider_message_id")
