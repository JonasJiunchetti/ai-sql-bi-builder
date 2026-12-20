"""F010: sign-in, sessions, the open-route list, the Origin check and create-admin."""

import time
from datetime import timedelta

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select, text, update

from bibuilder.core.db import get_engine, get_sessionmaker
from bibuilder.main import OPEN_ROUTES, create_app
from bibuilder.modules.accounts import User
from bibuilder.modules.accounts._models import Session
from bibuilder.modules.accounts._sessions import COOKIE, now
from tests.auth import PASSWORD, add_user, signed_in_client

WRONG = {"code": "wrong_credentials", "message": "Wrong email or password."}


async def _login(client: AsyncClient, email: str, password: str = PASSWORD) -> tuple[int, dict]:  # type: ignore[type-arg]
    response = await client.post("/api/auth/login", json={"email": email, "password": password})
    return response.status_code, response.json()


@pytest.fixture
async def user() -> User:
    return await add_user("builder", email=f"Builder-{time.time_ns()}@Example.test".lower())


async def test_sign_in_with_another_letter_case(anon_client: AsyncClient, user: User) -> None:
    status, body = await _login(anon_client, user.email.upper())
    assert status == 200, body
    assert body == {
        "id": user.id,
        "email": user.email,
        "name": user.name,
        "role": "builder",
        "must_change_password": False,
    }
    cookie = anon_client.cookies.get(COOKIE)
    assert cookie and len(cookie) >= 43
    me = await anon_client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.json()["id"] == user.id


async def test_set_cookie_attributes(anon_client: AsyncClient, user: User) -> None:
    response = await anon_client.post(
        "/api/auth/login", json={"email": user.email, "password": PASSWORD}
    )
    header = response.headers["set-cookie"].lower()
    assert "httponly" in header
    assert "samesite=lax" in header
    assert "path=/" in header
    assert "domain" not in header
    # APP_ENV is local in tests: no Secure flag over plain HTTP (foundations §7.1).
    assert "secure" not in header


async def test_only_the_hash_of_the_token_is_stored(anon_client: AsyncClient, user: User) -> None:
    await _login(anon_client, user.email)
    token = anon_client.cookies[COOKIE]
    async with get_sessionmaker()() as db:
        stored = list(
            await db.scalars(select(Session.token_hash).where(Session.user_id == user.id))
        )
    assert stored
    assert all(token.encode() not in value for value in stored)


async def test_wrong_password_and_unknown_email_answer_the_same(
    anon_client: AsyncClient, user: User
) -> None:
    timings = {}
    for label, email, password in (
        ("wrong password", user.email, "not the password at all"),
        ("unknown email", "nobody-here@example.test", "not the password at all"),
    ):
        start = time.perf_counter()
        status, body = await _login(anon_client, email, password)
        timings[label] = time.perf_counter() - start
        assert (status, body) == (401, {"detail": WRONG}), label
    fast, slow = sorted(timings.values())
    # Both check an Argon2 hash; an unknown email must not answer in a fraction of the time.
    assert fast > slow / 3, timings


async def test_ten_failures_lock_the_account_for_fifteen_minutes(
    anon_client: AsyncClient, user: User
) -> None:
    for _ in range(10):
        assert (await _login(anon_client, user.email, "wrong password here"))[0] == 401
    status, body = await _login(anon_client, user.email)
    assert status == 429
    assert body["detail"]["code"] == "account_locked"
    assert "15 minutes" in body["detail"]["message"]
    assert "email" not in body["detail"]["message"].lower()

    # Fifteen minutes later (the lock time moved back), the right password works again.
    async with get_engine().begin() as conn:
        await conn.execute(
            update(User).where(User.id == user.id).values(locked_until=now() - timedelta(seconds=1))
        )
    assert (await _login(anon_client, user.email))[0] == 200


async def test_a_success_resets_the_failure_count(anon_client: AsyncClient, user: User) -> None:
    for _ in range(9):
        await _login(anon_client, user.email, "wrong password here")
    assert (await _login(anon_client, user.email))[0] == 200
    for _ in range(9):
        await _login(anon_client, user.email, "wrong password here")
    assert (await _login(anon_client, user.email))[0] == 200


def api_routes() -> set[tuple[str, str]]:
    """Every (method, path) the API serves, from its own description."""
    paths = create_app().openapi()["paths"]
    return {(method.upper(), path) for path, ops in paths.items() for method in ops}


async def test_without_a_session_every_route_but_two_is_401(anon_client: AsyncClient) -> None:
    routes = api_routes()
    assert routes >= OPEN_ROUTES
    assert len(routes) > 20
    for method, route in sorted(routes - OPEN_ROUTES):
        path = route.replace("{connection_id}", "1").replace("{dashboard_id}", "1")
        path = path.replace("{chart_id}", "1").replace("{user_id}", "1")
        response = await anon_client.request(method, path, json={})
        assert response.status_code == 401, (method, route, response.text)
        assert response.json()["detail"]["code"] == "not_signed_in"
    assert (await anon_client.get("/api/openapi.json")).status_code == 401
    assert (await anon_client.get("/api/docs")).status_code == 401
    assert (await anon_client.get("/api/health")).status_code == 200


async def test_signed_in_admin_can_read_the_api_description(client: AsyncClient) -> None:
    assert (await client.get("/api/openapi.json")).status_code == 200
    assert (await client.get("/api/docs")).status_code == 200


async def test_sign_out_ends_the_session_even_if_the_cookie_is_replayed(
    anon_client: AsyncClient, user: User
) -> None:
    await _login(anon_client, user.email)
    token = anon_client.cookies[COOKIE]
    response = await anon_client.post("/api/auth/logout")
    assert response.status_code == 204
    assert 'bibuilder_session=""' in response.headers["set-cookie"]
    async with AsyncClient(
        transport=ASGITransport(app=create_app()), base_url="http://test", cookies={COOKIE: token}
    ) as replay:
        assert (await replay.get("/api/auth/me")).status_code == 401


async def _age_sessions(user_id: int, **ago: timedelta) -> None:
    async with get_engine().begin() as conn:
        await conn.execute(
            update(Session)
            .where(Session.user_id == user_id)
            .values(**{column: now() - delta for column, delta in ago.items()})
        )


async def test_an_idle_session_ends(user: User) -> None:
    async with signed_in_client(create_app(), user) as client:
        await _age_sessions(user.id, last_used_at=timedelta(days=7, seconds=1))
        assert (await client.get("/api/auth/me")).status_code == 401


async def test_a_session_ends_after_the_maximum_even_if_used(user: User) -> None:
    async with signed_in_client(create_app(), user) as client:
        await _age_sessions(user.id, created_at=timedelta(days=30, seconds=1))
        assert (await client.get("/api/auth/me")).status_code == 401


async def test_a_session_used_within_the_idle_time_lives_on(user: User) -> None:
    async with signed_in_client(create_app(), user) as client:
        await _age_sessions(user.id, last_used_at=timedelta(days=6), created_at=timedelta(days=6))
        assert (await client.get("/api/auth/me")).status_code == 200
        async with get_sessionmaker()() as db:
            used = await db.scalar(select(Session.last_used_at).where(Session.user_id == user.id))
        assert used is not None and now() - used < timedelta(minutes=1)


async def test_a_temporary_password_must_be_changed_first() -> None:
    user = await add_user("viewer", must_change_password=True)
    async with signed_in_client(create_app(), user) as client:
        me = await client.get("/api/auth/me")
        assert me.json()["must_change_password"] is True
        refused = await client.get("/api/dashboards")
        assert refused.status_code == 403
        assert refused.json()["detail"]["code"] == "password_change_required"

        changed = await client.post(
            "/api/auth/password",
            json={"current_password": PASSWORD, "new_password": "a brand new password"},
        )
        assert changed.status_code == 204, changed.text
        assert (await client.get("/api/dashboards")).status_code == 200
        assert (await client.get("/api/auth/me")).json()["must_change_password"] is False


async def test_changing_the_password_ends_the_other_sessions(user: User) -> None:
    app = create_app()
    async with signed_in_client(app, user) as this, signed_in_client(app, user) as other:
        wrong = await this.post(
            "/api/auth/password",
            json={"current_password": "not my password", "new_password": "a brand new password"},
        )
        assert wrong.status_code == 422
        assert wrong.json()["detail"]["code"] == "wrong_password"
        short = await this.post(
            "/api/auth/password", json={"current_password": PASSWORD, "new_password": "short"}
        )
        assert short.status_code == 422

        ok = await this.post(
            "/api/auth/password",
            json={"current_password": PASSWORD, "new_password": "a brand new password"},
        )
        assert ok.status_code == 204
        assert (await this.get("/api/auth/me")).status_code == 200
        assert (await other.get("/api/auth/me")).status_code == 401
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as fresh:
        assert (await _login(fresh, user.email, "a brand new password"))[0] == 200
        assert (await _login(fresh, user.email, PASSWORD))[0] == 401


@pytest.mark.parametrize(
    "origin", ["http://evil.example", "null", "http://test.evil.example", "https://test"]
)
async def test_a_write_from_another_origin_is_refused(
    anon_client: AsyncClient, user: User, origin: str
) -> None:
    response = await anon_client.post(
        "/api/auth/login",
        json={"email": user.email, "password": PASSWORD},
        headers={"Origin": origin},
    )
    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "bad_origin"
    assert COOKIE not in anon_client.cookies


async def test_a_signed_in_write_from_another_origin_changes_nothing(client: AsyncClient) -> None:
    async with get_engine().connect() as conn:
        before = await conn.scalar(text("SELECT count(*) FROM dashboards"))
    response = await client.post(
        "/api/dashboards",
        json={"name": "Evil", "connection_id": 1},
        headers={"Origin": "http://evil.example"},
    )
    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "bad_origin"
    async with get_engine().connect() as conn:
        assert await conn.scalar(text("SELECT count(*) FROM dashboards")) == before


@pytest.mark.parametrize("origin", ["http://test", "HTTP://TEST:80"])
async def test_the_own_origin_is_accepted(
    anon_client: AsyncClient, user: User, origin: str
) -> None:
    response = await anon_client.post(
        "/api/auth/login",
        json={"email": user.email, "password": PASSWORD},
        headers={"Origin": origin},
    )
    assert response.status_code == 200


async def test_the_forwarded_origin_behind_the_proxy_is_accepted(
    anon_client: AsyncClient, user: User
) -> None:
    response = await anon_client.post(
        "/api/auth/login",
        json={"email": user.email, "password": PASSWORD},
        headers={
            "Origin": "http://localhost:8080",
            "Host": "localhost:8080",
            "X-Forwarded-Proto": "http",
        },
    )
    assert response.status_code == 200


async def test_reads_are_not_origin_checked(client: AsyncClient) -> None:
    response = await client.get("/api/auth/me", headers={"Origin": "http://evil.example"})
    assert response.status_code == 200


async def test_a_new_dashboard_belongs_to_its_creator(
    client: AsyncClient,
    admin: User,
    no_connections: None,
    encryption_key: str,
    target_database: dict,  # type: ignore[type-arg]
) -> None:
    connection = await client.post("/api/connections", json={**target_database, "name": "Own"})
    created = await client.post(
        "/api/dashboards", json={"name": "Mine", "connection_id": connection.json()["id"]}
    )
    async with get_engine().connect() as conn:
        owner = await conn.scalar(
            text("SELECT owner_id FROM dashboards WHERE id = :id"), {"id": created.json()["id"]}
        )
    assert owner == admin.id
