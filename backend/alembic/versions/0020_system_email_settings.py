"""Add system_settings table and provider tracking columns to email_logs.

Revision ID: 0020_system_email_settings
Revises: 0019_perf_indexes
Create Date: 2026-12-23
"""

from alembic import op
import sqlalchemy as sa


revision = "0020_system_email_settings"
down_revision = "0019_perf_indexes"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    if "system_settings" not in existing_tables:
        op.create_table(
            "system_settings",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("smtp_host", sa.String(length=255), nullable=True),
            sa.Column(
                "smtp_port",
                sa.Integer(),
                nullable=False,
                server_default=sa.text("587"),
            ),
            sa.Column("smtp_username", sa.String(length=255), nullable=True),
            sa.Column("smtp_password_encrypted", sa.Text(), nullable=True),
            sa.Column(
                "smtp_security_mode",
                sa.String(length=20),
                nullable=False,
                server_default=sa.text("'STARTTLS'"),
            ),
            sa.Column("sender_email", sa.String(length=255), nullable=True),
            sa.Column("sender_name", sa.String(length=255), nullable=True),
            sa.Column("resend_api_key_encrypted", sa.Text(), nullable=True),
            sa.Column(
                "primary_provider",
                sa.String(length=20),
                nullable=False,
                server_default=sa.text("'SMTP'"),
            ),
            sa.Column(
                "fallback_provider",
                sa.String(length=20),
                nullable=True,
                server_default=sa.text("'RESEND'"),
            ),
            sa.Column(
                "config_status",
                sa.String(length=30),
                nullable=False,
                server_default=sa.text("'UNCONFIGURED'"),
            ),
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
            sa.PrimaryKeyConstraint("id"),
            sa.CheckConstraint(
                "smtp_security_mode IN ('STARTTLS', 'SSL', 'NONE')",
                name="ck_system_settings_security_mode",
            ),
            sa.CheckConstraint(
                "primary_provider IN ('SMTP', 'RESEND')",
                name="ck_system_settings_primary_provider",
            ),
            sa.CheckConstraint(
                "fallback_provider IS NULL OR fallback_provider IN ('RESEND', 'SMTP', 'NONE')",
                name="ck_system_settings_fallback_provider",
            ),
        )

    existing_email_cols = (
        {c["name"] for c in inspector.get_columns("email_logs")}
        if "email_logs" in existing_tables
        else set()
    )
    if "primary_provider" not in existing_email_cols:
        op.add_column(
            "email_logs",
            sa.Column(
                "primary_provider",
                sa.String(length=20),
                nullable=False,
                server_default=sa.text("'SMTP'"),
            ),
        )
    if "fallback_provider" not in existing_email_cols:
        op.add_column(
            "email_logs",
            sa.Column(
                "fallback_provider",
                sa.String(length=20),
                nullable=True,
                server_default=sa.text("'RESEND'"),
            ),
        )
    if "provider_used" not in existing_email_cols:
        op.add_column(
            "email_logs",
            sa.Column("provider_used", sa.String(length=20), nullable=True),
        )


def downgrade() -> None:
    op.drop_column("email_logs", "provider_used")
    op.drop_column("email_logs", "fallback_provider")
    op.drop_column("email_logs", "primary_provider")
    op.drop_table("system_settings")
