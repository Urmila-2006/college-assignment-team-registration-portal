"""Switch team numbering to unified 24CSE001 series and convert legacy team numbers.

Revision ID: 0008_team_batch_series
Revises: 0007_batch_number_audit
Create Date: 2026-12-17 01:30:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0008_team_batch_series"
down_revision: Union[str, Sequence[str], None] = "0007_batch_number_audit"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        sa.text(
            """
            WITH max_seq AS (
                SELECT COALESCE(
                    MAX(CAST(SUBSTRING(team_number FROM 6) AS INTEGER)),
                    0
                ) AS base_num
                FROM teams
                WHERE team_number ~ '^24CSE[0-9]+$'
            ),
            numbered AS (
                SELECT
                    t.id,
                    '24CSE' || LPAD(
                        (
                            (SELECT base_num FROM max_seq)
                            + ROW_NUMBER() OVER (ORDER BY t.id ASC)
                        )::text,
                        3,
                        '0'
                    ) AS new_team_number
                FROM teams t
                WHERE t.team_number !~ '^24CSE[0-9]+$'
            )
            UPDATE teams AS target
            SET team_number = numbered.new_team_number
            FROM numbered
            WHERE target.id = numbered.id
            """
        )
    )

    op.execute(
        sa.text(
            """
            INSERT INTO team_counters (group_name, prefix, last_number, updated_at)
            SELECT
                '24CSE',
                '24CSE',
                COALESCE(
                    MAX(CAST(SUBSTRING(team_number FROM 6) AS INTEGER)),
                    0
                ),
                NOW()
            FROM teams
            WHERE team_number ~ '^24CSE[0-9]+$'
            ON CONFLICT (group_name) DO UPDATE
            SET
                prefix = '24CSE',
                last_number = GREATEST(team_counters.last_number, EXCLUDED.last_number),
                updated_at = NOW()
            """
        )
    )


def downgrade() -> None:
    op.execute(
        sa.text("DELETE FROM team_counters WHERE group_name = '24CSE'")
    )
