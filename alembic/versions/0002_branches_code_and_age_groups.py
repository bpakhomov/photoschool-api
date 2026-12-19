"""Add branches.code, age_groups table, applications.age_group_id and sheet_exported_at.

Revision ID: 0002_branch_code_age_groups
Revises: 0001_initial_schema
Create Date: 2026-12-19 14:30:00+03:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0002_branch_code_age_groups"
down_revision: str | Sequence[str] | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

access_source_enum = postgresql.ENUM(
    "web",
    "max_bot",
    "cli",
    name="access_source",
    create_type=False,
)


def upgrade() -> None:
    op.add_column("branches", sa.Column("code", sa.String(length=50), nullable=True))
    op.execute(sa.text("UPDATE branches SET code = 'BR-' || id WHERE code IS NULL"))
    op.alter_column("branches", "code", existing_type=sa.String(length=50), nullable=False)
    op.create_unique_constraint("uq_branches_code", "branches", ["code"])

    op.create_table(
        "age_groups",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("code", sa.String(length=50), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("min_age", sa.SmallInteger(), nullable=True),
        sa.Column("max_age", sa.SmallInteger(), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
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
        sa.Column("created_by_id", sa.BigInteger(), nullable=True),
        sa.Column("updated_by_id", sa.BigInteger(), nullable=True),
        sa.Column(
            "created_via",
            access_source_enum,
            server_default="web",
            nullable=False,
        ),
        sa.Column("updated_via", access_source_enum, nullable=True),
        sa.CheckConstraint(
            "min_age IS NULL OR max_age IS NULL OR min_age <= max_age",
            name="ck_age_groups_age_range_order",
        ),
        sa.ForeignKeyConstraint(
            ["created_by_id"],
            ["users.id"],
            name="fk_age_groups_created_by_id_users",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["updated_by_id"],
            ["users.id"],
            name="fk_age_groups_updated_by_id_users",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_age_groups"),
        sa.UniqueConstraint("code", name="uq_age_groups_code"),
        sa.UniqueConstraint("name", name="uq_age_groups_name"),
    )
    op.create_index("ix_age_groups_is_active", "age_groups", ["is_active"], unique=False)

    op.drop_index("ix_applications_filters", table_name="applications")
    op.add_column("applications", sa.Column("age_group_id", sa.Integer(), nullable=True))
    op.add_column(
        "applications",
        sa.Column("sheet_exported_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_foreign_key(
        "fk_applications_age_group_id_age_groups",
        "applications",
        "age_groups",
        ["age_group_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.drop_column("applications", "age_group")
    op.create_index(
        "ix_applications_filters",
        "applications",
        ["branch_id", "age_group_id", "trial_date", "status"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_applications_filters", table_name="applications")
    op.add_column(
        "applications",
        sa.Column("age_group", sa.String(length=50), server_default="", nullable=False),
    )
    op.drop_constraint(
        "fk_applications_age_group_id_age_groups",
        "applications",
        type_="foreignkey",
    )
    op.drop_column("applications", "sheet_exported_at")
    op.drop_column("applications", "age_group_id")
    op.create_index(
        "ix_applications_filters",
        "applications",
        ["branch_id", "age_group", "trial_date", "status"],
        unique=False,
    )

    op.drop_index("ix_age_groups_is_active", table_name="age_groups")
    op.drop_table("age_groups")

    op.drop_constraint("uq_branches_code", "branches", type_="unique")
    op.drop_column("branches", "code")
