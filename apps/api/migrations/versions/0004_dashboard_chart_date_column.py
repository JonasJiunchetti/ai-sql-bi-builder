"""The date column a dashboard chart is filtered by.

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-19

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004"
down_revision: str | Sequence[str] | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # {schema, table, column}. Null means no date filter.
    op.add_column("dashboard_charts", sa.Column("date_column", postgresql.JSONB(), nullable=True))


def downgrade() -> None:
    op.drop_column("dashboard_charts", "date_column")
