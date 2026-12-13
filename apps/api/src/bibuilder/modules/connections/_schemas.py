from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, SecretStr, StringConstraints

TlsMode = Literal["disable", "prefer", "require"]
ColumnKind = Literal["number", "text", "date", "datetime", "boolean", "other"]
ResultValue = int | float | bool | str | None

_Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
# One host name or IP address. This keeps out libpq host lists and unix socket paths.
_Host = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=1, max_length=255, pattern=r"^[A-Za-z0-9._:-]+$"
    ),
]
_Identifier = Annotated[str, StringConstraints(min_length=1, max_length=63, pattern=r"^[^\x00]+$")]


class ConnectionDetails(BaseModel):
    """What is needed to open a connection."""

    host: _Host
    port: Annotated[int, Field(ge=1, le=65535)] = 5432
    database: _Identifier
    username: _Identifier
    password: Annotated[SecretStr, Field(max_length=1000)]
    tls_mode: TlsMode = "prefer"


class ConnectionCreate(ConnectionDetails):
    name: _Name
    is_sample: bool = False


class ConnectionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    host: str
    port: int
    database: str
    username: str
    tls_mode: TlsMode
    is_sample: bool


class ConnectionList(BaseModel):
    connections: list[ConnectionOut]
    sample_available: bool
    """True while the bundled sample database has not been added."""


class ConnectionTestResult(BaseModel):
    status: Literal["ok"] = "ok"


class ColumnInfo(BaseModel):
    name: str
    type: str
    nullable: bool
    comment: str | None
    primary_key: bool
    references: str | None
    """Target of a single-column foreign key, as schema.table.column."""


class TableInfo(BaseModel):
    schema_name: str
    name: str
    kind: Literal["table", "view"]
    comment: str | None
    columns: list[ColumnInfo]


class DatabaseSchema(BaseModel):
    tables: list[TableInfo]


class QueryRequest(BaseModel):
    sql: Annotated[str, StringConstraints(max_length=20_000, pattern=r"^[^\x00]*$")]


class ResultColumn(BaseModel):
    name: str
    kind: ColumnKind


class QueryResult(BaseModel):
    """Result shape shared by every endpoint that runs SQL (docs/architecture.md)."""

    columns: list[ResultColumn]
    rows: list[list[ResultValue]]
    truncated: bool
    sql: str
    """The SQL that ran, as rewritten by the guard."""
