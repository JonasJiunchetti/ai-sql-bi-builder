"""F015: the runtime settings store, read order, cache across app instances, secrets, audit."""

import logging
from typing import Any

import pytest
from cryptography.fernet import Fernet
from httpx import AsyncClient, Response
from pydantic import SecretStr
from sqlalchemy import text

from bibuilder.core import crypto, redact
from bibuilder.core.config import get_settings
from bibuilder.core.db import get_engine, get_sessionmaker
from bibuilder.core.errors import ApiError
from bibuilder.main import create_app
from bibuilder.modules.settings import _service as service
from bibuilder.modules.settings import delete_value, get_value, load, set_value
from bibuilder.modules.settings._runtime import RuntimeCache
from tests.auth import add_connection, add_user, signed_in_client
from tests.keys import use_keys
from tests.runtime import env, no_env, store

pytestmark = pytest.mark.usefixtures("no_settings", "no_connections", "encryption_key")

SECRET = "gsk_test_0123456789abcdefghij"
TEN_ROWS = "select n from generate_series(1, 10) as n"


@pytest.fixture(autouse=True)
def fresh(monkeypatch: pytest.MonkeyPatch) -> None:
    """No runtime variable from .env, and no .env warning given yet in this process."""
    no_env(monkeypatch)
    monkeypatch.setattr(service, "_warned", set())


async def _loaded() -> service.Loaded:
    async with get_sessionmaker()() as session:
        return await load(session)


async def _rows(sql: str) -> list[Any]:
    async with get_engine().connect() as conn:
        return list(await conn.execute(text(sql)))


async def _query(client: AsyncClient, connection_id: int) -> Response:
    response = await client.post(f"/api/connections/{connection_id}/query", json={"sql": TEN_ROWS})
    assert response.status_code == 200, response.text
    return response


async def test_read_order_database_then_env_then_default(monkeypatch: pytest.MonkeyPatch) -> None:
    loaded = await _loaded()
    assert (loaded.settings.query_row_limit, loaded.sources["query.row_limit"]) == (
        1000,
        "default",
    )

    env(monkeypatch, query_row_limit=1000)
    await store("query.row_limit", "50")
    loaded = await _loaded()
    assert (loaded.settings.query_row_limit, loaded.sources["query.row_limit"]) == (50, "database")

    async with get_sessionmaker()() as session:
        assert await delete_value(session, "query.row_limit", None)
    env(monkeypatch, query_row_limit=700)
    loaded = await _loaded()
    assert (loaded.settings.query_row_limit, loaded.sources["query.row_limit"]) == (700, "env")


async def test_a_save_reaches_every_app_instance_on_the_next_request(
    client: AsyncClient, target_database: dict[str, Any]
) -> None:
    connection_id = await add_connection({"name": "Sales", **target_database})
    async with signed_in_client(create_app(), await add_user("builder")) as other:
        assert len((await _query(client, connection_id)).json()["rows"]) == 10
        assert len((await _query(other, connection_id)).json()["rows"]) == 10

        await store("query.row_limit", "3")  # as if an admin saved it in another instance

        for instance in (client, other):
            body = (await _query(instance, connection_id)).json()
            assert (len(body["rows"]), body["truncated"]) == (3, True)

        async with get_sessionmaker()() as session:
            await delete_value(session, "query.row_limit", None)
        assert len((await _query(other, connection_id)).json()["rows"]) == 10


async def test_the_cache_rebuilds_only_when_the_version_moves() -> None:
    cache = RuntimeCache()
    async with get_sessionmaker()() as session:
        first = await cache.get(session)
        assert await cache.get(session) is first
    await store("llm.groq.model", "llama-test")
    async with get_sessionmaker()() as session:
        second = await cache.get(session)
    assert second is not first
    assert second.settings.groq_model == "llama-test"
    assert second.chain._main.model == "llama-test"


async def test_a_stored_provider_applies_without_a_restart(
    client: AsyncClient, target_database: dict[str, Any]
) -> None:
    connection_id = await add_connection({"name": "Sample", "is_sample": True, **target_database})
    ask = {"connection_id": connection_id, "question": "What is the total revenue?"}
    response = await client.post("/api/questions", json=ask)
    assert response.json()["detail"]["code"] == "llm_not_configured"

    await store("llm.provider", "fake")
    response = await client.post("/api/questions", json=ask)
    detail = response.json()["detail"]
    # The stored provider answered (the fake knows no canned SQL for this question).
    assert detail["code"] == "llm_invalid_answer", response.text
    assert detail["message"].startswith("Fake ")


async def test_secrets_are_stored_encrypted_and_the_audit_holds_no_value() -> None:
    await store("llm.groq.api_key", SECRET)
    await store("llm.groq.api_key", SECRET + "x")
    async with get_sessionmaker()() as session:
        assert await get_value(session, "llm.groq.api_key") == SecretStr(SECRET + "x")
        await delete_value(session, "llm.groq.api_key", None)

    [audit_columns] = await _rows(
        "SELECT array_agg(column_name::text) FROM information_schema.columns "
        "WHERE table_name = 'settings_audit'"
    )
    assert sorted(audit_columns[0]) == ["action", "changed_at", "changed_by", "id", "key", "via"]
    audit = await _rows("SELECT key, action, via FROM settings_audit ORDER BY id")
    assert [tuple(row) for row in audit] == [
        ("llm.groq.api_key", "created", "app"),
        ("llm.groq.api_key", "updated", "app"),
        ("llm.groq.api_key", "deleted", "app"),
    ]

    await store("llm.groq.api_key", SECRET)
    [(value, is_secret)] = await _rows("SELECT value, is_secret FROM settings")
    assert is_secret and SECRET not in value
    assert crypto.decrypt(value) == SECRET


async def test_every_write_moves_the_version() -> None:
    [(before,)] = await _rows("SELECT version FROM settings_version")
    await store("query.timeout_ms", "2000")
    await store("query.timeout_ms", "3000")
    async with get_sessionmaker()() as session:
        await delete_value(session, "query.timeout_ms", None)
        assert not await delete_value(session, "query.timeout_ms", None)
    [(after,)] = await _rows("SELECT version FROM settings_version")
    assert after == before + 3


@pytest.mark.parametrize(
    ("key", "value", "code"),
    [
        ("query.row_limit", "abc", "setting_invalid"),
        ("query.row_limit", "100001", "setting_invalid"),
        ("query.timeout_ms", "500", "setting_invalid"),
        ("llm.tier", "gold", "setting_invalid"),
        ("llm.groq.api_key", "", "setting_invalid"),
        ("no.such.key", "1", "setting_unknown"),
    ],
)
async def test_invalid_writes_are_refused(key: str, value: str, code: str) -> None:
    async with get_sessionmaker()() as session:
        with pytest.raises(ApiError) as raised:
            await set_value(session, key, value, None)
    assert raised.value.code == code
    assert raised.value.status_code == (404 if code == "setting_unknown" else 422)
    assert value not in raised.value.message or value in ("1", "")
    assert await _rows("SELECT key FROM settings") == []


async def test_the_fake_provider_is_refused_outside_local_test_and_ci(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    await store("llm.provider", "fake")  # saved while APP_ENV allowed it
    monkeypatch.setattr(get_settings(), "app_env", "production")
    async with get_sessionmaker()() as session:
        with pytest.raises(ApiError) as raised:
            await set_value(session, "llm.fallback_provider", "fake", None)
    assert raised.value.code == "setting_invalid"

    with caplog.at_level(logging.ERROR):
        loaded = await _loaded()
    assert loaded.settings.llm_provider == "groq"
    assert "llm.provider" in caplog.text and "fake provider" in caplog.text


async def test_an_unreadable_secret_falls_back_and_names_the_key(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    await store("llm.gemini.api_key", SECRET)
    use_keys(monkeypatch, Fernet.generate_key().decode())  # the key it was saved with is gone
    env(monkeypatch, gemini_api_key=SecretStr("from-env-key-123"))
    with caplog.at_level(logging.ERROR):
        loaded = await _loaded()
    assert loaded.settings.gemini_api_key.get_secret_value() == "from-env-key-123"
    assert loaded.sources["llm.gemini.api_key"] == "env"
    assert "llm.gemini.api_key" in caplog.text
    assert SECRET not in caplog.text


async def test_env_values_warn_once_per_key_without_the_value(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    env(monkeypatch, groq_api_key=SecretStr(SECRET), query_row_limit=1234)
    with caplog.at_level(logging.WARNING):
        await _loaded()
        await _loaded()
    warnings = [r.getMessage() for r in caplog.records if r.levelno == logging.WARNING]
    assert sorted(m.split()[1] for m in warnings) == ["llm.groq.api_key", "query.row_limit"]
    assert SECRET not in caplog.text and "1234" not in caplog.text


async def test_stored_secrets_are_masked_in_logs(caplog: pytest.LogCaptureFixture) -> None:
    redact.install()
    await store("llm.groq.api_key", SECRET)
    async with get_sessionmaker()() as session:
        await RuntimeCache().get(session)
    try:
        with caplog.at_level(logging.INFO):
            logging.getLogger("groq").info("Authorization: Bearer %s", SECRET)
        assert SECRET not in caplog.text
        assert redact.MASK in caplog.text
    finally:
        redact.set_secrets([])
