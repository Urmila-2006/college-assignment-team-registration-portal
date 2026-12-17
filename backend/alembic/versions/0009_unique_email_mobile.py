"""Enforce unique normalized email and mobile_number constraints on students and team_members.

Revision ID: 0009_unique_email_mobile
Revises: 0008_team_batch_series
Create Date: 2026-12-17 15:25:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0009_unique_email_mobile"
down_revision: Union[str, Sequence[str], None] = "0008_team_batch_series"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()

    dup_tm_emails = bind.execute(
        sa.text(
            """
            SELECT lower(trim(email)), count(*)
            FROM team_members
            GROUP BY lower(trim(email))
            HAVING count(*) > 1
            """
        )
    ).fetchall()
    dup_tm_mobiles = bind.execute(
        sa.text(
            """
            SELECT trim(mobile_number), count(*)
            FROM team_members
            GROUP BY trim(mobile_number)
            HAVING count(*) > 1
            """
        )
    ).fetchall()
    dup_st_emails = bind.execute(
        sa.text(
            """
            SELECT lower(trim(email)), count(*)
            FROM students
            WHERE email IS NOT NULL AND trim(email) <> ''
            GROUP BY lower(trim(email))
            HAVING count(*) > 1
            """
        )
    ).fetchall()
    dup_st_mobiles = bind.execute(
        sa.text(
            """
            SELECT trim(mobile_number), count(*)
            FROM students
            WHERE mobile_number IS NOT NULL AND trim(mobile_number) <> ''
            GROUP BY trim(mobile_number)
            HAVING count(*) > 1
            """
        )
    ).fetchall()

    if dup_tm_emails or dup_tm_mobiles or dup_st_emails or dup_st_mobiles:
        raise RuntimeError(
            "Cannot apply unique email/mobile indexes because duplicate records exist: "
            f"team_member_emails={dup_tm_emails}, team_member_mobiles={dup_tm_mobiles}, "
            f"student_emails={dup_st_emails}, student_mobiles={dup_st_mobiles}. "
            "No existing student or team data was deleted."
        )

    op.execute(
        sa.text(
            """
            UPDATE team_members
            SET email = lower(trim(email)),
                mobile_number = trim(mobile_number)
            """
        )
    )
    op.execute(
        sa.text(
            """
            UPDATE students
            SET email = NULLIF(lower(trim(email)), ''),
                mobile_number = NULLIF(trim(mobile_number), '')
            WHERE email IS NOT NULL OR mobile_number IS NOT NULL
            """
        )
    )

    op.create_index(
        "uq_team_members_email_lower",
        "team_members",
        [sa.text("lower(email)")],
        unique=True,
    )
    op.create_index(
        "uq_team_members_mobile_number",
        "team_members",
        ["mobile_number"],
        unique=True,
    )
    op.create_index(
        "uq_students_email_lower_not_null",
        "students",
        [sa.text("lower(email)")],
        unique=True,
        postgresql_where=sa.text("email IS NOT NULL AND email <> ''"),
        sqlite_where=sa.text("email IS NOT NULL AND email <> ''"),
    )
    op.create_index(
        "uq_students_mobile_not_null",
        "students",
        ["mobile_number"],
        unique=True,
        postgresql_where=sa.text("mobile_number IS NOT NULL AND mobile_number <> ''"),
        sqlite_where=sa.text("mobile_number IS NOT NULL AND mobile_number <> ''"),
    )


def downgrade() -> None:
    op.drop_index("uq_students_mobile_not_null", table_name="students")
    op.drop_index("uq_students_email_lower_not_null", table_name="students")
    op.drop_index("uq_team_members_mobile_number", table_name="team_members")
    op.drop_index("uq_team_members_email_lower", table_name="team_members")
