"""Backfill registered team members' email, mobile_number, and cgpa onto students table.

Revision ID: 0011_sync_registered_student_contacts
Revises: 0010_remove_student_batch_number
Create Date: 2026-12-17 18:40:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0011_sync_student_contacts"
down_revision: Union[str, Sequence[str], None] = "0010_remove_student_batch_number"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        sa.text(
            """
            UPDATE students AS s
            SET email = lower(trim(tm.email)),
                mobile_number = trim(tm.mobile_number),
                cgpa = COALESCE(s.cgpa, tm.cgpa)
            FROM team_members AS tm
            WHERE tm.student_id = s.id
              AND (
                  s.email IS DISTINCT FROM lower(trim(tm.email))
                  OR s.mobile_number IS DISTINCT FROM trim(tm.mobile_number)
                  OR s.cgpa IS NULL
              )
            """
        )
    )


def downgrade() -> None:
    pass
