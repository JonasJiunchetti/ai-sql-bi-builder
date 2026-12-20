"""F011: admins add users, change roles, reset passwords and delete users for good."""

import secrets
from dataclasses import replace
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from bibuilder.core.db import get_engine
from bibuilder.main import create_app
from bibuilder.modules.accounts import User, _holdings
from bibuilder.modules.accounts._sessions import COOKIE
from tests.auth import PASSWORD, add_user, signed_in_client
from tests.conftest import ClientAs

pytestmark = pytest.mark.usefixtures("no_connections", "encryption_key")

Details = dict[str, Any]


async def _connection(client: AsyncClient, details: Details) -> int:
    response = await client.post("/api/connections", json={**details, "name": "Sales"})
    assert response.status_code == 201, response.text
    return int(response.json()["id"])


async def _dashboard(client: AsyncClient, connection_id: int, name: str) -> int:
    response = await client.post(
        "/api/dashboards", json={"name": name, "connection_id": connection_id}
    )
    assert response.status_code == 201, response.text
    return int(response.json()["id"])


async def _owner(dashboard_id: int) -> int | None:
    async with get_engine().connect() as conn:
        owner: int | None = await conn.scalar(
            text("SELECT owner_id FROM dashboards WHERE id = :id"), {"id": dashboard_id}
        )
    return owner


async def _login(email: str, password: str) -> int:
    async with AsyncClient(transport=ASGITransport(app=create_app()), base_url="http://test") as c:
        response = await c.post("/api/auth/login", json={"email": email, "password": password})
        return response.status_code


async def _user_ids() -> set[int]:
    async with get_engine().connect() as conn:
        return set(await conn.scalars(text("SELECT id FROM users")))


async def test_add_a_viewer_who_must_change_the_temporary_password(client: AsyncClient) -> None:
    email = f"vera.viewer.{secrets.token_hex(4)}@example.test"
    response = await client.post(
        "/api/users",
        json={
            "name": "Vera Viewer",
            "email": email.replace("vera", "Vera"),
            "role": "viewer",
            "temporary_password": "temporary password 1",
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["email"] == email
    assert body["must_change_password"] is True
    assert body["dashboard_count"] == 0
    assert "password" not in str(body).replace("must_change_password", "")

    async with AsyncClient(transport=ASGITransport(app=create_app()), base_url="http://test") as c:
        login = await c.post(
            "/api/auth/login",
            json={"email": email, "password": "temporary password 1"},
        )
        assert login.status_code == 200
        assert login.json()["must_change_password"] is True
        assert (await c.get("/api/dashboards")).json()["detail"]["code"] == (
            "password_change_required"
        )

    listed = (await client.get("/api/users")).json()["users"]
    assert any(u["email"] == email for u in listed)


async def test_an_email_already_used_in_any_case_is_refused(client: AsyncClient) -> None:
    taken = await add_user("builder")
    response = await client.post(
        "/api/users",
        json={
            "name": "Again",
            "email": taken.email.upper(),
            "role": "viewer",
            "temporary_password": "temporary password 1",
        },
    )
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "email_taken"


async def test_a_short_temporary_password_is_refused(client: AsyncClient) -> None:
    response = await client.post(
        "/api/users",
        json={"name": "S", "email": "s@example.test", "role": "viewer", "temporary_password": "x"},
    )
    assert response.status_code == 422


async def test_delete_needs_a_receiver_and_keeps_the_dashboards(
    client: AsyncClient, admin: User, target_database: Details
) -> None:
    builder = await add_user("builder")
    async with signed_in_client(create_app(), builder) as as_builder:
        connection_id = await _connection(as_builder, target_database)
        first = await _dashboard(as_builder, connection_id, "Sales by week")
        second = await _dashboard(as_builder, connection_id, "Stock")
        builder_token = as_builder.cookies[COOKIE]

    listed = {u["id"]: u for u in (await client.get("/api/users")).json()["users"]}
    assert listed[builder.id]["dashboard_count"] == 2

    refused = await client.delete(f"/api/users/{builder.id}")
    assert refused.status_code == 409
    detail = refused.json()["detail"]
    assert detail["code"] == "receiver_required"
    assert [d["name"] for d in detail["dashboards"]] == ["Sales by week", "Stock"]
    assert builder.id in await _user_ids()

    viewer = await add_user("viewer")
    as_viewer = await client.delete(f"/api/users/{builder.id}?receiver_id={viewer.id}")
    assert as_viewer.status_code == 422
    assert as_viewer.json()["detail"]["code"] == "invalid_receiver"
    as_self = await client.delete(f"/api/users/{builder.id}?receiver_id={builder.id}")
    assert as_self.status_code == 422

    deleted = await client.delete(f"/api/users/{builder.id}?receiver_id={admin.id}")
    assert deleted.status_code == 204
    assert builder.id not in await _user_ids()
    assert (await _owner(first), await _owner(second)) == (admin.id, admin.id)
    async with AsyncClient(
        transport=ASGITransport(app=create_app()),
        base_url="http://test",
        cookies={COOKIE: builder_token},
    ) as replay:
        assert (await replay.get("/api/auth/me")).status_code == 401
    async with get_engine().connect() as conn:
        left = await conn.scalar(
            text("SELECT count(*) FROM sessions WHERE user_id = :id"), {"id": builder.id}
        )
    assert left == 0


async def test_a_user_with_no_dashboards_is_deleted_without_a_receiver(client: AsyncClient) -> None:
    viewer = await add_user("viewer")
    assert (await client.delete(f"/api/users/{viewer.id}")).status_code == 204
    assert (await client.delete(f"/api/users/{viewer.id}")).status_code == 404


async def test_demoting_an_owner_to_viewer_needs_a_receiver(
    client: AsyncClient, target_database: Details
) -> None:
    builder = await add_user("builder")
    receiver = await add_user("builder")
    async with signed_in_client(create_app(), builder) as as_builder:
        dashboard = await _dashboard(
            as_builder, await _connection(as_builder, target_database), "Mine"
        )
        refused = await client.patch(f"/api/users/{builder.id}", json={"role": "viewer"})
        assert refused.status_code == 409
        assert refused.json()["detail"]["code"] == "receiver_required"
        assert (await as_builder.get("/api/auth/me")).status_code == 200  # nothing changed

        done = await client.patch(
            f"/api/users/{builder.id}", json={"role": "viewer", "receiver_id": receiver.id}
        )
        assert done.status_code == 200, done.text
        assert done.json()["role"] == "viewer"
        assert await _owner(dashboard) == receiver.id
        # The role change ended the user's sessions.
        assert (await as_builder.get("/api/auth/me")).status_code == 401


async def test_a_role_change_ends_the_sessions(client: AsyncClient) -> None:
    viewer = await add_user("viewer")
    async with signed_in_client(create_app(), viewer) as as_viewer:
        response = await client.patch(f"/api/users/{viewer.id}", json={"role": "builder"})
        assert response.status_code == 200
        assert (await as_viewer.get("/api/auth/me")).status_code == 401
    assert await _login(viewer.email, PASSWORD) == 200


async def test_reset_password_sets_a_temporary_one_and_ends_sessions(client: AsyncClient) -> None:
    builder = await add_user("builder")
    async with signed_in_client(create_app(), builder) as as_builder:
        response = await client.post(
            f"/api/users/{builder.id}/password", json={"temporary_password": "a new temporary one"}
        )
        assert response.status_code == 204
        assert (await as_builder.get("/api/auth/me")).status_code == 401
    assert await _login(builder.email, PASSWORD) == 401
    assert await _login(builder.email, "a new temporary one") == 200
    async with get_engine().connect() as conn:
        must = await conn.scalar(
            text("SELECT must_change_password FROM users WHERE id = :id"), {"id": builder.id}
        )
    assert must is True


async def test_reset_password_unlocks_a_locked_account(client: AsyncClient) -> None:
    viewer = await add_user("viewer")
    for _ in range(10):
        await _login(viewer.email, "wrong password here")
    assert await _login(viewer.email, PASSWORD) == 429
    await client.post(
        f"/api/users/{viewer.id}/password", json={"temporary_password": "a new temporary one"}
    )
    assert await _login(viewer.email, "a new temporary one") == 200


async def test_an_admin_cannot_delete_or_demote_themselves(
    client: AsyncClient, admin: User
) -> None:
    deleted = await client.delete(f"/api/users/{admin.id}")
    assert deleted.status_code == 409
    assert "your own account" in deleted.json()["detail"]["message"]
    demoted = await client.patch(f"/api/users/{admin.id}", json={"role": "builder"})
    assert demoted.status_code == 409
    assert "your own role" in demoted.json()["detail"]["message"]
    reset = await client.post(
        f"/api/users/{admin.id}/password", json={"temporary_password": "a new temporary one"}
    )
    assert reset.status_code == 409
    assert admin.id in await _user_ids()


async def test_the_last_admin_cannot_be_deleted_or_demoted(client_as: ClientAs) -> None:
    """Every other admin is hidden as a builder for this test, then put back."""
    async with get_engine().begin() as conn:
        others = list(
            await conn.scalars(
                text("UPDATE users SET role = 'builder' WHERE role = 'admin' RETURNING id")
            )
        )
    try:
        last = await add_user("admin")
        other = await add_user("admin")
        async with signed_in_client(create_app(), other) as as_other:
            # Two admins: one may demote the other, who is then not an admin any more.
            assert (
                await as_other.patch(f"/api/users/{last.id}", json={"role": "builder"})
            ).status_code == 200
            assert (
                await as_other.patch(f"/api/users/{last.id}", json={"role": "admin"})
            ).status_code == 200
        async with signed_in_client(create_app(), last) as as_last:
            # Now `other` steps down; `last` becomes the only admin.
            assert (
                await as_last.patch(f"/api/users/{other.id}", json={"role": "builder"})
            ).status_code == 200
            mine = await as_last.patch(f"/api/users/{last.id}", json={"role": "viewer"})
            assert mine.status_code == 409
            gone = await as_last.delete(f"/api/users/{last.id}")
            assert gone.status_code == 409
    finally:
        async with get_engine().begin() as conn:
            await conn.execute(
                text("UPDATE users SET role = 'admin' WHERE id = ANY(:ids)"), {"ids": others}
            )


@pytest.mark.parametrize("role", ["viewer", "builder"])
async def test_non_admins_get_403_on_every_users_route(client_as: ClientAs, role: str) -> None:
    target = await add_user("viewer")
    async with client_as(role) as c:  # type: ignore[arg-type]
        calls = [
            await c.get("/api/users"),
            await c.post(
                "/api/users",
                json={
                    "name": "X",
                    "email": "x@example.test",
                    "role": "admin",
                    "temporary_password": "temporary password 1",
                },
            ),
            await c.patch(f"/api/users/{target.id}", json={"role": "admin"}),
            await c.post(
                f"/api/users/{target.id}/password",
                json={"temporary_password": "temporary password 1"},
            ),
            await c.delete(f"/api/users/{target.id}"),
        ]
    for response in calls:
        assert response.status_code == 403, response.text
        assert response.json()["detail"]["code"] == "forbidden"
        assert "manage users" in response.json()["detail"]["message"]
    assert target.id in await _user_ids()


async def test_the_directory_is_for_builders_and_admins(client_as: ClientAs) -> None:
    async with client_as("viewer") as viewer:
        assert (await viewer.get("/api/users/directory")).status_code == 403
    async with client_as("builder") as builder:
        response = await builder.get("/api/users/directory")
    assert response.status_code == 200
    entry = response.json()["users"][0]
    assert set(entry) == {"id", "name", "email", "role"}


async def test_a_delete_that_fails_half_way_changes_nothing(
    client: AsyncClient, admin: User, target_database: Details, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The dashboards are moved first; when a later step fails, the move is undone too."""
    builder = await add_user("builder")
    async with signed_in_client(create_app(), builder) as as_builder:
        dashboard = await _dashboard(
            as_builder, await _connection(as_builder, target_database), "Half way"
        )

    real = _holdings._registered["dashboards"]

    async def hand_over_then_fail(db: AsyncSession, from_id: int, to_id: int) -> None:
        await real.hand_over(db, from_id, to_id)
        raise RuntimeError("the next step failed")

    monkeypatch.setitem(
        _holdings._registered, "dashboards", replace(real, hand_over=hand_over_then_fail)
    )
    with pytest.raises(RuntimeError):
        await client.delete(f"/api/users/{builder.id}?receiver_id={admin.id}")
    assert builder.id in await _user_ids()
    assert await _owner(dashboard) == builder.id
