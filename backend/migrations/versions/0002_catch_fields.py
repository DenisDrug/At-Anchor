"""add catch fields to notes

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-01
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "notes",
        sa.Column("fish", sa.Text(), nullable=False, server_default=sa.text("''")),
    )
    op.add_column(
        "notes",
        sa.Column(
            "fish_count",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
    )
    op.add_column(
        "notes",
        sa.Column(
            "weight_kg",
            sa.Float(),
            nullable=False,
            server_default=sa.text("0"),
        ),
    )


def downgrade() -> None:
    op.drop_column("notes", "weight_kg")
    op.drop_column("notes", "fish_count")
    op.drop_column("notes", "fish")
