"""F006: dashboards on one connection, saved charts and their reruns."""

from collections.abc import AsyncIterator, Iterator
from typing import Any

import psycopg
import pytest
from httpx import AsyncClient, Response

from bibuilder.core.config import get_settings
from bibuilder.main import create_app
from bibuilder.modules.charts import SPEC_DOES_NOT_FIT
from bibuilder.modules.llm import get_chain
from tests.auth import add_user, signed_in_client

pytestmark = pytest.mark.usefixtures("no_connections", "encryption_key")

Details = dict[str, Any]

BAR = {"type": "bar", "x": "name", "y": ["total"], "series": None, "title": "Total by name"}
BY_NAME = (
    "select c.name, sum(o.total) as total from customers c join orders o "
    "on o.customer_id = c.id group by c.name order by c.name"
)


async def _connect(client: AsyncClient, details: Details, name: str = "Sales") -> int:
    response = await client.post("/api/connections", json={"name": name, **details})
    assert response.status_code == 201, response.text
    created: int = response.json()["id"]
    return created


async def _dashboard(client: AsyncClient, connection_id: int, name: str = "Weekly sales") -> int:
    response = await client.post(
        "/api/dashboards", json={"name": name, "connection_id": connection_id}
    )
    assert response.status_code == 201, response.text
    created: int = response.json()["id"]
    return created


async def _save(
    client: AsyncClient, dashboard_id: int, sql: str = BY_NAME, spec: object = BAR
) -> Response:
    return await client.post(
        f"/api/dashboards/{dashboard_id}/charts",
        json={"title": "Total by name", "sql": sql, "chart_spec": spec},
    )


async def _run(client: AsyncClient, dashboard_id: int, chart_id: int) -> Details:
    response = await client.post(f"/api/dashboards/{dashboard_id}/charts/{chart_id}/run")
    assert response.status_code == 200, response.text
    body: Details = response.json()
    return body


@pytest.fixture
def superuser(target_database: Details) -> Iterator[psycopg.Connection[Any]]:
    """Changes the target database the way an owner would, outside the app."""
    dsn = get_settings().database_url(target_database["database"])
    with psycopg.connect(dsn.replace("postgresql+psycopg", "postgresql"), autocommit=True) as conn:
        conn.execute("DROP TABLE IF EXISTS sales_now")
        conn.execute("CREATE TABLE sales_now (region text, amount integer)")
        conn.execute("INSERT INTO sales_now VALUES ('North', 10), ('South', 20)")
        conn.execute(f"GRANT SELECT ON sales_now TO {target_database['username']}")
        yield conn
        conn.execute("DROP TABLE IF EXISTS sales_now")


async def test_save_list_and_open(client: AsyncClient, target_database: Details) -> None:
    connection_id = await _connect(client, target_database)
    dashboard_id = await _dashboard(client, connection_id)

    saved = await _save(client, dashboard_id)
    assert saved.status_code == 201, saved.text
    chart = saved.json()
    assert chart["chart_spec"] == BAR
    assert (chart["x"], chart["y"], chart["w"], chart["h"]) == (0, 0, 6, 4)

    listed = (await client.get("/api/dashboards")).json()["dashboards"]
    assert [(d["name"], d["connection_name"], d["chart_count"]) for d in listed] == [
        ("Weekly sales", "Sales", 1)
    ]
    opened = (await client.get(f"/api/dashboards/{dashboard_id}")).json()
    assert [c["id"] for c in opened["charts"]] == [chart["id"]]

    run = await _run(client, dashboard_id, chart["id"])
    assert run["error"] is None
    assert run["chart"] == BAR
    assert run["result"]["rows"] == [["", None], ["Ana", "10.50"]]


async def test_list_is_newest_first(client: AsyncClient, target_database: Details) -> None:
    connection_id = await _connect(client, target_database)
    for name in ("First", "Second"):
        await _dashboard(client, connection_id, name)
    listed = (await client.get("/api/dashboards")).json()["dashboards"]
    assert [d["name"] for d in listed] == ["Second", "First"]


async def test_a_table_tile_stays_a_table(client: AsyncClient, target_database: Details) -> None:
    dashboard_id = await _dashboard(client, await _connect(client, target_database))
    chart = (await _save(client, dashboard_id, "select name from customers", None)).json()

    run = await _run(client, dashboard_id, chart["id"])
    assert chart["chart_spec"] is None
    assert run["chart"] is None
    # Saved as a table on purpose, so there is nothing to explain.
    assert run["chart_note"] is None
    assert run["result"]["columns"] == [{"name": "name", "kind": "text"}]


async def test_a_rerun_shows_current_data_and_a_broken_tile_does_not_stop_others(
    client: AsyncClient, target_database: Details, superuser: psycopg.Connection[Any]
) -> None:
    dashboard_id = await _dashboard(client, await _connect(client, target_database))
    by_region = (
        await _save(client, dashboard_id, "select region, amount from sales_now order by 1", None)
    ).json()
    other = (await _save(client, dashboard_id, "select name from customers", None)).json()
    assert (await _run(client, dashboard_id, by_region["id"]))["result"]["rows"] == [
        ["North", 10],
        ["South", 20],
    ]

    superuser.execute("UPDATE sales_now SET amount = 99 WHERE region = 'North'")
    assert (await _run(client, dashboard_id, by_region["id"]))["result"]["rows"][0] == [
        "North",
        99,
    ]

    superuser.execute("ALTER TABLE sales_now RENAME COLUMN amount TO value")
    broken = await _run(client, dashboard_id, by_region["id"])
    assert broken["result"] is None
    assert "amount" in broken["error"]["message"]
    assert (await _run(client, dashboard_id, other["id"]))["error"] is None


async def test_a_spec_that_no_longer_fits_leaves_the_table_with_a_note(
    client: AsyncClient, target_database: Details
) -> None:
    dashboard_id = await _dashboard(client, await _connect(client, target_database))
    chart = (await _save(client, dashboard_id, "select name from customers")).json()

    run = await _run(client, dashboard_id, chart["id"])
    assert run["chart"] is None
    assert run["chart_note"] == SPEC_DOES_NOT_FIT
    assert run["result"] is not None


async def test_the_guard_rejects_saved_sql_and_nothing_runs(
    client: AsyncClient, target_database: Details
) -> None:
    dashboard_id = await _dashboard(client, await _connect(client, target_database))
    chart = (await _save(client, dashboard_id, "delete from customers", None)).json()

    run = await _run(client, dashboard_id, chart["id"])
    assert run["result"] is None
    assert run["error"]["code"]
    assert run["error"]["message"]


@pytest.fixture
async def no_ai(no_connections: None) -> AsyncIterator[AsyncClient]:
    def refuse() -> None:
        raise AssertionError("a rerun must not reach an AI provider")

    app = create_app()
    app.dependency_overrides[get_chain] = refuse
    async with signed_in_client(app, await add_user("builder")) as client:
        yield client


async def test_reruns_work_on_any_connection_on_the_free_tier_without_ai(
    no_ai: AsyncClient, target_database: Details, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "llm_tier", "free")
    dashboard_id = await _dashboard(no_ai, await _connect(no_ai, target_database))
    chart = (await _save(no_ai, dashboard_id)).json()

    run = await _run(no_ai, dashboard_id, chart["id"])
    assert run["error"] is None
    assert run["chart"] == BAR


async def test_duplicate_name_is_refused(client: AsyncClient, target_database: Details) -> None:
    connection_id = await _connect(client, target_database)
    await _dashboard(client, connection_id)
    response = await client.post(
        "/api/dashboards", json={"name": "Weekly sales", "connection_id": connection_id}
    )
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "dashboard_name_taken"
    assert len((await client.get("/api/dashboards")).json()["dashboards"]) == 1


async def test_a_full_dashboard_refuses_another_chart(
    client: AsyncClient, target_database: Details
) -> None:
    dashboard_id = await _dashboard(client, await _connect(client, target_database))
    for _ in range(24):
        assert (await _save(client, dashboard_id)).status_code == 201
    response = await _save(client, dashboard_id)
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "dashboard_full"


@pytest.mark.parametrize(
    "body",
    [
        {"title": "", "sql": "select 1", "chart_spec": None},
        {"title": "t" * 201, "sql": "select 1", "chart_spec": None},
        {"title": "t", "sql": "s" * 20_001, "chart_spec": None},
        {"title": "t", "sql": "select 1", "chart_spec": {"type": "donut"}},
    ],
)
async def test_chart_limits(
    client: AsyncClient, target_database: Details, body: dict[str, Any]
) -> None:
    dashboard_id = await _dashboard(client, await _connect(client, target_database))
    response = await client.post(f"/api/dashboards/{dashboard_id}/charts", json=body)
    assert response.status_code == 422


async def test_rename_and_delete(client: AsyncClient, target_database: Details) -> None:
    connection_id = await _connect(client, target_database)
    dashboard_id = await _dashboard(client, connection_id)
    await _dashboard(client, connection_id, "Taken")

    renamed = await client.patch(f"/api/dashboards/{dashboard_id}", json={"name": " Monthly "})
    assert renamed.json()["name"] == "Monthly"
    taken = await client.patch(f"/api/dashboards/{dashboard_id}", json={"name": "Taken"})
    assert taken.status_code == 409

    assert (await client.delete(f"/api/dashboards/{dashboard_id}")).status_code == 204
    assert [d["name"] for d in (await client.get("/api/dashboards")).json()["dashboards"]] == [
        "Taken"
    ]


async def test_remove_one_chart(client: AsyncClient, target_database: Details) -> None:
    dashboard_id = await _dashboard(client, await _connect(client, target_database))
    first = (await _save(client, dashboard_id)).json()
    second = (await _save(client, dashboard_id)).json()

    response = await client.delete(f"/api/dashboards/{dashboard_id}/charts/{first['id']}")
    assert response.status_code == 204
    charts = (await client.get(f"/api/dashboards/{dashboard_id}")).json()["charts"]
    assert [c["id"] for c in charts] == [second["id"]]


async def test_unknown_ids_are_404(client: AsyncClient, target_database: Details) -> None:
    dashboard_id = await _dashboard(client, await _connect(client, target_database))
    other_id = await _dashboard(client, await _connect(client, target_database, "Other"), "Other")
    chart = (await _save(client, other_id)).json()

    for response, code in [
        (await client.get("/api/dashboards/999999"), "dashboard_not_found"),
        (await client.patch("/api/dashboards/999999", json={"name": "x"}), "dashboard_not_found"),
        (await client.delete("/api/dashboards/999999"), "dashboard_not_found"),
        (await _save(client, 999999), "dashboard_not_found"),
        (await client.post(f"/api/dashboards/{dashboard_id}/charts/999999/run"), "chart_not_found"),
        # A chart of another dashboard is not found through this one.
        (
            await client.delete(f"/api/dashboards/{dashboard_id}/charts/{chart['id']}"),
            "chart_not_found",
        ),
        (
            await client.post("/api/dashboards", json={"name": "N", "connection_id": 999999}),
            "connection_not_found",
        ),
    ]:
        assert response.status_code == 404
        assert response.json()["detail"]["code"] == code


async def test_a_used_connection_is_kept_unless_forced(
    client: AsyncClient, target_database: Details
) -> None:
    connection_id = await _connect(client, target_database)
    first = await _dashboard(client, connection_id, "Weekly sales")
    second = await _dashboard(client, connection_id, "Board")
    await _save(client, first)

    refused = await client.delete(f"/api/connections/{connection_id}")
    assert refused.status_code == 409
    detail = refused.json()["detail"]
    assert detail["code"] == "connection_in_use"
    assert detail["dashboards"] == [
        {"id": second, "name": "Board"},
        {"id": first, "name": "Weekly sales"},
    ]
    assert '"Board"' in detail["message"] and '"Weekly sales"' in detail["message"]
    assert len((await client.get("/api/dashboards")).json()["dashboards"]) == 2

    forced = await client.delete(f"/api/connections/{connection_id}", params={"force": "true"})
    assert forced.status_code == 204
    assert (await client.get("/api/dashboards")).json()["dashboards"] == []
    assert (await client.get("/api/connections")).json()["connections"] == []


async def test_an_unused_connection_deletes_without_force(
    client: AsyncClient, target_database: Details
) -> None:
    connection_id = await _connect(client, target_database)
    assert (await client.delete(f"/api/connections/{connection_id}")).status_code == 204


# F007: arrange a dashboard.


async def _layout(client: AsyncClient, dashboard_id: int, tiles: list[Details]) -> Response:
    return await client.put(f"/api/dashboards/{dashboard_id}/layout", json={"charts": tiles})


async def _two_charts(client: AsyncClient, details: Details) -> tuple[int, int, int]:
    dashboard_id = await _dashboard(client, await _connect(client, details))
    first = (await _save(client, dashboard_id)).json()["id"]
    second = (await _save(client, dashboard_id, spec=None)).json()["id"]
    return dashboard_id, first, second


async def test_a_saved_layout_comes_back(client: AsyncClient, target_database: Details) -> None:
    dashboard_id, first, second = await _two_charts(client, target_database)

    # The table moves to the top at full width, the bar chart goes under it, wider and renamed.
    response = await _layout(
        client,
        dashboard_id,
        [
            {"id": first, "x": 0, "y": 3, "w": 8, "h": 5, "title": "Revenue"},
            {"id": second, "x": 0, "y": 0, "w": 12, "h": 3},
        ],
    )
    assert response.status_code == 200, response.text
    opened = (await client.get(f"/api/dashboards/{dashboard_id}")).json()
    assert [(c["id"], c["x"], c["y"], c["w"], c["h"]) for c in opened["charts"]] == [
        (second, 0, 0, 12, 3),
        (first, 0, 3, 8, 5),
    ]
    assert opened == response.json()
    bar = opened["charts"][1]
    assert bar["title"] == "Revenue"
    assert bar["chart_spec"] == {**BAR, "title": "Revenue"}
    assert bar["sql"] == BY_NAME


async def test_a_type_that_fits_is_saved(client: AsyncClient, target_database: Details) -> None:
    dashboard_id, first, second = await _two_charts(client, target_database)
    response = await _layout(
        client,
        dashboard_id,
        [
            {"id": first, "x": 0, "y": 0, "w": 6, "h": 4, "chart_type": "line"},
            {"id": second, "x": 6, "y": 0, "w": 6, "h": 4},
        ],
    )
    assert response.status_code == 200, response.text
    assert response.json()["charts"][0]["chart_spec"]["type"] == "line"
    run = await _run(client, dashboard_id, first)
    assert run["chart"]["type"] == "line"


@pytest.mark.parametrize(
    ("chart", "chart_type", "message"),
    [
        ("first", "kpi", "a kpi chart does not fit its result"),
        ("first", "scatter", "a scatter chart does not fit its result"),
        ("second", "bar", "a table has no chart type to change"),
    ],
)
async def test_a_type_that_does_not_fit_is_refused_and_nothing_changes(
    client: AsyncClient, target_database: Details, chart: str, chart_type: str, message: str
) -> None:
    dashboard_id, first, second = await _two_charts(client, target_database)
    before = (await client.get(f"/api/dashboards/{dashboard_id}")).json()
    changed = first if chart == "first" else second
    tiles: list[dict[str, object]] = [
        {"id": first, "x": 0, "y": 4, "w": 6, "h": 4},
        {"id": second, "x": 0, "y": 0, "w": 6, "h": 4},
    ]
    next(t for t in tiles if t["id"] == changed)["chart_type"] = chart_type

    response = await _layout(client, dashboard_id, tiles)

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "chart_type_not_fit"
    assert message in response.json()["detail"]["message"]
    assert (await client.get(f"/api/dashboards/{dashboard_id}")).json() == before


async def test_a_type_is_refused_when_its_query_cannot_run(
    client: AsyncClient, target_database: Details
) -> None:
    dashboard_id = await _dashboard(client, await _connect(client, target_database))
    chart = (await _save(client, dashboard_id, sql="select * from no_such_table")).json()
    response = await _layout(
        client,
        dashboard_id,
        [{"id": chart["id"], "x": 0, "y": 0, "w": 6, "h": 4, "chart_type": "line"}],
    )
    assert response.status_code == 422
    assert "could not run" in response.json()["detail"]["message"]


@pytest.mark.parametrize(
    ("tiles", "message"),
    [
        ([("first", 0, 0, 6, 4), ("second", 3, 2, 6, 4)], "overlap"),
        ([("first", 0, 0, 6, 4)], "missing from the layout"),
        ([("first", 0, 0, 6, 4), ("second", 6, 0, 6, 4), (999_999, 0, 4, 6, 4)], "not on this"),
        ([("first", 8, 0, 6, 4), ("second", 0, 4, 6, 4)], "past the right edge"),
        ([("first", 0, 0, 2, 4), ("second", 6, 0, 6, 4)], "3 to 12 columns wide"),
    ],
)
async def test_a_broken_layout_is_refused_and_nothing_changes(
    client: AsyncClient, target_database: Details, tiles: list[tuple[Any, ...]], message: str
) -> None:
    dashboard_id, first, second = await _two_charts(client, target_database)
    before = (await client.get(f"/api/dashboards/{dashboard_id}")).json()
    ids = {"first": first, "second": second}
    body = [{"id": ids.get(c, c), "x": x, "y": y, "w": w, "h": h} for c, x, y, w, h in tiles]

    response = await _layout(client, dashboard_id, body)

    assert response.status_code == 422, response.text
    assert response.json()["detail"]["code"] == "invalid_layout"
    assert message in response.json()["detail"]["message"]
    assert (await client.get(f"/api/dashboards/{dashboard_id}")).json() == before


async def test_positions_must_be_integers(client: AsyncClient, target_database: Details) -> None:
    dashboard_id, first, second = await _two_charts(client, target_database)
    response = await _layout(
        client,
        dashboard_id,
        [
            {"id": first, "x": 0, "y": 0, "w": 6.5, "h": 4},
            {"id": second, "x": "6", "y": 0, "w": 6, "h": 4},
        ],
    )
    assert response.status_code == 422


async def test_a_layout_for_an_unknown_dashboard_is_404(client: AsyncClient) -> None:
    response = await _layout(client, 999_999, [])
    assert response.status_code == 404


# F008: filter a dashboard by date

EVENT_COLUMN = {"schema": "public", "table": "events", "column": "happened_at"}
BY_KIND = "select kind, sum(amount) as amount from events group by kind order by kind"
TOTAL = "select sum(amount) as amount from events"


@pytest.fixture
def events(target_database: Details) -> Iterator[psycopg.Connection[Any]]:
    """A table with a timestamp column and a date column, in the target database."""
    dsn = get_settings().database_url(target_database["database"])
    with psycopg.connect(dsn.replace("postgresql+psycopg", "postgresql"), autocommit=True) as conn:
        conn.execute("DROP TABLE IF EXISTS events")
        conn.execute(
            "CREATE TABLE events (kind text, amount integer, "
            "happened_at timestamp, day date, at_tz timestamptz, note text)"
        )
        conn.execute(
            "INSERT INTO events (kind, amount, happened_at, day) VALUES "
            "('a', 1, '2026-01-05 10:00', '2026-01-05'), "
            "('b', 20, '2026-01-31 23:00', '2026-01-31'), "
            "('a', 300, '2026-02-01 00:00', '2026-02-01'), "
            "('b', 4000, '2026-03-10 12:00', '2026-03-10')"
        )
        conn.execute(f"GRANT SELECT ON events TO {target_database['username']}")
        yield conn
        conn.execute("DROP TABLE IF EXISTS events")


async def _save_dated(
    client: AsyncClient, dashboard_id: int, sql: str, date_column: object = EVENT_COLUMN
) -> Response:
    return await client.post(
        f"/api/dashboards/{dashboard_id}/charts",
        json={"title": "Events", "sql": sql, "chart_spec": None, "date_column": date_column},
    )


async def _run_range(
    client: AsyncClient, dashboard_id: int, chart_id: int, body: object | None
) -> Response:
    return await client.post(f"/api/dashboards/{dashboard_id}/charts/{chart_id}/run", json=body)


async def _hand_written(client: AsyncClient, connection_id: int, sql: str) -> list[list[Any]]:
    """What the same SQL gives when the condition is written by hand, through a plain query."""
    response = await client.post(f"/api/connections/{connection_id}/query", json={"sql": sql})
    assert response.status_code == 200, response.text
    rows: list[list[Any]] = response.json()["rows"]
    return rows


async def test_a_filtered_run_matches_the_same_sql_written_by_hand(
    client: AsyncClient, target_database: Details, events: psycopg.Connection[Any]
) -> None:
    connection_id = await _connect(client, target_database)
    dashboard_id = await _dashboard(client, connection_id)
    saved = await _save_dated(client, dashboard_id, BY_KIND)
    assert saved.status_code == 201, saved.text
    chart = saved.json()
    assert chart["date_column"] == EVENT_COLUMN
    detail = (await client.get(f"/api/dashboards/{dashboard_id}")).json()
    assert detail["charts"][0]["date_column"] == EVENT_COLUMN

    response = await _run_range(
        client, dashboard_id, chart["id"], {"from": "2026-01-01", "to": "2026-01-31"}
    )
    assert response.status_code == 200, response.text
    run = response.json()
    assert run["error"] is None
    assert run["date_filter"] == "applied"
    assert "CAST('2026-02-01' AS DATE)" in run["filtered_sql"]
    assert run["filtered_sql"] == run["result"]["sql"]
    # The 23:00 row on the last day is in, the midnight row of the next day is out.
    assert run["result"]["rows"] == [["a", "1"], ["b", "20"]]
    by_hand = (
        "select kind, sum(amount) as amount from events "
        "where happened_at >= '2026-01-01' and happened_at < '2026-02-01' "
        "group by kind order by kind"
    )
    assert run["result"]["rows"] == await _hand_written(client, connection_id, by_hand)


async def test_a_kpi_shows_the_total_of_the_range_only(
    client: AsyncClient, target_database: Details, events: psycopg.Connection[Any]
) -> None:
    dashboard_id = await _dashboard(client, await _connect(client, target_database))
    chart = (await _save_dated(client, dashboard_id, TOTAL)).json()

    everything = await _run_range(client, dashboard_id, chart["id"], None)
    assert everything.json()["result"]["rows"] == [["4321"]]
    assert everything.json()["date_filter"] is None
    assert everything.json()["filtered_sql"] is None
    empty = await _run_range(client, dashboard_id, chart["id"], {})
    assert empty.json()["date_filter"] is None

    month = await _run_range(
        client, dashboard_id, chart["id"], {"from": "2026-01-01", "to": "2026-01-31"}
    )
    assert month.json()["result"]["rows"] == [["21"]]


async def test_open_ended_ranges_and_a_single_day(
    client: AsyncClient, target_database: Details, events: psycopg.Connection[Any]
) -> None:
    dashboard_id = await _dashboard(client, await _connect(client, target_database))
    chart = (await _save_dated(client, dashboard_id, TOTAL)).json()

    async def total(body: Details) -> str:
        run = (await _run_range(client, dashboard_id, chart["id"], body)).json()
        assert run["date_filter"] == "applied", run
        value: str = run["result"]["rows"][0][0]
        return value

    assert await total({"from": "2026-02-01"}) == "4300"
    assert await total({"to": "2026-01-31"}) == "21"
    assert await total({"from": "2026-01-31", "to": "2026-01-31"}) == "20"
    assert await total({"from": "2026-01-31", "to": None}) == "4320"


async def test_a_date_column_works_on_a_date_type_and_with_an_alias(
    client: AsyncClient, target_database: Details, events: psycopg.Connection[Any]
) -> None:
    dashboard_id = await _dashboard(client, await _connect(client, target_database))
    column = {**EVENT_COLUMN, "column": "day"}
    chart = (
        await _save_dated(client, dashboard_id, "select sum(e.amount) from events e", column)
    ).json()
    run = (await _run_range(client, dashboard_id, chart["id"], {"to": "2026-01-31"})).json()
    assert run["date_filter"] == "applied"
    assert run["result"]["rows"] == [["21"]]


@pytest.mark.parametrize(
    "sql",
    [
        "select count(*) from events a join events b on a.kind = b.kind",
        "select amount from events union all select amount from events",
    ],
)
async def test_sql_that_cannot_take_the_condition_runs_unfiltered_with_the_note(
    client: AsyncClient, target_database: Details, events: psycopg.Connection[Any], sql: str
) -> None:
    dashboard_id = await _dashboard(client, await _connect(client, target_database))
    chart = (await _save_dated(client, dashboard_id, sql)).json()
    plain = (await _run_range(client, dashboard_id, chart["id"], None)).json()
    run = (await _run_range(client, dashboard_id, chart["id"], {"from": "2026-03-01"})).json()
    assert run["error"] is None
    assert run["date_filter"] == "not_applicable"
    assert run["filtered_sql"] is None
    assert run["result"]["rows"] == plain["result"]["rows"]


async def test_a_chart_without_a_date_column_runs_unfiltered_with_the_note(
    client: AsyncClient, target_database: Details, events: psycopg.Connection[Any]
) -> None:
    dashboard_id = await _dashboard(client, await _connect(client, target_database))
    chart = (await _save_dated(client, dashboard_id, TOTAL, None)).json()
    assert chart["date_column"] is None
    run = (await _run_range(client, dashboard_id, chart["id"], {"from": "2026-03-01"})).json()
    assert run["date_filter"] == "not_applicable"
    assert run["result"]["rows"] == [["4321"]]
    # Charts saved the F006 way, without the field, still work.
    old = (await _save(client, dashboard_id, "select 1 as one", None)).json()
    assert old["date_column"] is None


@pytest.mark.parametrize(
    "body",
    [
        {"from": "2026-02-01", "to": "2026-01-31"},
        {"from": "2026-13-01"},
        {"from": "2026-02-30"},
        {"to": "31/01/2026"},
        {"from": "2026-01-01T00:00:00"},
        {"from": 20260101},
        {"from": ""},
    ],
)
async def test_a_bad_range_is_refused_and_nothing_runs(
    client: AsyncClient,
    target_database: Details,
    events: psycopg.Connection[Any],
    body: Details,
) -> None:
    dashboard_id = await _dashboard(client, await _connect(client, target_database))
    chart = (await _save_dated(client, dashboard_id, TOTAL)).json()
    response = await _run_range(client, dashboard_id, chart["id"], body)
    assert response.status_code == 422, response.text
    assert "result" not in response.json()


@pytest.mark.parametrize(
    ("column", "why"),
    [
        ({"schema": "public", "table": "events", "column": "kind"}, "date or timestamp"),
        ({"schema": "public", "table": "events", "column": "missing"}, "date or timestamp"),
        ({"schema": "public", "table": "orders", "column": "placed_on"}, "table this SQL reads"),
        ({"schema": "other", "table": "events", "column": "day"}, "table this SQL reads"),
    ],
)
async def test_a_wrong_date_column_is_refused_on_save_and_on_patch(
    client: AsyncClient,
    target_database: Details,
    events: psycopg.Connection[Any],
    column: Details,
    why: str,
) -> None:
    dashboard_id = await _dashboard(client, await _connect(client, target_database))
    refused = await _save_dated(client, dashboard_id, TOTAL, column)
    assert refused.status_code == 422, refused.text
    assert refused.json()["detail"]["code"] == "invalid_date_column"
    assert why in refused.json()["detail"]["message"]
    assert (await client.get(f"/api/dashboards/{dashboard_id}")).json()["charts"] == []

    chart = (await _save_dated(client, dashboard_id, TOTAL, EVENT_COLUMN)).json()
    patched = await client.patch(
        f"/api/dashboards/{dashboard_id}/charts/{chart['id']}", json={"date_column": column}
    )
    assert patched.status_code == 422, patched.text
    assert patched.json()["detail"]["code"] == "invalid_date_column"
    opened = (await client.get(f"/api/dashboards/{dashboard_id}")).json()
    assert opened["charts"][0]["date_column"] == EVENT_COLUMN


async def test_the_date_column_can_be_changed_and_removed(
    client: AsyncClient, target_database: Details, events: psycopg.Connection[Any]
) -> None:
    dashboard_id = await _dashboard(client, await _connect(client, target_database))
    chart = (await _save_dated(client, dashboard_id, TOTAL, None)).json()
    url = f"/api/dashboards/{dashboard_id}/charts/{chart['id']}"

    day = {**EVENT_COLUMN, "column": "day"}
    patched = await client.patch(url, json={"date_column": day})
    assert patched.status_code == 200, patched.text
    assert patched.json()["date_column"] == day
    assert patched.json()["x"] == chart["x"]
    run = (await _run_range(client, dashboard_id, chart["id"], {"to": "2026-01-31"})).json()
    assert run["result"]["rows"] == [["21"]]

    removed = await client.patch(url, json={"date_column": None})
    assert removed.status_code == 200
    assert removed.json()["date_column"] is None
    run = (await _run_range(client, dashboard_id, chart["id"], {"to": "2026-01-31"})).json()
    assert run["date_filter"] == "not_applicable"

    assert (await client.patch(url, json={})).status_code == 422
    missing = await client.patch(
        f"/api/dashboards/{dashboard_id}/charts/999999", json={"date_column": None}
    )
    assert missing.status_code == 404


async def test_the_layout_endpoint_keeps_the_date_column(
    client: AsyncClient, target_database: Details, events: psycopg.Connection[Any]
) -> None:
    dashboard_id = await _dashboard(client, await _connect(client, target_database))
    chart = (await _save_dated(client, dashboard_id, TOTAL)).json()
    response = await _layout(
        client,
        dashboard_id,
        [{"id": chart["id"], "x": 1, "y": 0, "w": 6, "h": 4}],
    )
    assert response.status_code == 200, response.text
    assert response.json()["charts"][0]["date_column"] == EVENT_COLUMN


async def _candidates(client: AsyncClient, connection_id: int, sql: str) -> Response:
    return await client.post(
        "/api/dashboards/date-columns", json={"connection_id": connection_id, "sql": sql}
    )


async def test_the_candidate_columns_come_from_the_tables_the_sql_reads(
    client: AsyncClient, target_database: Details, events: psycopg.Connection[Any]
) -> None:
    connection_id = await _connect(client, target_database)

    def labels(response: Response) -> list[str]:
        assert response.status_code == 200, response.text
        return [c["label"] for c in response.json()["columns"]]

    both = await _candidates(
        client, connection_id, "select * from events e join orders o on o.id = e.amount"
    )
    assert labels(both) == [
        "events.happened_at",
        "events.day",
        "events.at_tz",
        "orders.placed_on",
    ]
    assert both.json()["columns"][3] == {
        "schema": "public",
        "table": "orders",
        "column": "placed_on",
        "label": "orders.placed_on",
    }
    assert labels(await _candidates(client, connection_id, "select * from public.orders")) == [
        "orders.placed_on"
    ]
    assert labels(await _candidates(client, connection_id, "select * from customers")) == []
    assert labels(await _candidates(client, connection_id, "select 1")) == []
    with_cte = "with t as (select * from orders) select * from t"
    assert labels(await _candidates(client, connection_id, with_cte)) == ["orders.placed_on"]


async def test_a_schema_other_than_public_is_named_in_the_label(
    client: AsyncClient, target_database: Details, events: psycopg.Connection[Any]
) -> None:
    connection_id = await _connect(client, target_database)
    events.execute("CREATE SCHEMA IF NOT EXISTS archive")
    events.execute("CREATE TABLE archive.events (happened_at date)")
    events.execute(f"GRANT USAGE ON SCHEMA archive TO {target_database['username']}")
    events.execute(f"GRANT SELECT ON archive.events TO {target_database['username']}")
    try:
        both = await _candidates(
            client,
            connection_id,
            "select 1 from archive.events a join public.events p on true",
        )
        assert both.status_code == 200, both.text
        assert [c["label"] for c in both.json()["columns"]] == [
            "archive.events.happened_at",
            "public.events.happened_at",
            "events.day",
            "events.at_tz",
        ]
    finally:
        events.execute("DROP SCHEMA archive CASCADE")


async def test_the_candidates_endpoint_takes_only_sql_the_guard_accepts(
    client: AsyncClient, target_database: Details
) -> None:
    connection_id = await _connect(client, target_database)
    refused = await _candidates(client, connection_id, "delete from orders")
    assert refused.status_code == 422
    assert refused.json()["detail"]["code"] == "sql_rejected"
    missing = await _candidates(client, 999999, "select 1")
    assert missing.status_code == 404
