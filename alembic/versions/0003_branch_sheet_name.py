"""Add required branches.sheet_name column.

Revision ID: 0003_branch_sheet_name
Revises: 0002_branch_code_age_groups
Create Date: 2026-12-19 14:46:00+03:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0003_branch_sheet_name"
down_revision: str | Sequence[str] | None = "0002_branch_code_age_groups"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("branches", sa.Column("sheet_name", sa.String(length=150), nullable=True))
    op.execute(sa.text("UPDATE branches SET sheet_name = name WHERE sheet_name IS NULL"))
    op.alter_column("branches", "sheet_name", existing_type=sa.String(length=150), nullable=False)


def downgrade() -> None:
    op.drop_column("branches", "sheet_name")
