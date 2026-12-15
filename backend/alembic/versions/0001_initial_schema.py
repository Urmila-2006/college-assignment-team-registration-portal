"""Initial PostgreSQL schema for College Team Registration Portal.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-14 00:00:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0001_initial_schema"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "students",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("registration_number", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("date_of_birth", sa.Date(), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column(
            "is_password_set",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column("gender", sa.String(length=10), nullable=True),
        sa.Column("mobile_number", sa.String(length=20), nullable=True),
        sa.Column("email", sa.String(length=255), nullable=True),
        sa.Column("cgpa", sa.Numeric(precision=4, scale=2), nullable=True),
        sa.Column("section", sa.String(length=10), nullable=True),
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
        sa.CheckConstraint(
            "gender IS NULL OR gender IN ('Male', 'Female')",
            name="ck_students_gender",
        ),
        sa.CheckConstraint(
            "section IS NULL OR section IN ('A1', 'A2', 'A3', 'A4', 'A5', 'A6')",
            name="ck_students_section",
        ),
        sa.CheckConstraint(
            "cgpa IS NULL OR (cgpa >= 0 AND cgpa <= 10)",
            name="ck_students_cgpa",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("registration_number"),
    )
    op.create_index("ix_students_id", "students", ["id"], unique=False)
    op.create_index(
        "ix_students_registration_number",
        "students",
        ["registration_number"],
        unique=True,
    )
    op.create_index("ix_students_section", "students", ["section"], unique=False)

    op.create_table(
        "admins",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("username", sa.String(length=80), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("full_name", sa.String(length=150), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column(
            "is_active",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email"),
        sa.UniqueConstraint("username"),
    )
    op.create_index("ix_admins_id", "admins", ["id"], unique=False)
    op.create_index("ix_admins_username", "admins", ["username"], unique=True)

    op.create_table(
        "team_counters",
        sa.Column("group_name", sa.String(length=20), nullable=False),
        sa.Column("prefix", sa.String(length=10), nullable=False),
        sa.Column(
            "last_number",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint("last_number >= 0", name="ck_team_counters_non_negative"),
        sa.PrimaryKeyConstraint("group_name"),
    )

    op.create_table(
        "teams",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("team_number", sa.String(length=20), nullable=False),
        sa.Column("group_name", sa.String(length=20), nullable=False),
        sa.Column("team_size", sa.Integer(), nullable=False),
        sa.Column("leader_student_id", sa.Integer(), nullable=False),
        sa.Column(
            "is_locked",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
        sa.Column(
            "submitted_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "group_name IN ('Group A', 'Group B')", name="ck_teams_group_name"
        ),
        sa.CheckConstraint("team_size BETWEEN 2 AND 4", name="ck_teams_team_size"),
        sa.ForeignKeyConstraint(
            ["leader_student_id"], ["students.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("leader_student_id"),
        sa.UniqueConstraint("team_number"),
    )
    op.create_index("ix_teams_id", "teams", ["id"], unique=False)
    op.create_index("ix_teams_team_number", "teams", ["team_number"], unique=True)
    op.create_index("ix_teams_group_name", "teams", ["group_name"], unique=False)
    op.create_index("ix_teams_team_size", "teams", ["team_size"], unique=False)
    op.create_index(
        "ix_teams_group_size", "teams", ["group_name", "team_size"], unique=False
    )

    op.create_table(
        "team_members",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("team_id", sa.Integer(), nullable=False),
        sa.Column("student_id", sa.Integer(), nullable=False),
        sa.Column(
            "is_leader",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column("member_order", sa.Integer(), nullable=False),
        sa.Column("student_name", sa.String(length=150), nullable=False),
        sa.Column("registration_number", sa.String(length=32), nullable=False),
        sa.Column("gender", sa.String(length=10), nullable=False),
        sa.Column("mobile_number", sa.String(length=20), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("cgpa", sa.Numeric(precision=4, scale=2), nullable=False),
        sa.Column("section", sa.String(length=10), nullable=False),
        sa.Column("group_name", sa.String(length=20), nullable=False),
        sa.Column("github_url", sa.String(length=500), nullable=False),
        sa.Column("linkedin_url", sa.String(length=500), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "gender IN ('Male', 'Female')", name="ck_team_members_gender"
        ),
        sa.CheckConstraint(
            "section IN ('A1', 'A2', 'A3', 'A4', 'A5', 'A6')",
            name="ck_team_members_section",
        ),
        sa.CheckConstraint(
            "group_name IN ('Group A', 'Group B')",
            name="ck_team_members_group_name",
        ),
        sa.CheckConstraint("cgpa >= 0 AND cgpa <= 10", name="ck_team_members_cgpa"),
        sa.CheckConstraint(
            "member_order BETWEEN 1 AND 4", name="ck_team_members_order"
        ),
        sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["team_id"], ["teams.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("registration_number"),
        sa.UniqueConstraint("student_id"),
        sa.UniqueConstraint("team_id", "member_order", name="uq_team_member_order"),
    )
    op.create_index("ix_team_members_id", "team_members", ["id"], unique=False)
    op.create_index(
        "ix_team_members_team_id", "team_members", ["team_id"], unique=False
    )
    op.create_index(
        "ix_team_members_student_id", "team_members", ["student_id"], unique=True
    )
    op.create_index(
        "ix_team_members_registration_number",
        "team_members",
        ["registration_number"],
        unique=True,
    )
    op.create_index(
        "ix_team_members_section", "team_members", ["section"], unique=False
    )

    op.create_table(
        "terms_acceptance",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("team_id", sa.Integer(), nullable=False),
        sa.Column("leader_student_id", sa.Integer(), nullable=False),
        sa.Column(
            "accepted",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
        sa.Column("confirmation_text", sa.Text(), nullable=False),
        sa.Column(
            "accepted_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("ip_address", sa.String(length=64), nullable=True),
        sa.ForeignKeyConstraint(
            ["leader_student_id"], ["students.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(["team_id"], ["teams.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("team_id"),
    )
    op.create_index(
        "ix_terms_acceptance_id", "terms_acceptance", ["id"], unique=False
    )

    # Seed initial atomic counters for Group A and Group B
    op.execute(
        sa.text(
            "INSERT INTO team_counters (group_name, prefix, last_number) "
            "VALUES ('Group A', 'GA', 0), ('Group B', 'GB', 0) "
            "ON CONFLICT (group_name) DO NOTHING"
        )
    )


def downgrade() -> None:
    op.drop_index("ix_terms_acceptance_id", table_name="terms_acceptance")
    op.drop_table("terms_acceptance")
    op.drop_index("ix_team_members_section", table_name="team_members")
    op.drop_index("ix_team_members_registration_number", table_name="team_members")
    op.drop_index("ix_team_members_student_id", table_name="team_members")
    op.drop_index("ix_team_members_team_id", table_name="team_members")
    op.drop_index("ix_team_members_id", table_name="team_members")
    op.drop_table("team_members")
    op.drop_index("ix_teams_group_size", table_name="teams")
    op.drop_index("ix_teams_team_size", table_name="teams")
    op.drop_index("ix_teams_group_name", table_name="teams")
    op.drop_index("ix_teams_team_number", table_name="teams")
    op.drop_index("ix_teams_id", table_name="teams")
    op.drop_table("teams")
    op.drop_table("team_counters")
    op.drop_index("ix_admins_username", table_name="admins")
    op.drop_index("ix_admins_id", table_name="admins")
    op.drop_table("admins")
    op.drop_index("ix_students_section", table_name="students")
    op.drop_index("ix_students_registration_number", table_name="students")
    op.drop_index("ix_students_id", table_name="students")
    op.drop_table("students")
