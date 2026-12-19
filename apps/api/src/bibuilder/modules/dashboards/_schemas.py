from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StrictInt, StringConstraints

from bibuilder.modules.charts import ChartSpec, ChartType
from bibuilder.modules.connections import QueryResult

MAX_CHARTS = 24

_Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
_Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
_Sql = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20_000)]


class DashboardCreate(BaseModel):
    name: _Name
    connection_id: int


class DashboardRename(BaseModel):
    name: _Name


class DashboardOut(BaseModel):
    id: int
    name: str
    connection_id: int
    connection_name: str
    chart_count: int
    created_at: datetime
    updated_at: datetime


class DashboardList(BaseModel):
    dashboards: list[DashboardOut]
    """Newest first."""


class ChartCreate(BaseModel):
    title: _Title
    sql: _Sql
    """As the user ran it, before the guard rewrote it. Guarded again on every run."""
    chart_spec: ChartSpec | None
    """With the chart type shown when it was saved. Null saves a table."""


class ChartOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    sql: str
    chart_spec: ChartSpec | None
    x: int
    y: int
    w: int
    h: int


class TileUpdate(BaseModel):
    """Where a chart sits, and optionally its new title and chart type. Integers only: the
    layout rules (bounds, no overlap) are checked by the service, with one clear message."""

    id: StrictInt
    x: StrictInt
    y: StrictInt
    w: StrictInt
    h: StrictInt
    title: _Title | None = None
    chart_type: ChartType | None = None
    """Checked against the chart's current result before it is saved."""


class LayoutUpdate(BaseModel):
    charts: Annotated[list[TileUpdate], Field(max_length=MAX_CHARTS)]
    """Every chart of the dashboard, exactly once."""


class DashboardDetail(DashboardOut):
    charts: list[ChartOut]
    """In reading order: top to bottom, then left to right."""


class ExecutionError(BaseModel):
    code: str
    message: str


class ChartRun(BaseModel):
    """The same fields `POST /questions` uses for its result."""

    result: QueryResult | None = None
    error: ExecutionError | None = None
    """Why the SQL was rejected or failed. Nothing ran when the guard rejected it."""
    chart: ChartSpec | None = None
    """The saved spec, checked against this result. Null when it is a table or no longer fits."""
    chart_note: str | None = None
