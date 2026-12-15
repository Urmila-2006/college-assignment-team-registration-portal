"""Add rate_limit_buckets, team_clear_audit_logs, and unique normalized profile indexes.

Revision ID: 0004_upgrades
Revises: 0003_add_email_logs
Create Date: 2026-12-15 18:45:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0004_upgrades"
down_revision: Union[str, Sequence[str], None] = "0003_add_email_logs"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "rate_limit_buckets",
        sa.Column("bucket_key", sa.String(length=255), nullable=False),
        sa.Column("window_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "count",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("1"),
        ),
        sa.PrimaryKeyConstraint("bucket_key"),
    )

    op.create_table(
        "team_clear_audit_logs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("admin_id", sa.Integer(), nullable=True),
        sa.Column("admin_username", sa.String(length=80), nullable=False),
        sa.Column("previous_team_number", sa.String(length=20), nullable=False),
        sa.Column("group_name", sa.String(length=20), nullable=False),
        sa.Column("team_size", sa.Integer(), nullable=False),
        sa.Column("members_snapshot", sa.Text(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column(
            "cleared_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["admin_id"], ["admins.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_team_clear_audit_logs_previous_team_number",
        "team_clear_audit_logs",
        ["previous_team_number"],
    )

    conn = op.get_bind()

    # Phase 8: Safely normalize existing registration numbers to uppercase if no collision
    conn.execute(
        sa.text(
            """
            UPDATE students
            SET registration_number = UPPER(TRIM(registration_number))
            WHERE registration_number <> UPPER(TRIM(registration_number))
              AND NOT EXISTS (
                  SELECT 1 FROM students s2
                  WHERE s2.id <> students.id
                    AND UPPER(TRIM(s2.registration_number)) = UPPER(TRIM(students.registration_number))
              )
            """
        )
    )
    conn.execute(
        sa.text(
            """
            UPDATE team_members
            SET registration_number = UPPER(TRIM(registration_number))
            WHERE registration_number <> UPPER(TRIM(registration_number))
              AND NOT EXISTS (
                  SELECT 1 FROM team_members m2
                  WHERE m2.id <> team_members.id
                    AND UPPER(TRIM(m2.registration_number)) = UPPER(TRIM(team_members.registration_number))
              )
            """
        )
    )

    # Phase 4: Identify any existing duplicate GitHub or LinkedIn URLs before creating unique indexes
    dup_github_rows = conn.execute(
        sa.text(
            """
            SELECT id, registration_number, LOWER(TRIM(TRAILING '/' FROM TRIM(github_url))) AS norm_url
            FROM (
                SELECT id, registration_number, github_url,
                       ROW_NUMBER() OVER (
                           PARTITION BY LOWER(TRIM(TRAILING '/' FROM TRIM(github_url)))
                           ORDER BY id
                       ) AS rn
                FROM team_members
                WHERE github_url IS NOT NULL AND TRIM(github_url) <> ''
            ) ranked
            WHERE rn > 1
            """
        )
    ).fetchall()

    dup_linkedin_rows = conn.execute(
        sa.text(
            """
            SELECT id, registration_number, LOWER(TRIM(TRAILING '/' FROM TRIM(linkedin_url))) AS norm_url
            FROM (
                SELECT id, registration_number, linkedin_url,
                       ROW_NUMBER() OVER (
                           PARTITION BY LOWER(TRIM(TRAILING '/' FROM TRIM(linkedin_url)))
                           ORDER BY id
                       ) AS rn
                FROM team_members
                WHERE linkedin_url IS NOT NULL AND TRIM(linkedin_url) <> ''
            ) ranked
            WHERE rn > 1
            """
        )
    ).fetchall()

    # Normalize existing URLs in place before indexing
    conn.execute(
        sa.text(
            """
            UPDATE team_members
            SET github_url = LOWER(TRIM(TRAILING '/' FROM TRIM(github_url))),
                linkedin_url = LOWER(TRIM(TRAILING '/' FROM TRIM(linkedin_url)))
            """
        )
    )

    if dup_github_rows:
        dup_ids = ", ".join(str(int(r[0])) for r in dup_github_rows)
        print(f"[0004_upgrades] Legacy duplicate GitHub URLs preserved for team_member ids: {dup_ids}")
        op.execute(
            f"CREATE UNIQUE INDEX uq_team_members_github_url_lower ON team_members (LOWER(github_url)) WHERE id NOT IN ({dup_ids})"
        )
    else:
        op.execute(
            "CREATE UNIQUE INDEX uq_team_members_github_url_lower ON team_members (LOWER(github_url))"
        )

    if dup_linkedin_rows:
        dup_ids = ", ".join(str(int(r[0])) for r in dup_linkedin_rows)
        print(f"[0004_upgrades] Legacy duplicate LinkedIn URLs preserved for team_member ids: {dup_ids}")
        op.execute(
            f"CREATE UNIQUE INDEX uq_team_members_linkedin_url_lower ON team_members (LOWER(linkedin_url)) WHERE id NOT IN ({dup_ids})"
        )
    else:
        op.execute(
            "CREATE UNIQUE INDEX uq_team_members_linkedin_url_lower ON team_members (LOWER(linkedin_url))"
        )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS uq_team_members_linkedin_url_lower")
    op.execute("DROP INDEX IF EXISTS uq_team_members_github_url_lower")
    op.drop_index(
        "ix_team_clear_audit_logs_previous_team_number",
        table_name="team_clear_audit_logs",
    )
    op.drop_table("team_clear_audit_logs")
    op.drop_table("rate_limit_buckets")
