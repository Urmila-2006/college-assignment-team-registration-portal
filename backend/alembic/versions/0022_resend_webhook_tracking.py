"""Add Resend webhook event tracking columns to email_logs.

Revision ID: 0022_resend_webhook_tracking
Revises: 0021_resend_delivery_tracking
Create Date: 2026-12-23
"""

from alembic import op
import sqlalchemy as sa


revision = "0022_resend_webhook_tracking"
down_revision = "0021_resend_delivery_tracking"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "email_logs",
        sa.Column("delivered_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "email_logs",
        sa.Column("last_webhook_event_id", sa.String(length=120), nullable=True),
    )
    op.add_column(
        "email_logs",
        sa.Column("last_webhook_event_type", sa.String(length=50), nullable=True),
    )
    op.add_column(
        "email_logs",
        sa.Column("last_webhook_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        "ix_email_logs_last_webhook_event_id",
        "email_logs",
        ["last_webhook_event_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_email_logs_last_webhook_event_id", table_name="email_logs")
    op.drop_column("email_logs", "last_webhook_at")
    op.drop_column("email_logs", "last_webhook_event_type")
    op.drop_column("email_logs", "last_webhook_event_id")
    op.drop_column("email_logs", "delivered_at")
