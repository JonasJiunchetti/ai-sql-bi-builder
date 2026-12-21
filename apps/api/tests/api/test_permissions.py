"""F012: every route declares its minimum role, and each role gets exactly what it may do."""

from typing import Any

import pytest
from httpx import AsyncClient

from bibuilder.main import create_app
from bibuilder.modules.accounts import ROLES, Role
from tests.conftest import ClientAs

pytestmark = pytest.mark.usefixtures("no_connections", "encryption_key")

Details = dict[str, Any]

OPEN = "open"
SIGNED_IN = "signed in"
"""Any session, also one with a temporary password still to change."""

MINIMUM_ROLE: dict[tuple[str, str], str] = {
    ("GET", "/api/health"): OPEN,
    ("POST", "/api/auth/login"): OPEN,
    ("POST", "/api/auth/logout"): SIGNED_IN,
    ("GET", "/api/auth/me"): SIGNED_IN,
    ("POST", "/api/auth/password"): SIGNED_IN,
    ("GET", "/api/admin/settings"): "admin",
    ("POST", "/api/admin/settings/test"): "admin",
    ("PUT", "/api/admin/settings/{key}"): "admin",
    ("DELETE", "/api/admin/settings/{key}"): "admin",
    ("GET", "/api/users"): "admin",
    ("POST", "/api/users"): "admin",
    ("GET", "/api/users/directory"): "builder",
    ("PATCH", "/api/users/{user_id}"): "admin",
    ("DELETE", "/api/users/{user_id}"): "admin",
    ("POST", "/api/users/{user_id}/password"): "admin",
    ("GET", "/api/connections"): "builder",
    ("POST", "/api/connections"): "admin",
    ("POST", "/api/connections/test"): "admin",
    ("POST", "/api/connections/sample"): "admin",
    ("DELETE", "/api/connections/{connection_id}"): "admin",
    ("GET", "/api/connections/{connection_id}/schema"): "builder",
    ("POST", "/api/connections/{connection_id}/query"): "builder",
    ("POST", "/api/questions"): "builder",
    ("GET", "/api/dashboards"): "viewer",
    ("POST", "/api/dashboards"): "builder",
    ("POST", "/api/dashboards/date-columns"): "builder",
    ("GET", "/api/dashboards/{dashboard_id}"): "viewer",
    ("PATCH", "/api/dashboards/{dashboard_id}"): "builder",
    ("DELETE", "/api/dashboards/{dashboard_id}"): "builder",
    ("POST", "/api/dashboards/{dashboard_id}/charts"): "builder",
    ("DELETE", "/api/dashboards/{dashboard_id}/charts/{chart_id}"): "builder",
    ("PATCH", "/api/dashboards/{dashboard_id}/charts/{chart_id}"): "builder",
    ("POST", "/api/dashboards/{dashboard_id}/charts/{chart_id}/run"): "viewer",
    ("PUT", "/api/dashboards/{dashboard_id}/layout"): "builder",
    ("GET", "/api/dashboards/{dashboard_id}/shares"): "builder",
    ("PUT", "/api/dashboards/{dashboard_id}/shares"): "builder",
}
"""Every route of the API and the least it needs. Dashboard edits also need the owner or an
admin (tested below)."""


def _routes() -> set[tuple[str, str]]:
    paths = create_app().openapi()["paths"]
    return {(method.upper(), path) for path, ops in paths.items() for method in ops}


def _concrete(route: str) -> str:
    for name in ("connection_id", "dashboard_id", "chart_id", "user_id", "key"):
        route = route.replace("{" + name + "}", "999999")
    return route


def test_every_route_declares_its_minimum_role() -> None:
    routes = _routes()
    assert routes - MINIMUM_ROLE.keys() == set(), "a new route needs a minimum role here"
    assert MINIMUM_ROLE.keys() - routes == set(), "a route listed here no longer exists"


@pytest.mark.parametrize("role", ROLES)
async def test_each_role_is_refused_exactly_the_routes_above_it(
    client_as: ClientAs, role: Role
) -> None:
    async with client_as(role) as client:
        for (method, route), minimum in sorted(MINIMUM_ROLE.items()):
            if minimum in (OPEN, SIGNED_IN) or route == "/api/auth/logout":
                continue
            response = await client.request(method, _concrete(route), json={})
            refused = ROLES.index(role) < ROLES.index(minimum)
            code = response.json().get("detail", {}) if response.status_code == 403 else {}
            if refused:
                assert response.status_code == 403, (role, method, route, response.text)
                assert code["code"] == "forbidden"
                assert f"Your role ({role}) cannot " in code["message"]
            else:
                assert response.status_code != 403, (role, method, route, response.text)


async def _connect(client: AsyncClient, details: Details) -> int:
    response = await client.post("/api/connections", json={"name": "Sales", **details})
    assert response.status_code == 201, response.text
    created: int = response.json()["id"]
    return created


async def test_a_viewer_cannot_run_sql_or_ask_and_nothing_runs(
    client: AsyncClient, client_as: ClientAs, target_database: Details
) -> None:
    connection_id = await _connect(client, target_database)
    async with client_as("viewer") as viewer:
        query = await viewer.post(
            f"/api/connections/{connection_id}/query", json={"sql": "select pg_sleep(5)"}
        )
        asked = await viewer.post(
            "/api/questions", json={"connection_id": connection_id, "question": "Sales?"}
        )
    for response in (query, asked):
        assert response.status_code == 403, response.text
        assert response.json()["detail"]["code"] == "forbidden"
    assert "run SQL" in query.json()["detail"]["message"]
    assert "ask questions" in asked.json()["detail"]["message"]


async def test_a_viewer_opens_a_dashboard_and_runs_its_tiles_with_a_date_range(
    client: AsyncClient, client_as: ClientAs, target_database: Details
) -> None:
    connection_id = await _connect(client, target_database)
    body = {"name": "Orders", "connection_id": connection_id}
    dashboard = (await client.post("/api/dashboards", json=body)).json()
    chart = (
        await client.post(
            f"/api/dashboards/{dashboard['id']}/charts",
            json={
                "title": "Orders",
                "sql": "select id, placed_on from orders",
                "chart_spec": None,
                "date_column": {"schema": "public", "table": "orders", "column": "placed_on"},
            },
        )
    ).json()
    async with client_as("viewer") as viewer:
        viewer_id = (await viewer.get("/api/auth/me")).json()["id"]
        shared = await client.put(
            f"/api/dashboards/{dashboard['id']}/shares",
            json={"everyone": False, "user_ids": [viewer_id]},
        )
        assert shared.status_code == 200, shared.text
        listed = (await viewer.get("/api/dashboards")).json()["dashboards"]
        opened = await viewer.get(f"/api/dashboards/{dashboard['id']}")
        run = await viewer.post(
            f"/api/dashboards/{dashboard['id']}/charts/{chart['id']}/run",
            json={"from": "2026-01-01", "to": "2026-02-01"},
        )
    assert [d["name"] for d in listed] == ["Orders"]
    assert listed[0]["connection_name"] == "Sales"
    assert opened.status_code == 200, opened.text
    assert run.status_code == 200, run.text
    body = run.json()
    assert body["error"] is None, body
    assert len(body["result"]["rows"]) == 1


async def test_only_the_owner_or_an_admin_edits_a_dashboard(
    client: AsyncClient, client_as: ClientAs, target_database: Details
) -> None:
    connection_id = await _connect(client, target_database)
    async with client_as("builder") as owner, client_as("builder") as other:
        created = await owner.post(
            "/api/dashboards", json={"name": "Owner's", "connection_id": connection_id}
        )
        assert created.status_code == 201, created.text
        dashboard_id = created.json()["id"]
        layout: dict[str, list[object]] = {"charts": []}
        everyone = {"everyone": True, "user_ids": []}
        assert (await owner.put(f"/api/dashboards/{dashboard_id}/shares", json=everyone)).is_success

        refused = [
            await other.put(f"/api/dashboards/{dashboard_id}/layout", json=layout),
            await other.patch(f"/api/dashboards/{dashboard_id}", json={"name": "Mine"}),
            await other.post(
                f"/api/dashboards/{dashboard_id}/charts",
                json={"title": "T", "sql": "select 1", "chart_spec": None},
            ),
            await other.delete(f"/api/dashboards/{dashboard_id}"),
        ]
        for response in refused:
            assert response.status_code == 403, response.text
            assert response.json()["detail"] == {
                "code": "forbidden",
                "message": "Only the owner of this dashboard or an admin can change it.",
            }
        # The other builder still opens it, being shared with everyone (F013).
        assert (await other.get(f"/api/dashboards/{dashboard_id}")).status_code == 200

        assert (await owner.put(f"/api/dashboards/{dashboard_id}/layout", json=layout)).is_success
        renamed = await client.patch(f"/api/dashboards/{dashboard_id}", json={"name": "By admin"})
        assert renamed.status_code == 200, renamed.text
        assert (await client.put(f"/api/dashboards/{dashboard_id}/layout", json=layout)).is_success
        assert (await other.get(f"/api/dashboards/{dashboard_id}")).json()["name"] == "By admin"


async def test_a_dashboard_that_does_not_exist_is_404_not_403(client_as: ClientAs) -> None:
    async with client_as("builder") as builder:
        response = await builder.delete("/api/dashboards/999999")
    assert response.status_code == 404
