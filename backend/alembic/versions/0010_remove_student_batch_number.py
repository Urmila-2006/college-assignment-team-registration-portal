"""Drop students.batch_number column and index while preserving all other student data.

Revision ID: 0010_remove_student_batch_number
Revises: 0009_unique_email_mobile
Create Date: 2026-12-17 16:35:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0010_remove_student_batch_number"
down_revision: Union[str, Sequence[str], None] = "0009_unique_email_mobile"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(sa.text("DROP INDEX IF EXISTS ix_students_batch_number"))
    op.drop_column("students", "batch_number")


def downgrade() -> None:
    op.add_column(
        "students",
        sa.Column("batch_number", sa.String(length=20), nullable=True),
    )
    op.create_index(
        "ix_students_batch_number",
        "students",
        ["batch_number"],
        unique=True,
    )
