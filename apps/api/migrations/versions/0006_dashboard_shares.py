"""Who sees each dashboard: everyone, or named users.

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-20

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0006"
down_revision: str | Sequence[str] | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "dashboards",
        sa.Column("shared_with_everyone", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    # Deleting the dashboard or the user removes the share.
    op.create_table(
        "dashboard_shares",
        sa.Column(
            "dashboard_id",
            sa.Integer(),
            sa.ForeignKey("dashboards.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            primary_key=True,
        ),
    )
    op.create_index("ix_dashboard_shares_user_id", "dashboard_shares", ["user_id"])


def downgrade() -> None:
    op.drop_index("ix_dashboard_shares_user_id", "dashboard_shares")
    op.drop_table("dashboard_shares")
    op.drop_column("dashboards", "shared_with_everyone")
