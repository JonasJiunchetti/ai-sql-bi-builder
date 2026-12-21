"""F016: the admin Settings page's API. Providers are mocked; no real LLM is called."""

import logging
from typing import Any

import pytest
from httpx import AsyncClient
from pydantic import SecretStr
from sqlalchemy import text

from bibuilder.core.config import get_settings
from bibuilder.core.db import get_engine
from bibuilder.modules import llm
from bibuilder.modules.llm import ProviderRefused, SqlAnswer
from bibuilder.modules.llm import _groq as groq_module
from bibuilder.modules.settings import _service as service
from tests.auth import add_connection
from tests.conftest import ClientAs
from tests.runtime import env, no_env, store

pytestmark = pytest.mark.usefixtures("no_settings", "no_connections", "encryption_key")

OLD_KEY = "gsk_old_0123456789abcdefghij"
NEW_KEY = "gsk_new_9876543210zyxwvutsrq"
BAD_KEY = "gsk_bad_aaaabbbbccccddddeeee"
TEN_ROWS = "select n from generate_series(1, 10) as n"


class Checks:
    """Stands in for llm.check_provider: refuses BAD_KEY, accepts any other key."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, str, str]] = []

    async def __call__(self, name: str, api_key: SecretStr, model: str) -> None:
        self.calls.append((name, api_key.get_secret_value(), model))
        if api_key.get_secret_value() == BAD_KEY:
            raise ProviderRefused(f"{name.capitalize()} refused the API key.")


@pytest.fixture(autouse=True)
def checks(monkeypatch: pytest.MonkeyPatch) -> Checks:
    no_env(monkeypatch)
    monkeypatch.setattr(service, "_warned", set())
    fake = Checks()
    monkeypatch.setattr(llm, "check_provider", fake)
    return fake


def _by_key(body: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {item["key"]: item for item in body["settings"]}


async def _stored(key: str) -> list[Any]:
    async with get_engine().connect() as conn:
        rows = await conn.execute(text("SELECT value FROM settings WHERE key = :k"), {"k": key})
        return list(rows)


async def test_lists_both_groups_with_sources_and_masked_secrets(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    env(monkeypatch, query_timeout_ms=20_000)
    await store("llm.groq.api_key", OLD_KEY)
    await store("query.row_limit", "50")

    response = await client.get("/api/admin/settings")
    assert response.status_code == 200, response.text
    assert OLD_KEY not in response.text
    items = _by_key(response.json())
    assert {item["group"] for item in items.values()} == {"ai", "query"}
    groq_key = items["llm.groq.api_key"]
    assert groq_key | {"label": None} == {
        "key": "llm.groq.api_key",
        "group": "ai",
        "label": None,
        "secret": True,
        "value": None,
        "is_set": True,
        "mask": "gsk_...ghij",
        "source": "database",
        "env_variable": "GROQ_API_KEY",
        "choices": None,
        "minimum": None,
        "maximum": None,
    }
    assert items["llm.gemini.api_key"] | {"label": None} == items["llm.gemini.api_key"] | {
        "label": None,
        "is_set": False,
        "mask": None,
        "source": "default",
    }
    rows, timeout = items["query.row_limit"], items["query.timeout_ms"]
    assert (rows["value"], rows["source"], rows["minimum"], rows["maximum"]) == (
        50,
        "database",
        1,
        100_000,
    )
    assert (timeout["value"], timeout["source"]) == (20_000, "env")
    assert items["llm.groq.model"]["value"] == "openai/gpt-oss-120b"
    assert items["llm.tier"]["choices"] == ["free", "paid"]


@pytest.mark.parametrize(
    ("secret", "shown"), [("short-key", "..."), ("abcdefghijkl", "abcd...ijkl")]
)
def test_a_short_secret_shows_no_characters(secret: str, shown: str) -> None:
    assert service.mask(secret) == shown


async def test_a_refused_key_saves_nothing_and_never_echoes_the_key(
    client: AsyncClient, checks: Checks
) -> None:
    await store("llm.groq.api_key", OLD_KEY)
    response = await client.put("/api/admin/settings/llm.groq.api_key", json={"value": BAD_KEY})
    assert response.status_code == 422, response.text
    detail = response.json()["detail"]
    assert detail["code"] == "provider_check_failed"
    assert detail["message"] == "Groq API key was not saved. Groq refused the API key."
    assert BAD_KEY not in response.text
    assert checks.calls == [("groq", BAD_KEY, "openai/gpt-oss-120b")]
    items = _by_key((await client.get("/api/admin/settings")).json())
    assert items["llm.groq.api_key"]["mask"] == "gsk_...ghij"


async def test_a_valid_key_is_used_by_the_next_question_without_a_restart(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch, target_database: dict[str, Any]
) -> None:
    used: list[str] = []

    async def write_sql(self: groq_module.GroqProvider, question: str, schema: str) -> SqlAnswer:
        used.append(self._api_key.get_secret_value())
        return SqlAnswer(sql="select 1 as one", explanation="One.")

    monkeypatch.setattr(groq_module.GroqProvider, "write_sql", write_sql)
    await store("llm.provider", "groq")
    await store("llm.fallback_provider", "")
    await store("llm.groq.api_key", OLD_KEY)
    connection_id = await add_connection({"name": "Sample", "is_sample": True, **target_database})
    ask = {"connection_id": connection_id, "question": "How many?"}
    assert (await client.post("/api/questions", json=ask)).status_code == 200

    response = await client.put("/api/admin/settings/llm.groq.api_key", json={"value": NEW_KEY})
    assert response.status_code == 200, response.text
    assert NEW_KEY not in response.text
    assert (response.json()["mask"], response.json()["source"]) == ("gsk_...tsrq", "database")
    assert (await client.post("/api/questions", json=ask)).status_code == 200
    assert used == [OLD_KEY, NEW_KEY]


async def test_row_limit_caps_queries_and_a_reset_returns_to_env(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch, target_database: dict[str, Any]
) -> None:
    env(monkeypatch, query_row_limit=7)
    connection_id = await add_connection({"name": "Sales", **target_database})

    async def rows() -> int:
        response = await client.post(
            f"/api/connections/{connection_id}/query", json={"sql": TEN_ROWS}
        )
        assert response.status_code == 200, response.text
        return len(response.json()["rows"])

    saved = await client.put("/api/admin/settings/query.row_limit", json={"value": 5})
    assert (saved.status_code, saved.json()["value"], saved.json()["source"]) == (
        200,
        5,
        "database",
    )
    assert await rows() == 5

    reset = await client.delete("/api/admin/settings/query.row_limit")
    assert (reset.status_code, reset.json()["value"], reset.json()["source"]) == (200, 7, "env")
    assert await rows() == 7


@pytest.mark.parametrize("value", [0, 100_001, "many"])
async def test_a_row_limit_outside_the_range_is_refused_with_the_range(
    client: AsyncClient, value: object
) -> None:
    response = await client.put("/api/admin/settings/query.row_limit", json={"value": value})
    assert response.status_code == 422, response.text
    detail = response.json()["detail"]
    assert detail["code"] == "setting_invalid"
    assert detail["message"] == (
        "query.row_limit was not saved: it must be a whole number from 1 to 100,000."
    )
    assert await _stored("query.row_limit") == []


async def test_an_unknown_key_is_404(client: AsyncClient) -> None:
    for response in (
        await client.put("/api/admin/settings/llm.nope", json={"value": "x"}),
        await client.delete("/api/admin/settings/llm.nope"),
    ):
        assert response.status_code == 404, response.text
        assert response.json()["detail"]["code"] == "setting_unknown"


async def test_testing_ai_models_checks_each_provider_and_saves_nothing(
    client: AsyncClient, checks: Checks
) -> None:
    await store("llm.provider", "groq")
    await store("llm.fallback_provider", "gemini")
    await store("llm.groq.api_key", OLD_KEY)
    body = {
        "group": "ai",
        "values": {
            "llm.gemini.api_key": BAD_KEY,
            "llm.gemini.model": "gemini-x",
            "llm.groq.api_key": "",
        },
    }
    response = await client.post("/api/admin/settings/test", json=body)
    assert response.status_code == 200, response.text
    assert BAD_KEY not in response.text
    assert response.json() == {
        "ok": False,
        "checks": [
            {
                "label": "Groq",
                "ok": True,
                "message": "Groq accepted the key and the model openai/gpt-oss-120b.",
            },
            {"label": "Gemini", "ok": False, "message": "Gemini refused the API key."},
        ],
    }
    # The empty Groq key was checked with the stored one.
    assert checks.calls == [
        ("groq", OLD_KEY, "openai/gpt-oss-120b"),
        ("gemini", BAD_KEY, "gemini-x"),
    ]
    assert await _stored("llm.gemini.api_key") == []
    assert await _stored("llm.gemini.model") == []


async def test_testing_with_the_fake_provider_calls_nothing(
    client: AsyncClient, checks: Checks
) -> None:
    body = {"group": "ai", "values": {"llm.provider": "fake", "llm.fallback_provider": ""}}
    response = await client.post("/api/admin/settings/test", json=body)
    assert response.json()["ok"] is True, response.text
    assert checks.calls == []


async def test_testing_query_limits_checks_bounds_only(client: AsyncClient, checks: Checks) -> None:
    good = {"group": "query", "values": {"query.row_limit": 20, "query.timeout_ms": 5000}}
    response = await client.post("/api/admin/settings/test", json=good)
    assert response.json()["ok"] is True, response.text

    bad = {"group": "query", "values": {"query.row_limit": 0}}
    response = await client.post("/api/admin/settings/test", json=bad)
    assert response.json() == {
        "ok": False,
        "checks": [
            {
                "label": "Row limit",
                "ok": False,
                "message": "It must be a whole number from 1 to 100,000.",
            }
        ],
    }
    assert checks.calls == []
    assert await _stored("query.row_limit") == []

    other_group = {"group": "query", "values": {"llm.tier": "paid"}}
    response = await client.post("/api/admin/settings/test", json=other_group)
    assert response.json()["detail"]["code"] == "setting_invalid"


@pytest.mark.parametrize(
    ("key", "value", "checked"),
    [
        ("llm.groq.model", "llama-x", [("groq", OLD_KEY, "llama-x")]),
        ("llm.fallback_provider", "groq", [("groq", OLD_KEY, "openai/gpt-oss-120b")]),
        ("llm.tier", "paid", []),
        ("query.timeout_ms", 5000, []),
    ],
)
async def test_a_save_checks_only_the_provider_it_reaches(
    client: AsyncClient, checks: Checks, key: str, value: object, checked: list[Any]
) -> None:
    await store("llm.groq.api_key", OLD_KEY)
    await store("llm.provider", "fake")
    response = await client.put(f"/api/admin/settings/{key}", json={"value": value})
    assert response.status_code == 200, response.text
    assert checks.calls == checked


async def test_fake_is_neither_offered_nor_accepted_in_production(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    items = _by_key((await client.get("/api/admin/settings")).json())
    assert "fake" in items["llm.provider"]["choices"]

    monkeypatch.setattr(get_settings(), "app_env", "production")
    items = _by_key((await client.get("/api/admin/settings")).json())
    assert items["llm.provider"]["choices"] == ["groq", "gemini"]
    assert items["llm.fallback_provider"]["choices"] == ["", "groq", "gemini"]
    response = await client.put("/api/admin/settings/llm.provider", json={"value": "fake"})
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "setting_invalid"


async def test_no_secret_reaches_responses_logs_or_the_audit(
    client: AsyncClient, caplog: pytest.LogCaptureFixture
) -> None:
    texts: list[str] = []
    url = "/api/admin/settings/llm.gemini.api_key"
    with caplog.at_level(logging.DEBUG):
        for value in (NEW_KEY, BAD_KEY):
            texts.append((await client.put(url, json={"value": value})).text)
        texts.append(
            (
                await client.post(
                    "/api/admin/settings/test",
                    json={"group": "ai", "values": {"llm.groq.api_key": BAD_KEY}},
                )
            ).text
        )
        texts.append((await client.get("/api/admin/settings")).text)
        texts.append((await client.delete(url)).text)
    async with get_engine().connect() as conn:
        audit = [str(row) for row in await conn.execute(text("SELECT * FROM settings_audit"))]
    for secret in (NEW_KEY, BAD_KEY):
        assert all(secret not in t for t in [*texts, caplog.text, *audit])


async def test_builders_and_viewers_are_refused_and_signed_out_is_401(
    client_as: ClientAs, anon_client: AsyncClient
) -> None:
    calls = [
        ("GET", "/api/admin/settings", None),
        ("PUT", "/api/admin/settings/query.row_limit", {"value": 5}),
        ("DELETE", "/api/admin/settings/query.row_limit", None),
        ("POST", "/api/admin/settings/test", {"group": "query", "values": {}}),
    ]
    for role in ("builder", "viewer"):
        async with client_as(role) as other:
            for method, url, body in calls:
                response = await other.request(method, url, json=body)
                assert response.status_code == 403, (role, method, url)
                assert "manage settings" in response.json()["detail"]["message"]
    for method, url, body in calls:
        response = await anon_client.request(method, url, json=body)
        assert response.status_code == 401, (method, url)
    assert await _stored("query.row_limit") == []
