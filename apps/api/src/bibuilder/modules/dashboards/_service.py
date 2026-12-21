"""Dashboards and their saved charts. A run makes no AI call: guard, executor, chart check."""

from typing import Any, Literal

from fastapi import status
from sqlalchemy import ColumnElement, Select, column, exists, func, or_, select, table, true, update
from sqlalchemy import delete as delete_rows
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from bibuilder.core.errors import ApiError
from bibuilder.modules import charts
from bibuilder.modules.accounts import Holding, User
from bibuilder.modules.connections import (
    ConnectionDetails,
    ConnectionUser,
    details_of,
    get_connection,
    read_schema,
    run_query,
)
from bibuilder.modules.dashboards._layout import (
    Box,
    LayoutError,
    Placement,
    check_layout,
    next_position,
)
from bibuilder.modules.dashboards._models import Dashboard, DashboardChart, DashboardShare
from bibuilder.modules.dashboards._schemas import (
    MAX_CHARTS,
    ChartCreate,
    ChartOut,
    ChartRun,
    ChartRunRequest,
    DashboardCreate,
    DashboardDetail,
    DashboardList,
    DashboardOut,
    DateColumn,
    DateColumnCandidate,
    DateColumnCandidates,
    DateColumnsRequest,
    ExecutionError,
    LayoutUpdate,
    SharedUser,
    Shares,
    SharesUpdate,
    TileUpdate,
)
from bibuilder.modules.settings import RuntimeSettings
from bibuilder.modules.sqlguard import add_date_range, guard, tables_read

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


def _shared_with(user_id: int) -> ColumnElement[bool]:
    return exists().where(
        DashboardShare.dashboard_id == Dashboard.id, DashboardShare.user_id == user_id
    )


def _visible_to(user: User) -> ColumnElement[bool]:
    """Owner, admins, everyone when shared with everyone, and each user it is shared with (F013)."""
    if user.role == "admin":
        return true()
    return or_(Dashboard.owner_id == user.id, Dashboard.shared_with_everyone, _shared_with(user.id))


async def _get_visible(session: AsyncSession, dashboard_id: int, user: User) -> Dashboard:
    """A dashboard the user cannot see answers 404, the same as one that does not exist."""
    dashboard = await session.scalar(
        select(Dashboard).where(Dashboard.id == dashboard_id, _visible_to(user))
    )
    if dashboard is None:
        raise ApiError(
            status.HTTP_404_NOT_FOUND, "dashboard_not_found", "This dashboard does not exist."
        )
    return dashboard


async def check_can_edit(session: AsyncSession, dashboard_id: int, user: User) -> None:
    """Builders edit their own dashboards; admins edit any (F012). Others who can see it get 403."""
    dashboard = await _get_visible(session, dashboard_id, user)
    if user.role != "admin" and dashboard.owner_id != user.id:
        raise ApiError(
            status.HTTP_403_FORBIDDEN,
            "forbidden",
            "Only the owner of this dashboard or an admin can change it.",
        )


async def _get_chart(session: AsyncSession, dashboard_id: int, chart_id: int) -> DashboardChart:
    chart = await session.get(DashboardChart, chart_id)
    if chart is None or chart.dashboard_id != dashboard_id:
        raise ApiError(
            status.HTTP_404_NOT_FOUND, "chart_not_found", "This chart is not on this dashboard."
        )
    return chart


def _summaries(user: User) -> Select[tuple[Dashboard, Any, int, Any, bool]]:
    chart_count = (
        select(func.count())
        .where(DashboardChart.dashboard_id == Dashboard.id)
        .correlate(Dashboard)
        .scalar_subquery()
    )
    return (
        select(Dashboard, _connections.c.name, chart_count, User.name, _shared_with(user.id))
        .join(_connections, _connections.c.id == Dashboard.connection_id)
        .outerjoin(User, User.id == Dashboard.owner_id)
        .where(_visible_to(user))
    )


def _out(
    dashboard: Dashboard,
    connection_name: str,
    chart_count: int,
    owner_name: str | None,
    shared_with_you: bool,
) -> DashboardOut:
    return DashboardOut(
        id=dashboard.id,
        name=dashboard.name,
        connection_id=dashboard.connection_id,
        connection_name=connection_name,
        chart_count=chart_count,
        owner_id=dashboard.owner_id,
        owner_name=owner_name,
        shared_with_everyone=dashboard.shared_with_everyone,
        shared_with_you=shared_with_you and dashboard.owner_id is not None,
        created_at=dashboard.created_at,
        updated_at=dashboard.updated_at,
    )


async def _summary(session: AsyncSession, dashboard_id: int, user: User) -> DashboardOut:
    query = _summaries(user).where(Dashboard.id == dashboard_id)
    row = (await session.execute(query)).tuples().one_or_none()
    if row is None:
        await _get_visible(session, dashboard_id, user)  # raises the usual 404
    assert row is not None
    return _out(*row)


async def list_all(session: AsyncSession, user: User) -> DashboardList:
    """Only the dashboards the user can see (F013)."""
    rows = await session.execute(
        _summaries(user).order_by(Dashboard.created_at.desc(), Dashboard.id.desc())
    )
    return DashboardList(dashboards=[_out(*row) for row in rows.tuples()])


async def detail(session: AsyncSession, dashboard_id: int, user: User) -> DashboardDetail:
    summary = await _summary(session, dashboard_id, user)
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


async def create(session: AsyncSession, data: DashboardCreate, owner: User) -> DashboardOut:
    """New dashboards are shared with nobody."""
    await get_connection(session, data.connection_id)
    if await session.scalar(select(Dashboard.id).where(Dashboard.name == data.name)):
        raise _name_taken(data.name)
    dashboard = Dashboard(name=data.name, connection_id=data.connection_id, owner_id=owner.id)
    session.add(dashboard)
    await _commit_name(session, data.name)
    return await _summary(session, dashboard.id, owner)


async def rename(session: AsyncSession, dashboard_id: int, name: str, user: User) -> DashboardOut:
    dashboard = await _get(session, dashboard_id)
    if dashboard.name != name:
        taken = await session.scalar(
            select(Dashboard.id).where(Dashboard.name == name, Dashboard.id != dashboard_id)
        )
        if taken:
            raise _name_taken(name)
        dashboard.name = name
        await _commit_name(session, name)
    return await _summary(session, dashboard_id, user)


async def delete(session: AsyncSession, dashboard_id: int) -> None:
    await session.delete(await _get(session, dashboard_id))
    await session.commit()


def _is_date_type(type_: str) -> bool:
    """format_type names: date, timestamp [(p)] without time zone, timestamp with time zone."""
    return type_ == "date" or type_.startswith("timestamp")


async def _candidates(
    details: ConnectionDetails, sql: str, limits: RuntimeSettings
) -> list[DateColumnCandidate]:
    """Date and timestamp columns of the tables the SQL reads, in schema order."""
    query = guard(sql, row_cap=limits.query_row_limit)
    refs = tables_read(query.sql)
    if not refs:
        return []
    schema = await read_schema(details)
    read: dict[tuple[str, str], Any] = {}
    for ref in refs:
        found = [
            t
            for t in schema.tables
            if t.name == ref.name and (ref.schema is None or t.schema_name == ref.schema)
        ]
        if ref.schema is None and any(t.schema_name == "public" for t in found):
            found = [t for t in found if t.schema_name == "public"]
        read.update({(t.schema_name, t.name): t for t in found})
    columns = [
        (t.schema_name, t.name, c.name)
        for t in read.values()
        for c in t.columns
        if _is_date_type(c.type)
    ]
    short = [f"{table}.{column}" for _, table, column in columns]
    return [
        DateColumnCandidate(
            schema_name=schema_name,
            table=table,
            column=column,
            label=(
                f"{schema_name}.{table}.{column}"
                if schema_name != "public" or short.count(f"{table}.{column}") > 1
                else f"{table}.{column}"
            ),
        )
        for schema_name, table, column in columns
    ]


def _bad_date_column(message: str) -> ApiError:
    return ApiError(status.HTTP_422_UNPROCESSABLE_CONTENT, "invalid_date_column", message)


async def _check_date_column(
    details: ConnectionDetails, sql: str, chosen: DateColumn, limits: RuntimeSettings
) -> None:
    """The column must belong to a table the SQL reads and be a date or timestamp."""
    candidates = await _candidates(details, sql, limits)
    if not any(
        (c.schema_name, c.table, c.column) == (chosen.schema_name, chosen.table, chosen.column)
        for c in candidates
    ):
        name = f"{chosen.schema_name}.{chosen.table}.{chosen.column}"
        raise _bad_date_column(
            f"{name} cannot be the date column: it must be a date or timestamp column of a "
            "table this SQL reads."
        )


async def date_columns(
    session: AsyncSession, data: DateColumnsRequest, limits: RuntimeSettings
) -> DateColumnCandidates:
    details = details_of(await get_connection(session, data.connection_id))
    await session.close()
    return DateColumnCandidates(columns=await _candidates(details, data.sql, limits))


async def set_date_column(
    session: AsyncSession,
    dashboard_id: int,
    chart_id: int,
    chosen: DateColumn | None,
    limits: RuntimeSettings,
) -> ChartOut:
    dashboard = await _get(session, dashboard_id)
    if chosen is not None:
        sql = (await _get_chart(session, dashboard_id, chart_id)).sql
        details = details_of(await get_connection(session, dashboard.connection_id))
        # The schema read takes a moment. Do not hold an app database connection meanwhile.
        await session.close()
        await _check_date_column(details, sql, chosen, limits)
    dashboard = await _get(session, dashboard_id)
    chart = await _get_chart(session, dashboard_id, chart_id)
    chart.date_column = chosen.model_dump(by_alias=True) if chosen else None
    dashboard.updated_at = func.now()
    await session.commit()
    return ChartOut.model_validate(chart)


async def add_chart(
    session: AsyncSession, dashboard_id: int, data: ChartCreate, limits: RuntimeSettings
) -> ChartOut:
    if data.date_column is not None:
        dashboard = await _get(session, dashboard_id)
        details = details_of(await get_connection(session, dashboard.connection_id))
        await session.close()
        await _check_date_column(details, data.sql, data.date_column, limits)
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
        date_column=data.date_column.model_dump(by_alias=True) if data.date_column else None,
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


async def run_chart(
    session: AsyncSession,
    dashboard_id: int,
    chart_id: int,
    requested: ChartRunRequest,
    user: User,
    limits: RuntimeSettings,
) -> ChartRun:
    """Each tile runs on its own, so one failure never hides the others.

    With a date range and a date column, the range is added to the SQL before the guard sees it.
    Only a dashboard the user can see runs (F013).
    """
    dashboard = await _get_visible(session, dashboard_id, user)
    chart = await _get_chart(session, dashboard_id, chart_id)
    sql, spec, date_column = chart.sql, chart.chart_spec, chart.date_column
    connection = await get_connection(session, dashboard.connection_id)
    try:
        details = details_of(connection)
    except ApiError as error:
        return ChartRun(error=ExecutionError(code=error.code, message=error.message))
    # The query can take seconds. Do not hold an app database connection meanwhile.
    await session.close()
    asked = requested.from_date is not None or requested.to_date is not None
    date_filter: Literal["applied", "not_applicable"] | None = "not_applicable" if asked else None
    try:
        if asked and date_column is not None:
            ranged = add_date_range(
                sql,
                schema=date_column["schema"],
                table=date_column["table"],
                column=date_column["column"],
                start=requested.from_date,
                end=requested.to_date,
            )
            if ranged.placed:
                sql, date_filter = ranged.sql, "applied"
        query = guard(sql, row_cap=limits.query_row_limit)
        result = await run_query(details, query, limits.query_timeout_ms)
    except ApiError as error:
        return ChartRun(error=ExecutionError(code=error.code, message=error.message))
    ran = query.sql if date_filter == "applied" else None
    if spec is None:
        # Saved as a table on purpose: nothing to check, nothing to explain.
        return ChartRun(result=result, date_filter=date_filter, filtered_sql=ran)
    checked = charts.check(spec, result.columns, result.rows)
    return ChartRun(
        result=result,
        chart=checked.chart,
        chart_note=checked.note,
        date_filter=date_filter,
        filtered_sql=ran,
    )


async def _charts_of(session: AsyncSession, dashboard_id: int) -> list[DashboardChart]:
    found = await session.scalars(
        select(DashboardChart).where(DashboardChart.dashboard_id == dashboard_id)
    )
    return list(found)


def _new_type(tile: TileUpdate, spec: dict[str, Any] | None) -> str | None:
    """The type the tile asks for, when it differs from the saved one."""
    current = spec["type"] if spec else None
    return tile.chart_type if tile.chart_type and tile.chart_type != current else None


def _type_refused(title: str, message: str) -> ApiError:
    return ApiError(
        status.HTTP_422_UNPROCESSABLE_CONTENT, "chart_type_not_fit", f"“{title}”: {message}"
    )


async def _check_type(
    details: ConnectionDetails, chart: DashboardChart, new_type: str, limits: RuntimeSettings
) -> None:
    """A new type must fit the chart's current result, by the same rules as a fresh answer."""
    if chart.chart_spec is None:
        raise _type_refused(chart.title, "a table has no chart type to change.")
    try:
        query = guard(chart.sql, row_cap=limits.query_row_limit)
        result = await run_query(details, query, limits.query_timeout_ms)
    except ApiError as error:
        raise _type_refused(
            chart.title, f"the query could not run to check the new type. {error.message}"
        ) from None
    checked = charts.check({**chart.chart_spec, "type": new_type}, result.columns, result.rows)
    if checked.chart is None or checked.chart.type != new_type:
        raise _type_refused(chart.title, f"a {new_type} chart does not fit its result.")


async def save_layout(
    session: AsyncSession,
    dashboard_id: int,
    data: LayoutUpdate,
    user: User,
    limits: RuntimeSettings,
) -> DashboardDetail:
    """Replaces every position, title and type in one transaction, after checking all of them."""
    dashboard = await _get(session, dashboard_id)
    saved = {chart.id: chart for chart in await _charts_of(session, dashboard_id)}
    tiles = {tile.id: tile for tile in data.charts}

    def kpi(tile: TileUpdate) -> bool:
        chart = saved.get(tile.id)
        spec = chart.chart_spec if chart else None
        return (tile.chart_type or (spec["type"] if spec else None)) == "kpi"

    try:
        check_layout(
            [Placement(t.id, Box(t.x, t.y, t.w, t.h), kpi(t)) for t in data.charts], saved.keys()
        )
    except LayoutError as error:
        raise ApiError(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "invalid_layout", str(error)
        ) from None

    changes = [
        (chart, new_type)
        for chart in saved.values()
        if (new_type := _new_type(tiles[chart.id], chart.chart_spec))
    ]
    if changes:
        details = details_of(await get_connection(session, dashboard.connection_id))
        # The checks run queries that can take seconds. Do not hold an app database connection.
        await session.close()
        for chart, new_type in changes:
            await _check_type(details, chart, new_type, limits)

    # Locked, so a chart saved or removed meanwhile cannot slip between the check and the write.
    dashboard = await _get(session, dashboard_id, lock=True)
    current = await _charts_of(session, dashboard_id)
    if {chart.id for chart in current} != saved.keys():
        raise ApiError(
            status.HTTP_409_CONFLICT,
            "dashboard_changed",
            "Charts were added or removed while you were editing. Reload the dashboard.",
        )
    for chart in current:
        tile = tiles[chart.id]
        chart.x, chart.y, chart.w, chart.h = tile.x, tile.y, tile.w, tile.h
        spec = dict(chart.chart_spec) if chart.chart_spec else None
        if tile.title is not None:
            chart.title = tile.title
            if spec:
                spec["title"] = tile.title
        if spec and tile.chart_type:
            spec["type"] = tile.chart_type
        chart.chart_spec = spec
    dashboard.updated_at = func.now()
    await session.commit()
    return await detail(session, dashboard_id, user)


async def shares(session: AsyncSession, dashboard_id: int) -> Shares:
    """Who the dashboard is shared with. The caller checked that the user may change it."""
    dashboard = await _get(session, dashboard_id)
    users = await session.execute(
        select(User.id, User.name, User.email)
        .join(DashboardShare, DashboardShare.user_id == User.id)
        .where(DashboardShare.dashboard_id == dashboard_id)
        .order_by(User.name, User.id)
    )
    return Shares(
        everyone=dashboard.shared_with_everyone,
        users=[SharedUser(id=row.id, name=row.name, email=row.email) for row in users],
    )


async def set_shares(session: AsyncSession, dashboard_id: int, data: SharesUpdate) -> Shares:
    """Replaces the shares. The owner and admins see the dashboard anyway, so they are left out."""
    dashboard = await _get(session, dashboard_id, lock=True)
    wanted = set(data.user_ids)
    found = await session.execute(select(User.id, User.role).where(User.id.in_(wanted)))
    roles = dict(found.tuples().all())
    if unknown := sorted(wanted - roles.keys()):
        raise ApiError(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "unknown_users",
            "Some of the chosen users no longer exist. Reload and choose again.",
            extra={"user_ids": unknown},
        )
    keep = {
        user_id
        for user_id, role in roles.items()
        if role != "admin" and user_id != dashboard.owner_id
    }
    dashboard.shared_with_everyone = data.everyone
    await session.execute(
        delete_rows(DashboardShare).where(DashboardShare.dashboard_id == dashboard_id)
    )
    session.add_all(DashboardShare(dashboard_id=dashboard_id, user_id=u) for u in sorted(keep))
    await session.commit()
    return await shares(session, dashboard_id)


async def using_connection(session: AsyncSession, connection_id: int) -> list[ConnectionUser]:
    """Registered with `connections` in `main.create_app()`."""
    rows = await session.execute(
        select(Dashboard.id, Dashboard.name)
        .where(Dashboard.connection_id == connection_id)
        .order_by(Dashboard.name)
    )
    return [ConnectionUser(id=row.id, name=row.name) for row in rows]


async def give_ownerless_to(session: AsyncSession, user_id: int) -> int:
    """Dashboards saved before M3 go to the first admin. The caller commits."""
    result = await session.execute(
        update(Dashboard).where(Dashboard.owner_id.is_(None)).values(owner_id=user_id)
    )
    return int(result.rowcount)  # type: ignore[attr-defined]


async def owned_by(session: AsyncSession, user_id: int) -> list[Holding]:
    """Registered with `accounts` in `main.create_app()`, like the two functions below."""
    rows = await session.execute(
        select(Dashboard.id, Dashboard.name)
        .where(Dashboard.owner_id == user_id)
        .order_by(Dashboard.name)
    )
    return [Holding(id=row.id, name=row.name) for row in rows]


async def count_by_owner(session: AsyncSession) -> dict[int, int]:
    rows = await session.execute(
        select(Dashboard.owner_id, func.count())
        .where(Dashboard.owner_id.is_not(None))
        .group_by(Dashboard.owner_id)
    )
    return {owner: count for owner, count in rows.tuples() if owner is not None}


async def hand_over(session: AsyncSession, from_id: int, to_id: int) -> None:
    """Shares, layout and charts stay as they are; only the owner changes. No commit."""
    await session.execute(
        update(Dashboard).where(Dashboard.owner_id == from_id).values(owner_id=to_id)
    )
