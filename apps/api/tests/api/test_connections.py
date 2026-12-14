import logging
import time
from typing import Any

import pytest
from cryptography.fernet import Fernet
from httpx import AsyncClient
from pydantic import SecretStr
from sqlalchemy import text

from bibuilder.core.config import get_settings
from bibuilder.core.db import get_engine
from tests.conftest import TARGET_ROLES

pytestmark = pytest.mark.usefixtures("no_connections", "encryption_key")

Details = dict[str, Any]


async def _create(client: AsyncClient, details: Details, name: str = "Sales") -> Details:
    response = await client.post("/api/connections", json={"name": name, **details})
    assert response.status_code == 201, response.text
    created: Details = response.json()
    return created


async def _names(client: AsyncClient) -> list[str]:
    return [c["name"] for c in (await client.get("/api/connections")).json()["connections"]]


async def test_create_list_and_delete(client: AsyncClient, target_database: Details) -> None:
    created = await _create(client, target_database)

    assert created["is_sample"] is False
    assert await _names(client) == ["Sales"]
    assert (await client.delete(f"/api/connections/{created['id']}")).status_code == 204
    assert await _names(client) == []
    # The target is untouched: it can be added again and still has its tables.
    again = await _create(client, target_database)
    schema = await client.get(f"/api/connections/{again['id']}/schema")
    assert len(schema.json()["tables"]) == 3


async def test_password_is_encrypted_and_never_returned_or_logged(
    client: AsyncClient, target_database: Details, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    password = target_database["password"]
    body = {"name": "Sales", **target_database}

    responses = [
        await client.post("/api/connections", json=body),
        await client.post("/api/connections/test", json=target_database),
        await client.post("/api/connections/test", json={**target_database, "database": "nope"}),
        await client.post("/api/connections", json={**body, "port": "not a port"}),
        await client.get("/api/connections"),
    ]
    connection_id = responses[0].json()["id"]
    responses.append(await client.get(f"/api/connections/{connection_id}/schema"))

    assert [r.status_code for r in responses] == [201, 200, 422, 422, 200, 200]
    assert all(password not in r.text for r in responses)
    assert password not in caplog.text
    async with get_engine().connect() as conn:
        stored = (await conn.execute(text("SELECT password_encrypted FROM connections"))).scalar()
    assert stored
    assert password not in stored


async def test_duplicate_name_is_rejected(client: AsyncClient, target_database: Details) -> None:
    await _create(client, target_database)

    response = await client.post("/api/connections", json={"name": " Sales ", **target_database})

    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "name_taken"


@pytest.mark.parametrize(
    ("change", "code"),
    [
        ({"password": "wrong"}, "wrong_credentials"),
        ({"database": "nope"}, "unknown_database"),
        ({"host": "no-such-host.invalid"}, "unknown_host"),
        ({"port": 1}, "unreachable"),
        ({"tls_mode": "require"}, "tls_unsupported"),
    ],
)
async def test_failed_connection_is_explained_and_not_saved(
    client: AsyncClient, target_database: Details, change: Details, code: str
) -> None:
    details = {**target_database, **change}
    started = time.monotonic()

    tested = await client.post("/api/connections/test", json=details)
    saved = await client.post("/api/connections", json={"name": "Sales", **details})

    assert time.monotonic() - started < 20
    for response in (tested, saved):
        assert response.status_code == 422
        assert response.json()["detail"]["code"] == code
    assert await _names(client) == []


async def test_own_database_is_rejected(client: AsyncClient) -> None:
    settings = get_settings()
    details = {
        "host": settings.postgres_host,
        "port": settings.postgres_port,
        "database": settings.postgres_db,
        "username": settings.postgres_user,
        "password": settings.postgres_password,
    }

    response = await client.post("/api/connections", json={"name": "Own", **details})

    assert response.json()["detail"]["code"] == "own_database"
    assert await _names(client) == []


async def test_missing_key_blocks_saving_but_not_testing(
    client: AsyncClient, target_database: Details, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "connection_encryption_key", SecretStr(""))

    saved = await client.post("/api/connections", json={"name": "Sales", **target_database})
    tested = await client.post("/api/connections/test", json=target_database)

    assert saved.status_code == 503
    assert saved.json()["detail"]["code"] == "encryption_key_missing"
    assert tested.status_code == 200


async def test_changed_key_asks_to_add_the_connection_again(
    client: AsyncClient, target_database: Details, monkeypatch: pytest.MonkeyPatch
) -> None:
    created = await _create(client, target_database)
    monkeypatch.setattr(
        get_settings(), "connection_encryption_key", SecretStr(Fernet.generate_key().decode())
    )

    response = await client.get(f"/api/connections/{created['id']}/schema")

    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "password_unreadable"


async def test_schema_shows_only_what_the_role_can_read(
    client: AsyncClient, target_database: Details
) -> None:
    created = await _create(client, target_database)

    tables = (await client.get(f"/api/connections/{created['id']}/schema")).json()["tables"]

    assert [(t["name"], t["kind"]) for t in tables] == [
        ("customers", "table"),
        ("order_totals", "view"),
        ("orders", "table"),
    ]
    customers, _, orders = tables
    assert customers["comment"] == "People who buy"
    # "secret" exists but the role has no grant on it.
    assert [c["name"] for c in customers["columns"]] == ["id", "name"]
    assert customers["columns"][0]["primary_key"] is True
    assert customers["columns"][1]["comment"] == "Full name"
    assert orders["columns"][1]["references"] == "public.customers.id"
    assert orders["columns"][2]["type"] == "numeric(10,2)"


async def test_role_without_readable_tables_gets_an_empty_schema(
    client: AsyncClient, target_database: Details
) -> None:
    created = await _create(client, {**target_database, "username": TARGET_ROLES[1]})

    response = await client.get(f"/api/connections/{created['id']}/schema")

    assert response.json() == {"tables": []}


async def test_unknown_connection(client: AsyncClient) -> None:
    for response in (
        await client.get("/api/connections/999999/schema"),
        await client.delete("/api/connections/999999"),
    ):
        assert response.status_code == 404
        assert response.json()["detail"]["code"] == "connection_not_found"


async def test_sample_database_is_offered_once(
    client: AsyncClient, target_database: Details, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Stand-in for the sampledb service, so the suite does not depend on it.
    from bibuilder.modules.connections import _service

    monkeypatch.setattr(_service, "SAMPLE_HOST", target_database["host"])
    monkeypatch.setattr(_service, "SAMPLE_DATABASE", target_database["database"])
    monkeypatch.setattr(_service, "SAMPLE_ROLE", target_database["username"])
    monkeypatch.setattr(
        get_settings(), "sampledb_reader_password", SecretStr(target_database["password"])
    )
    assert (await client.get("/api/connections")).json()["sample_available"] is True

    created = await client.post("/api/connections/sample")
    again = await client.post("/api/connections/sample")

    assert created.status_code == 201
    assert created.json()["is_sample"] is True
    assert again.json()["detail"]["code"] == "sample_exists"
    assert (await client.get("/api/connections")).json()["sample_available"] is False
