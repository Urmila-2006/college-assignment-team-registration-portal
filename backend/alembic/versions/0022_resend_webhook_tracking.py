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
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_cols = {c["name"] for c in inspector.get_columns("email_logs")}
    existing_indexes = {ix["name"] for ix in inspector.get_indexes("email_logs")}

    if "delivered_at" not in existing_cols:
        op.add_column(
            "email_logs",
            sa.Column("delivered_at", sa.DateTime(timezone=True), nullable=True),
        )
    if "last_webhook_event_id" not in existing_cols:
        op.add_column(
            "email_logs",
            sa.Column("last_webhook_event_id", sa.String(length=120), nullable=True),
        )
    if "last_webhook_event_type" not in existing_cols:
        op.add_column(
            "email_logs",
            sa.Column("last_webhook_event_type", sa.String(length=50), nullable=True),
        )
    if "last_webhook_at" not in existing_cols:
        op.add_column(
            "email_logs",
            sa.Column("last_webhook_at", sa.DateTime(timezone=True), nullable=True),
        )
    if "ix_email_logs_last_webhook_event_id" not in existing_indexes:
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
