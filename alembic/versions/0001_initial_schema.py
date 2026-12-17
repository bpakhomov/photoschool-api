"""Initial schema and seed roles.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-17 17:40:00+03:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0001_initial_schema"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

access_source_enum = postgresql.ENUM(
    "web",
    "max_bot",
    "cli",
    name="access_source",
    create_type=False,
)
application_status_enum = postgresql.ENUM(
    "new",
    "in_progress",
    "confirmed",
    "rejected",
    "completed",
    name="application_status",
    create_type=False,
)


def upgrade() -> None:
    bind = op.get_bind()
    access_source_enum.create(bind, checkfirst=True)
    application_status_enum.create(bind, checkfirst=True)

    op.create_table(
        "roles",
        sa.Column("id", sa.SmallInteger(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=50), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_roles"),
        sa.UniqueConstraint("name", name="uq_roles_name"),
    )

    op.create_table(
        "users",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("role_id", sa.SmallInteger(), nullable=False),
        sa.Column("login", sa.String(length=64), nullable=True),
        sa.Column("password_hash", sa.String(length=255), nullable=True),
        sa.Column("full_name", sa.String(length=150), nullable=True),
        sa.Column("max_id", sa.BigInteger(), nullable=True),
        sa.Column("max_chat_id", sa.BigInteger(), nullable=True),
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
        sa.CheckConstraint(
            "(login IS NULL) = (password_hash IS NULL)",
            name="ck_users_login_and_password_pair",
        ),
        sa.CheckConstraint(
            "login IS NOT NULL OR max_id IS NOT NULL",
            name="ck_users_at_least_one_identity",
        ),
        sa.ForeignKeyConstraint(
            ["role_id"],
            ["roles.id"],
            name="fk_users_role_id_roles",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_users"),
        sa.UniqueConstraint("login", name="uq_users_login"),
        sa.UniqueConstraint("max_id", name="uq_users_max_id"),
    )
    op.create_index("ix_users_role_id", "users", ["role_id"], unique=False)
    op.create_index(
        "ix_users_max_chat_id",
        "users",
        ["max_chat_id"],
        unique=False,
        postgresql_where=sa.text("max_chat_id IS NOT NULL"),
    )

    op.create_table(
        "branches",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("address", sa.String(length=300), nullable=True),
        sa.Column("phone", sa.String(length=32), nullable=True),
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
        sa.ForeignKeyConstraint(
            ["created_by_id"],
            ["users.id"],
            name="fk_branches_created_by_id_users",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["updated_by_id"],
            ["users.id"],
            name="fk_branches_updated_by_id_users",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_branches"),
        sa.UniqueConstraint("name", name="uq_branches_name"),
    )
    op.create_index("ix_branches_created_by_id", "branches", ["created_by_id"], unique=False)
    op.create_index("ix_branches_is_active", "branches", ["is_active"], unique=False)

    op.create_table(
        "applications",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("branch_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=True),
        sa.Column(
            "status",
            application_status_enum,
            server_default="confirmed",
            nullable=False,
        ),
        sa.Column("age_group", sa.String(length=50), nullable=False),
        sa.Column("child_name", sa.String(length=150), nullable=False),
        sa.Column("child_age", sa.SmallInteger(), nullable=False),
        sa.Column("parent_name", sa.String(length=150), nullable=False),
        sa.Column("parent_phone", sa.String(length=32), nullable=False),
        sa.Column("trial_date", sa.Date(), nullable=True),
        sa.Column("comment", sa.Text(), server_default=sa.text("''"), nullable=False),
        sa.Column("status_changed_by_id", sa.BigInteger(), nullable=True),
        sa.Column("status_changed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status_changed_via", access_source_enum, nullable=True),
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
            "child_age >= 1 AND child_age <= 99",
            name="ck_applications_child_age_range",
        ),
        sa.ForeignKeyConstraint(
            ["branch_id"],
            ["branches.id"],
            name="fk_applications_branch_id_branches",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_applications_user_id_users",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["created_by_id"],
            ["users.id"],
            name="fk_applications_created_by_id_users",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["updated_by_id"],
            ["users.id"],
            name="fk_applications_updated_by_id_users",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["status_changed_by_id"],
            ["users.id"],
            name="fk_applications_status_changed_by_id_users",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_applications"),
    )
    op.create_index(
        "ix_applications_filters",
        "applications",
        ["branch_id", "age_group", "trial_date", "status"],
        unique=False,
    )
    op.create_index(
        "ix_applications_created_at_desc",
        "applications",
        [sa.text("created_at DESC")],
        unique=False,
    )
    op.create_index("ix_applications_user_id", "applications", ["user_id"], unique=False)
    op.create_index("ix_applications_created_via", "applications", ["created_via"], unique=False)

    op.create_table(
        "refresh_tokens",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_refresh_tokens_user_id_users",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_refresh_tokens"),
        sa.UniqueConstraint("token_hash", name="uq_refresh_tokens_token_hash"),
    )
    op.create_index("ix_refresh_tokens_user_id", "refresh_tokens", ["user_id"], unique=False)

    op.create_table(
        "max_link_tokens",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("created_by_id", sa.BigInteger(), nullable=False),
        sa.Column("code_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_max_link_tokens_user_id_users",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["created_by_id"],
            ["users.id"],
            name="fk_max_link_tokens_created_by_id_users",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_max_link_tokens"),
        sa.UniqueConstraint("code_hash", name="uq_max_link_tokens_code_hash"),
    )
    op.create_index("ix_max_link_tokens_user_id", "max_link_tokens", ["user_id"], unique=False)

    op.execute(
        sa.text(
            """
            INSERT INTO roles (name, description) VALUES
                ('master_manager', 'Senior manager with full access to managers and branches'),
                ('manager', 'Photoschool manager working with applications'),
                ('user', 'MAX messenger user / parent')
            ON CONFLICT (name) DO NOTHING
            """
        )
    )


def downgrade() -> None:
    op.drop_table("max_link_tokens")
    op.drop_table("refresh_tokens")
    op.drop_table("applications")
    op.drop_table("branches")
    op.drop_table("users")
    op.drop_table("roles")
    bind = op.get_bind()
    application_status_enum.drop(bind, checkfirst=True)
    access_source_enum.drop(bind, checkfirst=True)
