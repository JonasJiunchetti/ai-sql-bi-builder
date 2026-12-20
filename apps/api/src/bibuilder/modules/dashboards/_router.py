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
)

router = APIRouter(prefix="/dashboards", tags=["dashboards"])

Session = Annotated[AsyncSession, Depends(get_session)]
# Viewers open dashboards and run their charts; building and editing needs a builder (F012).
Viewer = Depends(require_role("viewer", "open dashboards"))
Builder = Annotated[User, Depends(require_role("builder", "create or change dashboards"))]


async def _editor(dashboard_id: int, session: Session, user: Builder) -> User:
    """The owner of the dashboard, or an admin."""
    await _service.check_can_edit(session, dashboard_id, user)
    return user


Editor = Depends(_editor)


@router.get("", dependencies=[Viewer])
async def list_dashboards(session: Session) -> DashboardList:
    return await _service.list_all(session)


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_dashboard(data: DashboardCreate, session: Session, user: Builder) -> DashboardOut:
    return await _service.create(session, data, owner_id=user.id)


@router.post("/date-columns", dependencies=[Depends(require_role("builder", "save charts"))])
async def date_columns(data: DateColumnsRequest, session: Session) -> DateColumnCandidates:
    """The date and timestamp columns of the tables a SQL reads. Only SQL the guard accepts."""
    return await _service.date_columns(session, data)


@router.get("/{dashboard_id}", dependencies=[Viewer])
async def get_dashboard(dashboard_id: int, session: Session) -> DashboardDetail:
    return await _service.detail(session, dashboard_id)


@router.patch("/{dashboard_id}", dependencies=[Editor])
async def rename_dashboard(
    dashboard_id: int, data: DashboardRename, session: Session
) -> DashboardOut:
    return await _service.rename(session, dashboard_id, data.name)


@router.delete("/{dashboard_id}", dependencies=[Editor], status_code=status.HTTP_204_NO_CONTENT)
async def delete_dashboard(dashboard_id: int, session: Session) -> None:
    await _service.delete(session, dashboard_id)


@router.post("/{dashboard_id}/charts", dependencies=[Editor], status_code=status.HTTP_201_CREATED)
async def add_chart(dashboard_id: int, data: ChartCreate, session: Session) -> ChartOut:
    return await _service.add_chart(session, dashboard_id, data)


@router.delete(
    "/{dashboard_id}/charts/{chart_id}",
    dependencies=[Editor],
    status_code=status.HTTP_204_NO_CONTENT,
)
async def remove_chart(dashboard_id: int, chart_id: int, session: Session) -> None:
    await _service.remove_chart(session, dashboard_id, chart_id)


@router.patch("/{dashboard_id}/charts/{chart_id}", dependencies=[Editor])
async def update_chart(
    dashboard_id: int, chart_id: int, data: DateColumnUpdate, session: Session
) -> ChartOut:
    """Changes or removes the chart's date column."""
    return await _service.set_date_column(session, dashboard_id, chart_id, data.date_column)


@router.post("/{dashboard_id}/charts/{chart_id}/run", dependencies=[Viewer])
async def run_chart(
    dashboard_id: int, chart_id: int, session: Session, data: ChartRunRequest | None = None
) -> ChartRun:
    return await _service.run_chart(session, dashboard_id, chart_id, data or ChartRunRequest())


@router.put("/{dashboard_id}/layout", dependencies=[Editor])
async def save_layout(dashboard_id: int, data: LayoutUpdate, session: Session) -> DashboardDetail:
    """Positions, titles and chart types of every chart, saved together or not at all."""
    return await _service.save_layout(session, dashboard_id, data)
