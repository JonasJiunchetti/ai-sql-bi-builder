"""Dashboards and their saved charts. A run makes no AI call: guard, executor, chart check."""

from typing import Any

from fastapi import status
from sqlalchemy import Select, column, func, select, table
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from bibuilder.core.config import get_settings
from bibuilder.core.errors import ApiError
from bibuilder.modules import charts
from bibuilder.modules.connections import ConnectionUser, details_of, get_connection, run_query
from bibuilder.modules.dashboards._layout import Box, next_position
from bibuilder.modules.dashboards._models import Dashboard, DashboardChart
from bibuilder.modules.dashboards._schemas import (
    MAX_CHARTS,
    ChartCreate,
    ChartOut,
    ChartRun,
    DashboardCreate,
    DashboardDetail,
    DashboardList,
    DashboardOut,
    ExecutionError,
)
from bibuilder.modules.sqlguard import guard

# Only the name is read, so the connections module's model stays private to it.
_connections = table("connections", column("id"), column("name"))


def _name_taken(name: str) -> ApiError:
    return ApiError(
        status.HTTP_409_CONFLICT,
        "dashboard_name_taken",
        f'There is already a dashboard called "{name}". Choose another name.',
    )


async def _get(session: AsyncSession, dashboard_id: int, *, lock: bool = False) -> Dashboard:
    dashboard = await session.get(Dashboard, dashboard_id, with_for_update=lock)
    if dashboard is None:
        raise ApiError(
            status.HTTP_404_NOT_FOUND, "dashboard_not_found", "This dashboard does not exist."
        )
    return dashboard


async def _get_chart(session: AsyncSession, dashboard_id: int, chart_id: int) -> DashboardChart:
    chart = await session.get(DashboardChart, chart_id)
    if chart is None or chart.dashboard_id != dashboard_id:
        raise ApiError(
            status.HTTP_404_NOT_FOUND, "chart_not_found", "This chart is not on this dashboard."
        )
    return chart


def _summaries() -> Select[tuple[Dashboard, Any, int]]:
    chart_count = (
        select(func.count())
        .where(DashboardChart.dashboard_id == Dashboard.id)
        .correlate(Dashboard)
        .scalar_subquery()
    )
    return select(Dashboard, _connections.c.name, chart_count).join(
        _connections, _connections.c.id == Dashboard.connection_id
    )


def _out(dashboard: Dashboard, connection_name: str, chart_count: int) -> DashboardOut:
    return DashboardOut(
        id=dashboard.id,
        name=dashboard.name,
        connection_id=dashboard.connection_id,
        connection_name=connection_name,
        chart_count=chart_count,
        created_at=dashboard.created_at,
        updated_at=dashboard.updated_at,
    )


async def _summary(session: AsyncSession, dashboard_id: int) -> DashboardOut:
    row = (await session.execute(_summaries().where(Dashboard.id == dashboard_id))).one_or_none()
    if row is None:
        await _get(session, dashboard_id)  # raises the usual 404
    assert row is not None
    return _out(*row)


async def list_all(session: AsyncSession) -> DashboardList:
    rows = await session.execute(
        _summaries().order_by(Dashboard.created_at.desc(), Dashboard.id.desc())
    )
    return DashboardList(dashboards=[_out(*row) for row in rows])


async def detail(session: AsyncSession, dashboard_id: int) -> DashboardDetail:
    summary = await _summary(session, dashboard_id)
    found = await session.scalars(
        select(DashboardChart)
        .where(DashboardChart.dashboard_id == dashboard_id)
        .order_by(DashboardChart.y, DashboardChart.x, DashboardChart.id)
    )
    return DashboardDetail(
        **summary.model_dump(), charts=[ChartOut.model_validate(c) for c in found]
    )


async def _commit_name(session: AsyncSession, name: str) -> None:
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise _name_taken(name) from None


async def create(session: AsyncSession, data: DashboardCreate) -> DashboardOut:
    await get_connection(session, data.connection_id)
    if await session.scalar(select(Dashboard.id).where(Dashboard.name == data.name)):
        raise _name_taken(data.name)
    dashboard = Dashboard(name=data.name, connection_id=data.connection_id)
    session.add(dashboard)
    await _commit_name(session, data.name)
    return await _summary(session, dashboard.id)


async def rename(session: AsyncSession, dashboard_id: int, name: str) -> DashboardOut:
    dashboard = await _get(session, dashboard_id)
    if dashboard.name != name:
        taken = await session.scalar(
            select(Dashboard.id).where(Dashboard.name == name, Dashboard.id != dashboard_id)
        )
        if taken:
            raise _name_taken(name)
        dashboard.name = name
        await _commit_name(session, name)
    return await _summary(session, dashboard_id)


async def delete(session: AsyncSession, dashboard_id: int) -> None:
    await session.delete(await _get(session, dashboard_id))
    await session.commit()


async def add_chart(session: AsyncSession, dashboard_id: int, data: ChartCreate) -> ChartOut:
    # The lock keeps the count and the free position right when two saves arrive together.
    dashboard = await _get(session, dashboard_id, lock=True)
    boxes = [
        Box(*row)
        for row in await session.execute(
            select(DashboardChart.x, DashboardChart.y, DashboardChart.w, DashboardChart.h).where(
                DashboardChart.dashboard_id == dashboard_id
            )
        )
    ]
    if len(boxes) >= MAX_CHARTS:
        raise ApiError(
            status.HTTP_409_CONFLICT,
            "dashboard_full",
            f'"{dashboard.name}" already has {MAX_CHARTS} charts, the most a dashboard holds. '
            "Remove one or save to another dashboard.",
        )
    box = next_position(boxes)
    chart = DashboardChart(
        dashboard_id=dashboard_id,
        title=data.title,
        sql=data.sql,
        chart_spec=data.chart_spec.model_dump() if data.chart_spec else None,
        x=box.x,
        y=box.y,
        w=box.w,
        h=box.h,
    )
    session.add(chart)
    dashboard.updated_at = func.now()
    await session.commit()
    return ChartOut.model_validate(chart)


async def remove_chart(session: AsyncSession, dashboard_id: int, chart_id: int) -> None:
    dashboard = await _get(session, dashboard_id)
    await session.delete(await _get_chart(session, dashboard_id, chart_id))
    dashboard.updated_at = func.now()
    await session.commit()


async def run_chart(session: AsyncSession, dashboard_id: int, chart_id: int) -> ChartRun:
    """Each tile runs on its own, so one failure never hides the others."""
    dashboard = await _get(session, dashboard_id)
    chart = await _get_chart(session, dashboard_id, chart_id)
    sql, spec = chart.sql, chart.chart_spec
    connection = await get_connection(session, dashboard.connection_id)
    try:
        details = details_of(connection)
    except ApiError as error:
        return ChartRun(error=ExecutionError(code=error.code, message=error.message))
    # The query can take seconds. Do not hold an app database connection meanwhile.
    await session.close()
    try:
        query = guard(sql, row_cap=get_settings().query_row_limit)
        result = await run_query(details, query)
    except ApiError as error:
        return ChartRun(error=ExecutionError(code=error.code, message=error.message))
    if spec is None:
        # Saved as a table on purpose: nothing to check, nothing to explain.
        return ChartRun(result=result)
    checked = charts.check(spec, result.columns, result.rows)
    return ChartRun(result=result, chart=checked.chart, chart_note=checked.note)


async def using_connection(session: AsyncSession, connection_id: int) -> list[ConnectionUser]:
    """Registered with `connections` in `main.create_app()`."""
    rows = await session.execute(
        select(Dashboard.id, Dashboard.name)
        .where(Dashboard.connection_id == connection_id)
        .order_by(Dashboard.name)
    )
    return [ConnectionUser(id=row.id, name=row.name) for row in rows]
