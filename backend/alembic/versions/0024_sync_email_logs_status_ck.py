"""Ensure email_logs ck_email_logs_status includes SENDING, ACCEPTED, and DELIVERED.

Revision ID: 0024_sync_email_logs_status_ck
Revises: 0023_remove_smtp_settings
Create Date: 2026-12-24
"""

from alembic import op
import sqlalchemy as sa


revision = "0024_sync_email_logs_status_ck"
down_revision = "0023_remove_smtp_settings"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_checks = {
        c["name"] for c in inspector.get_check_constraints("email_logs")
    }
    with op.batch_alter_table("email_logs") as batch_op:
        if "ck_email_logs_status" in existing_checks:
            batch_op.drop_constraint("ck_email_logs_status", type_="check")
        batch_op.create_check_constraint(
            "ck_email_logs_status",
            "status IN ('PENDING', 'SENDING', 'ACCEPTED', 'DELIVERED', 'SENT', 'FAILED')",
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_checks = {
        c["name"] for c in inspector.get_check_constraints("email_logs")
    }
    with op.batch_alter_table("email_logs") as batch_op:
        if "ck_email_logs_status" in existing_checks:
            batch_op.drop_constraint("ck_email_logs_status", type_="check")
        batch_op.create_check_constraint(
            "ck_email_logs_status",
            "status IN ('PENDING', 'SENT', 'FAILED')",
        )
