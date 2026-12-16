"""Add permanent unique student batch_number and server_control_audit_logs.

Revision ID: 0007_batch_number_audit
Revises: 0006_restore_email_logs
Create Date: 2026-12-16 23:40:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0007_batch_number_audit"
down_revision: Union[str, Sequence[str], None] = "0006_restore_email_logs"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "students",
        sa.Column("batch_number", sa.String(length=20), nullable=True),
    )

    # Single-statement atomic backfill starting after any existing max 24CSE### suffix
    op.execute(
        sa.text(
            """
            WITH max_seq AS (
                SELECT COALESCE(
                    MAX(CAST(SUBSTRING(batch_number FROM 6) AS INTEGER)),
                    0
                ) AS base_num
                FROM students
                WHERE batch_number ~ '^24CSE[0-9]+$'
            ),
            numbered AS (
                SELECT
                    s.id,
                    '24CSE' || LPAD(
                        (
                            (SELECT base_num FROM max_seq)
                            + ROW_NUMBER() OVER (ORDER BY s.id ASC, s.registration_number ASC)
                        )::text,
                        3,
                        '0'
                    ) AS generated_bn
                FROM students s
                WHERE s.batch_number IS NULL
            )
            UPDATE students AS target
            SET batch_number = numbered.generated_bn
            FROM numbered
            WHERE target.id = numbered.id
            """
        )
    )

    op.alter_column("students", "batch_number", nullable=False)
    op.create_index(
        "ix_students_batch_number",
        "students",
        ["batch_number"],
        unique=True,
    )

    op.create_table(
        "server_control_audit_logs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("admin_id", sa.Integer(), nullable=True),
        sa.Column("admin_username", sa.String(length=80), nullable=False),
        sa.Column("action", sa.String(length=20), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("deployment_id", sa.String(length=120), nullable=True),
        sa.Column("service_id", sa.String(length=120), nullable=True),
        sa.Column("details", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "action IN ('START', 'STOP', 'STATUS_CHECK')",
            name="ck_server_control_action",
        ),
        sa.ForeignKeyConstraint(["admin_id"], ["admins.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_server_control_audit_logs_id",
        "server_control_audit_logs",
        ["id"],
        unique=False,
    )
    op.create_index(
        "ix_server_control_audit_logs_action",
        "server_control_audit_logs",
        ["action"],
        unique=False,
    )
    op.create_index(
        "ix_server_control_audit_logs_created_at",
        "server_control_audit_logs",
        ["created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_server_control_audit_logs_created_at", table_name="server_control_audit_logs")
    op.drop_index("ix_server_control_audit_logs_action", table_name="server_control_audit_logs")
    op.drop_index("ix_server_control_audit_logs_id", table_name="server_control_audit_logs")
    op.drop_table("server_control_audit_logs")
    op.drop_index("ix_students_batch_number", table_name="students")
    op.drop_column("students", "batch_number")
