import time
from collections.abc import Iterator
from typing import Any

import psycopg
import pytest
from httpx import AsyncClient, Response

from bibuilder.core.config import get_settings
from bibuilder.modules.connections._schemas import ConnectionDetails
from bibuilder.modules.connections._target import open_read_only

pytestmark = pytest.mark.usefixtures("no_connections", "encryption_key")

Details = dict[str, Any]


@pytest.fixture
async def connection_id(client: AsyncClient, target_database: Details) -> int:
    response = await client.post("/api/connections", json={"name": "Sales", **target_database})
    created: int = response.json()["id"]
    return created


@pytest.fixture
def small_limits(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setattr(get_settings(), "query_row_limit", 5)
    monkeypatch.setattr(get_settings(), "query_timeout_ms", 500)
    yield


async def _run(client: AsyncClient, connection_id: int, sql: str) -> Response:
    return await client.post(f"/api/connections/{connection_id}/query", json={"sql": sql})


async def test_returns_the_shared_result_shape(client: AsyncClient, connection_id: int) -> None:
    response = await _run(client, connection_id, "select id, name from customers order by id")

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["columns"] == [{"name": "id", "kind": "number"}, {"name": "name", "kind": "text"}]
    assert body["truncated"] is False
    assert body["sql"].split() == [
        "SELECT",
        "id,",
        "name",
        "FROM",
        "customers",
        "ORDER",
        "BY",
        "id",
        "LIMIT",
        "1001",
    ]


@pytest.mark.parametrize(
    ("expression", "kind", "value"),
    [
        ("42::int", "number", 42),
        ("9007199254740993::bigint", "number", "9007199254740993"),
        ("12345678901234567890.1200::numeric", "number", "12345678901234567890.1200"),
        ("1.5::float8", "number", 1.5),
        ("'NaN'::float8", "number", "NaN"),
        ("'-Infinity'::float8", "number", "-Infinity"),
        ("'2026-01-31'::date", "date", "2026-01-31"),
        ("'2026-01-31 10:20:30'::timestamp", "datetime", "2026-01-31T10:20:30"),
        ("'2026-01-31 10:20:30.5+00'::timestamptz", "datetime", "2026-01-31T10:20:30.5+00:00"),
        ("true", "boolean", True),
        ("''::text", "text", ""),
        ("null::text", "text", None),
        ("'café 100%'::varchar", "text", "café 100%"),
        ("array[1, 2]", "other", "{1,2}"),
        ("'{\"a\": 1}'::jsonb", "other", '{"a": 1}'),
        ("interval '1 day'", "other", "1 day"),
    ],
)
async def test_value_types(
    client: AsyncClient, connection_id: int, expression: str, kind: str, value: object
) -> None:
    body = (await _run(client, connection_id, f"select {expression} as v")).json()
    assert body["columns"] == [{"name": "v", "kind": kind}]
    assert body["rows"] == [[value]]


async def test_percent_signs_and_duplicate_names(client: AsyncClient, connection_id: int) -> None:
    body = (
        await _run(client, connection_id, "select 7 % 4 as a, 'x%sy' as a where 'abc' like '%b%'")
    ).json()
    assert [c["name"] for c in body["columns"]] == ["a", "a"]
    assert body["rows"] == [[3, "x%sy"]]


async def test_no_rows_keeps_the_columns(client: AsyncClient, connection_id: int) -> None:
    body = (await _run(client, connection_id, "select id from customers where false")).json()
    assert body["columns"] == [{"name": "id", "kind": "number"}]
    assert body["rows"] == []
    assert body["truncated"] is False


@pytest.mark.usefixtures("small_limits")
@pytest.mark.parametrize(
    ("available", "tail", "shown", "truncated"),
    [
        (4, "", 4, False),
        (5, "", 5, False),
        (6, "", 5, True),
        (90, "limit 3", 3, False),
        (90, "limit 5", 5, False),
        (90, "limit 80", 5, True),
        (90, "limit 2 + 80", 5, True),
    ],
)
async def test_row_cap(
    client: AsyncClient,
    connection_id: int,
    available: int,
    tail: str,
    shown: int,
    truncated: bool,
) -> None:
    sql = f"select * from generate_series(1, {available}) as n {tail}"
    body = (await _run(client, connection_id, sql)).json()
    assert len(body["rows"]) == shown
    assert body["truncated"] is truncated


@pytest.mark.usefixtures("small_limits")
async def test_slow_query_is_cancelled(client: AsyncClient, connection_id: int) -> None:
    started = time.monotonic()
    response = await _run(
        client, connection_id, "select count(*) from generate_series(1, 100000000000) as n"
    )
    assert response.status_code == 504
    assert response.json()["detail"]["code"] == "query_timeout"
    assert "0.5 seconds" in response.json()["detail"]["message"]
    assert time.monotonic() - started < 3


@pytest.mark.parametrize(
    ("sql", "message"),
    [
        ("select nope from customers", 'column "nope" does not exist'),
        ("select * from salaries", "permission denied for table salaries"),
        ("select 1 / 0", "division by zero"),
    ],
)
async def test_database_errors_are_shown(
    client: AsyncClient, connection_id: int, sql: str, message: str
) -> None:
    response = await _run(client, connection_id, sql)
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "query_failed"
    assert message in response.json()["detail"]["message"]


async def test_rejected_sql_never_reaches_the_database(
    client: AsyncClient, connection_id: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(*_: object, **__: object) -> None:
        raise AssertionError("the database was contacted")

    monkeypatch.setattr("bibuilder.modules.connections._query.open_read_only", fail)
    response = await _run(client, connection_id, "drop table customers")
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "sql_rejected"


async def test_unknown_connection(client: AsyncClient) -> None:
    assert (await _run(client, 999_999, "select 1")).status_code == 404


async def test_read_only_transaction_refuses_writes_without_the_guard(
    target_database: Details,
) -> None:
    details = ConnectionDetails.model_validate(target_database)
    async with open_read_only(details, statement_timeout_ms=5_000) as conn:
        with pytest.raises(psycopg.errors.ReadOnlySqlTransaction):
            await conn.execute("create table public.written_by_test (a int)")
