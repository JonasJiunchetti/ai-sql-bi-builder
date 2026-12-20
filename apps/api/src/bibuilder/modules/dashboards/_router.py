from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from bibuilder.core.db import get_session
from bibuilder.modules.accounts import User, require_role
from bibuilder.modules.dashboards import _service
from bibuilder.modules.dashboards._schemas import (
    ChartCreate,
    ChartOut,
    ChartRun,
    ChartRunRequest,
    DashboardCreate,
    DashboardDetail,
    DashboardList,
    DashboardOut,
    DashboardRename,
    DateColumnCandidates,
    DateColumnsRequest,
    DateColumnUpdate,
    LayoutUpdate,
    Shares,
    SharesUpdate,
)
from bibuilder.modules.settings import CurrentRuntime

router = APIRouter(prefix="/dashboards", tags=["dashboards"])

Session = Annotated[AsyncSession, Depends(get_session)]
# Viewers open dashboards they can see and run their charts (F012, F013); building needs a
# builder, and changing a dashboard needs its owner or an admin.
ViewerUser = Annotated[User, Depends(require_role("viewer", "open dashboards"))]
Builder = Annotated[User, Depends(require_role("builder", "create or change dashboards"))]


async def _editor(dashboard_id: int, session: Session, user: Builder) -> User:
    """The owner of the dashboard, or an admin. A dashboard the user cannot see is a 404."""
    await _service.check_can_edit(session, dashboard_id, user)
    return user


Editor = Annotated[User, Depends(_editor)]


@router.get("")
async def list_dashboards(session: Session, user: ViewerUser) -> DashboardList:
    return await _service.list_all(session, user)


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_dashboard(data: DashboardCreate, session: Session, user: Builder) -> DashboardOut:
    return await _service.create(session, data, owner=user)


@router.post("/date-columns", dependencies=[Depends(require_role("builder", "save charts"))])
async def date_columns(
    data: DateColumnsRequest, session: Session, runtime: CurrentRuntime
) -> DateColumnCandidates:
    """The date and timestamp columns of the tables a SQL reads. Only SQL the guard accepts."""
    return await _service.date_columns(session, data, runtime.settings)


@router.get("/{dashboard_id}")
async def get_dashboard(dashboard_id: int, session: Session, user: ViewerUser) -> DashboardDetail:
    return await _service.detail(session, dashboard_id, user)


@router.patch("/{dashboard_id}")
async def rename_dashboard(
    dashboard_id: int, data: DashboardRename, session: Session, user: Editor
) -> DashboardOut:
    return await _service.rename(session, dashboard_id, data.name, user)


@router.delete("/{dashboard_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_dashboard(dashboard_id: int, session: Session, _: Editor) -> None:
    await _service.delete(session, dashboard_id)


@router.post("/{dashboard_id}/charts", status_code=status.HTTP_201_CREATED)
async def add_chart(
    dashboard_id: int, data: ChartCreate, session: Session, _: Editor, runtime: CurrentRuntime
) -> ChartOut:
    return await _service.add_chart(session, dashboard_id, data, runtime.settings)


@router.delete("/{dashboard_id}/charts/{chart_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_chart(dashboard_id: int, chart_id: int, session: Session, _: Editor) -> None:
    await _service.remove_chart(session, dashboard_id, chart_id)


@router.patch("/{dashboard_id}/charts/{chart_id}")
async def update_chart(
    dashboard_id: int,
    chart_id: int,
    data: DateColumnUpdate,
    session: Session,
    _: Editor,
    runtime: CurrentRuntime,
) -> ChartOut:
    """Changes or removes the chart's date column."""
    return await _service.set_date_column(
        session, dashboard_id, chart_id, data.date_column, runtime.settings
    )


@router.post("/{dashboard_id}/charts/{chart_id}/run")
async def run_chart(
    dashboard_id: int,
    chart_id: int,
    session: Session,
    user: ViewerUser,
    runtime: CurrentRuntime,
    data: ChartRunRequest | None = None,
) -> ChartRun:
    return await _service.run_chart(
        session, dashboard_id, chart_id, data or ChartRunRequest(), user, runtime.settings
    )


@router.put("/{dashboard_id}/layout")
async def save_layout(
    dashboard_id: int, data: LayoutUpdate, session: Session, user: Editor, runtime: CurrentRuntime
) -> DashboardDetail:
    """Positions, titles and chart types of every chart, saved together or not at all."""
    return await _service.save_layout(session, dashboard_id, data, user, runtime.settings)


@router.get("/{dashboard_id}/shares")
async def get_shares(dashboard_id: int, session: Session, _: Editor) -> Shares:
    return await _service.shares(session, dashboard_id)


@router.put("/{dashboard_id}/shares")
async def set_shares(dashboard_id: int, data: SharesUpdate, session: Session, _: Editor) -> Shares:
    """Everyone in the company, and named users. Shares give view access only (F013)."""
    return await _service.set_shares(session, dashboard_id, data)
