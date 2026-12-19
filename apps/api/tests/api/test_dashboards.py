"""F006: dashboards on one connection, saved charts and their reruns."""

from collections.abc import AsyncIterator, Iterator
from typing import Any

import psycopg
import pytest
from httpx import ASGITransport, AsyncClient, Response

from bibuilder.core.config import get_settings
from bibuilder.main import create_app
from bibuilder.modules.charts import SPEC_DOES_NOT_FIT
from bibuilder.modules.llm import get_chain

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
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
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
