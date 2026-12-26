"""Remove SMTP-only columns from system_settings and add reply_to_email for Resend-only email.

Revision ID: 0023_remove_smtp_settings
Revises: 0022_resend_webhook_tracking
Create Date: 2026-12-23
"""

from alembic import op
import sqlalchemy as sa


revision = "0023_remove_smtp_settings"
down_revision = "0022_resend_webhook_tracking"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_cols = {c["name"] for c in inspector.get_columns("system_settings")}
    existing_checks = {c["name"] for c in inspector.get_check_constraints("system_settings")}

    with op.batch_alter_table("system_settings") as batch_op:
        for ck_name in (
            "ck_system_settings_security_mode",
            "ck_system_settings_primary_provider",
            "ck_system_settings_fallback_provider",
        ):
            if ck_name in existing_checks:
                batch_op.drop_constraint(ck_name, type_="check")

        for col_name in (
            "smtp_host",
            "smtp_port",
            "smtp_username",
            "smtp_password_encrypted",
            "smtp_security_mode",
            "primary_provider",
            "fallback_provider",
        ):
            if col_name in existing_cols:
                batch_op.drop_column(col_name)

        if "reply_to_email" not in existing_cols:
            batch_op.add_column(
                sa.Column("reply_to_email", sa.String(length=255), nullable=True)
            )


def downgrade() -> None:
    with op.batch_alter_table("system_settings") as batch_op:
        batch_op.drop_column("reply_to_email")
        batch_op.add_column(sa.Column("smtp_host", sa.String(length=255), nullable=True))
        batch_op.add_column(
            sa.Column(
                "smtp_port",
                sa.Integer(),
                nullable=False,
                server_default=sa.text("587"),
            )
        )
        batch_op.add_column(sa.Column("smtp_username", sa.String(length=255), nullable=True))
        batch_op.add_column(sa.Column("smtp_password_encrypted", sa.Text(), nullable=True))
        batch_op.add_column(
            sa.Column(
                "smtp_security_mode",
                sa.String(length=20),
                nullable=False,
                server_default=sa.text("'STARTTLS'"),
            )
        )
        batch_op.add_column(
            sa.Column(
                "primary_provider",
                sa.String(length=20),
                nullable=False,
                server_default=sa.text("'RESEND'"),
            )
        )
        batch_op.add_column(
            sa.Column(
                "fallback_provider",
                sa.String(length=20),
                nullable=True,
                server_default=sa.text("'NONE'"),
            )
        )
        batch_op.create_check_constraint(
            "ck_system_settings_security_mode",
            "smtp_security_mode IN ('STARTTLS', 'SSL', 'NONE')",
        )
        batch_op.create_check_constraint(
            "ck_system_settings_primary_provider",
            "primary_provider IN ('SMTP', 'RESEND')",
        )
        batch_op.create_check_constraint(
            "ck_system_settings_fallback_provider",
            "fallback_provider IS NULL OR fallback_provider IN ('RESEND', 'SMTP', 'NONE')",
        )
