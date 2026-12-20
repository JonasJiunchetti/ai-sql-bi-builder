import re
from datetime import date, datetime
from typing import Annotated, Any, Literal

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StrictInt,
    StringConstraints,
    model_validator,
)

from bibuilder.modules.charts import ChartSpec, ChartType
from bibuilder.modules.connections import QueryResult

MAX_CHARTS = 24

_Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
_Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
_Sql = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20_000)]


_Identifier = Annotated[str, StringConstraints(min_length=1, max_length=200)]
_ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


def _iso_date(value: Any) -> Any:
    """Only YYYY-MM-DD text: no timestamps, no numbers."""
    if not isinstance(value, str) or not _ISO_DATE.fullmatch(value):
        raise ValueError("must be a date written YYYY-MM-DD")
    return value


IsoDate = Annotated[date, BeforeValidator(_iso_date)]


class DateColumn(BaseModel):
    """A date or timestamp column of a table the chart's SQL reads."""

    model_config = ConfigDict(populate_by_name=True)

    schema_name: _Identifier = Field(alias="schema")
    table: _Identifier
    column: _Identifier


class DateColumnCandidate(DateColumn):
    label: str
    """table.column, or schema.table.column when the schema is not public or the name is
    ambiguous among the candidates."""


class DateColumnCandidates(BaseModel):
    columns: list[DateColumnCandidate]


class DateColumnsRequest(BaseModel):
    connection_id: int
    sql: _Sql


class DateColumnUpdate(BaseModel):
    date_column: DateColumn | None
    """Null removes the date filter."""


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
    owner_id: int | None
    owner_name: str | None
    """Null only for a dashboard saved before M3 and not yet given to the first admin."""
    shared_with_everyone: bool
    shared_with_you: bool
    """Visible to the user asking through a share naming them, not as owner or admin."""
    created_at: datetime
    updated_at: datetime


class SharedUser(BaseModel):
    id: int
    name: str
    email: str


class Shares(BaseModel):
    everyone: bool
    users: list[SharedUser]
    """By name."""


class SharesUpdate(BaseModel):
    everyone: bool
    user_ids: Annotated[list[int], Field(max_length=1_000)]
    """Replaces the named users. The owner and admins see the dashboard anyway and are left out."""


class DashboardList(BaseModel):
    dashboards: list[DashboardOut]
    """Newest first."""


class ChartCreate(BaseModel):
    title: _Title
    sql: _Sql
    """As the user ran it, before the guard rewrote it. Guarded again on every run."""
    chart_spec: ChartSpec | None
    """With the chart type shown when it was saved. Null saves a table."""
    date_column: DateColumn | None = None
    """Checked against the connection's schema. Null: no date filter."""


class ChartOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    sql: str
    chart_spec: ChartSpec | None
    date_column: DateColumn | None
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


class ChartRunRequest(BaseModel):
    """Both ends are whole dates and both are included. Either may be left out."""

    model_config = ConfigDict(populate_by_name=True)

    from_date: IsoDate | None = Field(default=None, alias="from")
    to_date: IsoDate | None = Field(default=None, alias="to")

    @model_validator(mode="after")
    def _ordered(self) -> ChartRunRequest:
        if self.from_date and self.to_date and self.from_date > self.to_date:
            raise ValueError("from must not be after to")
        return self


class ChartRun(BaseModel):
    """The same fields `POST /questions` uses for its result."""

    result: QueryResult | None = None
    error: ExecutionError | None = None
    """Why the SQL was rejected or failed. Nothing ran when the guard rejected it."""
    chart: ChartSpec | None = None
    """The saved spec, checked against this result. Null when it is a table or no longer fits."""
    chart_note: str | None = None
    date_filter: Literal["applied", "not_applicable"] | None = None
    """Null when no range was asked for. "not_applicable": the tile ran unfiltered."""
    filtered_sql: str | None = None
    """The SQL that ran, with the date condition, when date_filter is "applied"."""
