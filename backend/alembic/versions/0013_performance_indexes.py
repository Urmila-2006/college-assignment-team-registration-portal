"""Add non-duplicate performance indexes for high-concurrency queries.

Revision ID: 0013_performance_indexes
Revises: 0012_portal_server_config
Create Date: 2026-12-17 20:45:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0013_performance_indexes"
down_revision: Union[str, Sequence[str], None] = "0012_portal_server_config"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _existing_indexes(table_name: str) -> set[str]:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    return {
        idx["name"]
        for idx in inspector.get_indexes(table_name)
        if idx.get("name")
    }


def upgrade() -> None:
    if "ix_teams_submitted_at" not in _existing_indexes("teams"):
        op.create_index(
            "ix_teams_submitted_at", "teams", ["submitted_at"], unique=False
        )

    if "ix_team_members_section_team_id" not in _existing_indexes("team_members"):
        op.create_index(
            "ix_team_members_section_team_id",
            "team_members",
            ["section", "team_id"],
            unique=False,
        )

    if "ix_email_logs_status_updated_at" not in _existing_indexes("email_logs"):
        op.create_index(
            "ix_email_logs_status_updated_at",
            "email_logs",
            ["status", "updated_at"],
            unique=False,
        )

    if "ix_rate_limit_buckets_window_start" not in _existing_indexes("rate_limit_buckets"):
        op.create_index(
            "ix_rate_limit_buckets_window_start",
            "rate_limit_buckets",
            ["window_start"],
            unique=False,
        )


def downgrade() -> None:
    if "ix_rate_limit_buckets_window_start" in _existing_indexes("rate_limit_buckets"):
        op.drop_index("ix_rate_limit_buckets_window_start", table_name="rate_limit_buckets")
    if "ix_email_logs_status_updated_at" in _existing_indexes("email_logs"):
        op.drop_index("ix_email_logs_status_updated_at", table_name="email_logs")
    if "ix_team_members_section_team_id" in _existing_indexes("team_members"):
        op.drop_index("ix_team_members_section_team_id", table_name="team_members")
    if "ix_teams_submitted_at" in _existing_indexes("teams"):
        op.drop_index("ix_teams_submitted_at", table_name="teams")
