"""F013: who sees each dashboard."""

from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import text

from bibuilder.core.db import get_engine
from bibuilder.main import create_app
from bibuilder.modules.accounts import User
from tests.auth import add_connection, add_user, signed_in_client

pytestmark = pytest.mark.usefixtures("no_connections", "encryption_key")

Details = dict[str, Any]


async def _share_rows(dashboard_id: int) -> list[int]:
    async with get_engine().connect() as conn:
        rows = await conn.execute(
            text("SELECT user_id FROM dashboard_shares WHERE dashboard_id = :id ORDER BY 1"),
            {"id": dashboard_id},
        )
    return [row[0] for row in rows]


class World:
    """A builder's dashboard with one chart, and two viewers."""

    def __init__(self, builder: User, alice: User, bob: User, dashboard_id: int, chart_id: int):
        self.builder, self.alice, self.bob = builder, alice, bob
        self.dashboard_id, self.chart_id = dashboard_id, chart_id

    async def sees(self, user: User) -> tuple[bool, int, int]:
        """(in the list, detail status, run status) for that user."""
        async with signed_in_client(create_app(), user) as client:
            listed = (await client.get("/api/dashboards")).json()["dashboards"]
            detail = await client.get(f"/api/dashboards/{self.dashboard_id}")
            run = await client.post(
                f"/api/dashboards/{self.dashboard_id}/charts/{self.chart_id}/run"
            )
        in_list = any(d["id"] == self.dashboard_id for d in listed)
        return in_list, detail.status_code, run.status_code

    async def share(self, everyone: bool, user_ids: list[int]) -> Details:
        async with signed_in_client(create_app(), self.builder) as owner:
            response = await owner.put(
                f"/api/dashboards/{self.dashboard_id}/shares",
                json={"everyone": everyone, "user_ids": user_ids},
            )
        assert response.status_code == 200, response.text
        body: Details = response.json()
        return body


@pytest.fixture
async def world(target_database: Details) -> World:
    connection_id = await add_connection({"name": "Sales", **target_database})
    builder = await add_user("builder")
    async with signed_in_client(create_app(), builder) as owner:
        created = await owner.post(
            "/api/dashboards", json={"name": "Sales report", "connection_id": connection_id}
        )
        assert created.status_code == 201, created.text
        dashboard = created.json()
        chart = await owner.post(
            f"/api/dashboards/{dashboard['id']}/charts",
            json={"title": "Names", "sql": "select name from customers", "chart_spec": None},
        )
        assert chart.status_code == 201, chart.text
    assert (dashboard["shared_with_everyone"], dashboard["shared_with_you"]) == (False, False)
    alice, bob = await add_user("viewer"), await add_user("viewer")
    return World(builder, alice, bob, dashboard["id"], chart.json()["id"])


NOT_SEEN = (False, 404, 404)
SEEN = (True, 200, 200)


async def test_new_dashboards_are_shared_with_nobody(world: World) -> None:
    assert await world.sees(world.alice) == NOT_SEEN
    assert await world.sees(await add_user("builder")) == NOT_SEEN
    assert await world.sees(world.builder) == SEEN


async def test_shared_with_one_viewer_only_that_viewer_sees_it(world: World) -> None:
    shares = await world.share(False, [world.alice.id])
    assert shares == {
        "everyone": False,
        "users": [{"id": world.alice.id, "name": world.alice.name, "email": world.alice.email}],
    }
    assert await world.sees(world.alice) == SEEN
    assert await world.sees(world.bob) == NOT_SEEN

    async with signed_in_client(create_app(), world.alice) as alice:
        [listed] = [
            d
            for d in (await alice.get("/api/dashboards")).json()["dashboards"]
            if d["id"] == world.dashboard_id
        ]
        none_of_bobs = await alice.get("/api/dashboards/999999")
    assert listed["shared_with_you"] is True
    assert listed["owner_name"] == world.builder.name
    # Not visible and not there look the same.
    async with signed_in_client(create_app(), world.bob) as bob:
        hidden = await bob.get(f"/api/dashboards/{world.dashboard_id}")
    assert hidden.json() == none_of_bobs.json()


async def test_everyone_in_the_company_sees_it(world: World) -> None:
    await world.share(True, [])
    for user in (world.alice, world.bob, await add_user("builder")):
        assert await world.sees(user) == SEEN
    async with signed_in_client(create_app(), world.bob) as bob:
        [listed] = [
            d
            for d in (await bob.get("/api/dashboards")).json()["dashboards"]
            if d["id"] == world.dashboard_id
        ]
    assert (listed["shared_with_everyone"], listed["shared_with_you"]) == (True, False)


async def test_a_removed_share_hides_it_again(world: World) -> None:
    await world.share(False, [world.alice.id])
    assert await world.sees(world.alice) == SEEN
    await world.share(False, [])
    assert await world.sees(world.alice) == NOT_SEEN
    assert await _share_rows(world.dashboard_id) == []


async def test_shares_give_view_access_only(world: World) -> None:
    await world.share(False, [world.alice.id])
    other = await add_user("builder")
    await world.share(False, [world.alice.id, other.id])
    url = f"/api/dashboards/{world.dashboard_id}"
    async with signed_in_client(create_app(), world.alice) as alice:
        layout = await alice.put(f"{url}/layout", json={"charts": []})
        share = await alice.put(f"{url}/shares", json={"everyone": True, "user_ids": []})
    for response in (layout, share):
        assert response.status_code == 403, response.text
        assert response.json()["detail"]["code"] == "forbidden"
    async with signed_in_client(create_app(), other) as builder:
        responses = [
            await builder.put(f"{url}/layout", json={"charts": []}),
            await builder.put(f"{url}/shares", json={"everyone": True, "user_ids": []}),
            await builder.get(f"{url}/shares"),
            await builder.delete(url),
        ]
    for response in responses:
        assert response.status_code == 403, response.text
        assert "Only the owner" in response.json()["detail"]["message"]
    async with signed_in_client(create_app(), await add_user("builder")) as stranger:
        assert (await stranger.put(f"{url}/layout", json={"charts": []})).status_code == 404
        assert (await stranger.get(f"{url}/shares")).status_code == 404


async def test_an_admin_lists_and_shares_every_dashboard(world: World, client: AsyncClient) -> None:
    listed = [d["id"] for d in (await client.get("/api/dashboards")).json()["dashboards"]]
    assert world.dashboard_id in listed
    response = await client.put(
        f"/api/dashboards/{world.dashboard_id}/shares",
        json={"everyone": False, "user_ids": [world.bob.id]},
    )
    assert response.status_code == 200, response.text
    assert await world.sees(world.bob) == SEEN


async def test_the_owner_admins_and_repeats_are_left_out(world: World, admin: User) -> None:
    shares = await world.share(False, [world.builder.id, admin.id, world.alice.id, world.alice.id])
    assert [u["id"] for u in shares["users"]] == [world.alice.id]
    assert await _share_rows(world.dashboard_id) == [world.alice.id]


async def test_an_unknown_user_is_refused_and_nothing_changes(world: World) -> None:
    await world.share(False, [world.alice.id])
    async with signed_in_client(create_app(), world.builder) as owner:
        response = await owner.put(
            f"/api/dashboards/{world.dashboard_id}/shares",
            json={"everyone": True, "user_ids": [world.bob.id, 999999]},
        )
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "unknown_users"
    assert response.json()["detail"]["user_ids"] == [999999]
    assert await _share_rows(world.dashboard_id) == [world.alice.id]
    assert await world.sees(world.bob) == NOT_SEEN


async def test_a_handed_over_dashboard_keeps_its_shares(
    world: World, client: AsyncClient, admin: User
) -> None:
    await world.share(True, [world.alice.id])
    deleted = await client.delete(f"/api/users/{world.builder.id}?receiver_id={admin.id}")
    assert deleted.status_code == 204, deleted.text
    assert await _share_rows(world.dashboard_id) == [world.alice.id]
    detail = (await client.get(f"/api/dashboards/{world.dashboard_id}")).json()
    assert (detail["owner_id"], detail["shared_with_everyone"]) == (admin.id, True)
    assert await world.sees(world.alice) == SEEN


async def test_deleting_a_user_or_the_dashboard_removes_the_share(
    world: World, client: AsyncClient
) -> None:
    await world.share(False, [world.alice.id, world.bob.id])
    assert (await client.delete(f"/api/users/{world.bob.id}")).status_code == 204
    assert await _share_rows(world.dashboard_id) == [world.alice.id]
    assert (await client.delete(f"/api/dashboards/{world.dashboard_id}")).status_code == 204
    assert await _share_rows(world.dashboard_id) == []
