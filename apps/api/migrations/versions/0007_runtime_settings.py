"""Runtime settings an admin manages, their audit trail and a version counter.

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-20

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0007"
down_revision: str | Sequence[str] | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Secret values are Fernet tokens (core/crypto.py); the others are plain text.
    op.create_table(
        "settings",
        sa.Column("key", sa.String(64), primary_key=True),
        sa.Column("value", sa.Text(), nullable=False),
        sa.Column("is_secret", sa.Boolean(), nullable=False),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column("updated_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL")),
    )
    # Never a value, old or new.
    op.create_table(
        "settings_audit",
        sa.Column("id", sa.Integer(), sa.Identity(always=True), primary_key=True),
        sa.Column("key", sa.String(64), nullable=False),
        sa.Column("action", sa.String(10), nullable=False),
        sa.Column("changed_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("via", sa.String(10), nullable=False, server_default="app"),
        sa.Column(
            "changed_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.CheckConstraint("action IN ('created', 'updated', 'deleted')", name="action_known"),
        sa.CheckConstraint("via IN ('app', 'import')", name="via_known"),
    )
    op.create_index("ix_settings_audit_key", "settings_audit", ["key"])
    # One row; every write adds one, and each request compares it with its cached copy.
    op.create_table(
        "settings_version",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("version", sa.BigInteger(), nullable=False),
        sa.CheckConstraint("id = 1", name="one_row"),
    )
    op.execute("INSERT INTO settings_version (id, version) VALUES (1, 0)")


def downgrade() -> None:
    op.drop_table("settings_version")
    op.drop_index("ix_settings_audit_key", "settings_audit")
    op.drop_table("settings_audit")
    op.drop_table("settings")
