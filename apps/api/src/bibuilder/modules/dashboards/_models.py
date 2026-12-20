from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, ForeignKey, Identity, String, Text, false, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from bibuilder.core.db import Base


class Dashboard(Base):
    __tablename__ = "dashboards"

    id: Mapped[int] = mapped_column(Identity(always=True), primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    # A forced connection delete removes its dashboards (docs/architecture.md, "Dashboards").
    connection_id: Mapped[int] = mapped_column(
        ForeignKey("connections.id", ondelete="CASCADE"), index=True
    )
    owner_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    """Null only for a dashboard saved before M3 and not yet given to the first admin."""
    shared_with_everyone: Mapped[bool] = mapped_column(Boolean, server_default=false())
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class DashboardShare(Base):
    """A user, besides the owner and admins, who may open the dashboard (F013). View only."""

    __tablename__ = "dashboard_shares"

    dashboard_id: Mapped[int] = mapped_column(
        ForeignKey("dashboards.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True, index=True
    )


class DashboardChart(Base):
    """SQL as written, the chart spec and a grid position. Never result rows."""

    __tablename__ = "dashboard_charts"

    id: Mapped[int] = mapped_column(Identity(always=True), primary_key=True)
    dashboard_id: Mapped[int] = mapped_column(
        ForeignKey("dashboards.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str] = mapped_column(String(200))
    sql: Mapped[str] = mapped_column(Text)
    chart_spec: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    """Null: the tile is a table."""
    date_column: Mapped[dict[str, str] | None] = mapped_column(JSONB)
    """{schema, table, column} the dashboard's date range filters. Null: no date filter."""
    x: Mapped[int]
    y: Mapped[int]
    w: Mapped[int]
    h: Mapped[int]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
