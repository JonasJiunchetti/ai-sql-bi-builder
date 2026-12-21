"""The whole flow with a fake provider."""

from collections.abc import AsyncIterator, Iterator
from typing import Any

import psycopg
import pytest
from httpx import AsyncClient, Response

from bibuilder.core.config import get_settings
from bibuilder.main import create_app
from bibuilder.modules.llm import SqlAnswer
from bibuilder.modules.questions import _schema_text
from bibuilder.modules.settings import current_runtime
from tests.auth import add_connection, add_user, signed_in_client
from tests.runtime import fixed_runtime

pytestmark = pytest.mark.usefixtures("no_connections", "encryption_key")

Details = dict[str, Any]


class FakeProvider:
    name = "Fake"
    model = "fake-1"

    def __init__(self) -> None:
        self.sql: str | None = "select name from customers order by id"
        self.chart: object = None
        self.calls: list[tuple[str, str]] = []

    async def write_sql(self, question: str, schema: str) -> SqlAnswer:
        self.calls.append((question, schema))
        return SqlAnswer(sql=self.sql, explanation="Lists the names.", chart=self.chart)


@pytest.fixture
def fake() -> FakeProvider:
    return FakeProvider()


@pytest.fixture
def runtime_values() -> dict[str, Any]:
    """The runtime settings `asking` routes see; a test may change them between requests."""
    return {}


@pytest.fixture
async def asking(
    fake: FakeProvider, runtime_values: dict[str, Any], no_connections: None
) -> AsyncIterator[AsyncClient]:
    app = create_app()
    app.dependency_overrides[current_runtime] = fixed_runtime(fake, runtime_values)
    async with signed_in_client(app, await add_user("builder")) as client:
        yield client


async def _connect(details: Details, *, is_sample: bool) -> int:
    return await add_connection({"name": "Sales", "is_sample": is_sample, **details})


async def _ask(client: AsyncClient, connection_id: int, question: str = "Who buys?") -> Response:
    return await client.post(
        "/api/questions", json={"connection_id": connection_id, "question": question}
    )


async def test_answers_with_sql_explanation_model_and_result(
    asking: AsyncClient, target_database: Details, fake: FakeProvider
) -> None:
    response = await _ask(asking, await _connect(target_database, is_sample=True))

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["sql"] == fake.sql
    assert (body["explanation"], body["provider"], body["model"]) == (
        "Lists the names.",
        "Fake",
        "fake-1",
    )
    assert body["result"]["rows"] == [["Ana"], [""], ["Caio 100%"]]
    assert body["error"] is None


async def test_the_provider_gets_the_schema_but_no_rows(
    asking: AsyncClient, target_database: Details, fake: FakeProvider
) -> None:
    await _ask(asking, await _connect(target_database, is_sample=True), "  Who buys?  ")
    [(question, schema)] = fake.calls
    assert question == "Who buys?"
    assert "customers -- People who buy" in schema
    assert "Ana" not in schema and "Caio" not in schema
    # Columns and tables that the role cannot read stay out.
    assert "secret" not in schema and "salaries" not in schema


async def test_free_tier_refuses_other_databases_before_calling_a_provider(
    asking: AsyncClient,
    target_database: Details,
    fake: FakeProvider,
    runtime_values: dict[str, Any],
) -> None:
    connection_id = await _connect(target_database, is_sample=False)
    runtime_values["llm_tier"] = "free"
    response = await _ask(asking, connection_id)
    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "sample_data_only"
    assert fake.calls == []

    assert "Settings page" in response.json()["detail"]["message"]
    runtime_values["llm_tier"] = "paid"
    assert (await _ask(asking, connection_id)).status_code == 200


async def test_when_the_data_cannot_answer_nothing_runs(
    asking: AsyncClient, target_database: Details, fake: FakeProvider
) -> None:
    fake.sql = None
    body = (await _ask(asking, await _connect(target_database, is_sample=True))).json()
    assert (body["sql"], body["result"], body["error"]) == (None, None, None)
    assert body["explanation"]


@pytest.mark.parametrize(
    ("sql", "code"),
    [
        ("delete from customers", "sql_rejected"),
        ("select 1; select 2", "sql_rejected"),
        ("select nothing from customers", "query_failed"),
    ],
)
async def test_rejected_or_failed_sql_comes_back_with_the_reason(
    asking: AsyncClient, target_database: Details, fake: FakeProvider, sql: str, code: str
) -> None:
    fake.sql = sql
    response = await _ask(asking, await _connect(target_database, is_sample=True))
    body = response.json()
    assert response.status_code == 200
    assert (body["sql"], body["result"], body["error"]["code"]) == (sql, None, code)
    assert body["error"]["message"]


async def test_a_schema_too_large_is_refused_before_calling_a_provider(
    asking: AsyncClient,
    target_database: Details,
    fake: FakeProvider,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(_schema_text, "MAX_SCHEMA_BYTES", 50)
    response = await _ask(asking, await _connect(target_database, is_sample=True))
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "schema_too_large"
    assert fake.calls == []


async def test_without_a_key_asking_names_the_variable(
    client: AsyncClient, target_database: Details, monkeypatch: pytest.MonkeyPatch
) -> None:
    for name in ("groq_api_key", "gemini_api_key"):
        monkeypatch.setattr(get_settings(), name, type(get_settings().groq_api_key)(""))
    assert (await client.get("/api/health")).status_code == 200
    response = await _ask(client, await _connect(target_database, is_sample=True))
    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "llm_not_configured"
    assert "GROQ_API_KEY" in response.json()["detail"]["message"]


@pytest.mark.parametrize("question", ["", "   ", "x" * 1001])
async def test_question_length(asking: AsyncClient, question: str) -> None:
    assert (await _ask(asking, 1, question)).status_code == 422


async def test_unknown_connection(asking: AsyncClient) -> None:
    assert (await _ask(asking, 999_999)).status_code == 404


BY_TYPE_SQL = "select * from (values ('A', 10.5), ('B', 20)) as t(product_type, revenue)"
BAR = {"type": "bar", "x": "product_type", "y": ["revenue"], "series": None, "title": "Revenue"}


async def test_a_fitting_chart_comes_with_the_result(
    asking: AsyncClient, target_database: Details, fake: FakeProvider
) -> None:
    fake.sql, fake.chart = BY_TYPE_SQL, BAR
    body = (await _ask(asking, await _connect(target_database, is_sample=True))).json()
    assert body["result"]["rows"] == [["A", "10.5"], ["B", "20"]]
    assert (body["chart"], body["chart_note"]) == (BAR, None)


@pytest.mark.parametrize(
    ("chart", "note"),
    [
        (None, "No chart fits"),
        (BAR | {"x": "missing"}, "does not match"),
        (BAR | {"y": ["product_type"]}, "does not match"),
        ("bar", "does not match"),
    ],
)
async def test_without_a_fitting_chart_the_table_comes_with_a_note(
    asking: AsyncClient, target_database: Details, fake: FakeProvider, chart: object, note: str
) -> None:
    fake.sql, fake.chart = BY_TYPE_SQL, chart
    response = await _ask(asking, await _connect(target_database, is_sample=True))
    body = response.json()
    assert response.status_code == 200
    assert body["result"]["rows"] and body["chart"] is None
    assert note in body["chart_note"]


async def test_no_chart_and_no_note_when_nothing_ran(
    asking: AsyncClient, target_database: Details, fake: FakeProvider
) -> None:
    fake.sql, fake.chart = "select nothing from customers", BAR
    body = (await _ask(asking, await _connect(target_database, is_sample=True))).json()
    assert body["error"]["code"] == "query_failed"
    assert (body["chart"], body["chart_note"]) == (None, None)


@pytest.fixture
def products_table(target_database: Details) -> Iterator[None]:
    """The sample table, minimal, in the shared target database for this test only."""
    dsn = get_settings().database_url(target_database["database"])
    dsn = dsn.replace("postgresql+psycopg", "postgresql")
    with psycopg.connect(dsn, autocommit=True) as conn:
        conn.execute(
            "CREATE TABLE supply_chain_products (sku text PRIMARY KEY, product_type text NOT NULL, "
            "revenue_generated numeric NOT NULL)"
        )
        conn.execute(
            "INSERT INTO supply_chain_products VALUES ('A1', 'skincare', 100.50), "
            "('A2', 'skincare', 200), ('B1', 'cosmetics', 50), ('C1', 'haircare', 75)"
        )
        conn.execute("GRANT SELECT ON supply_chain_products TO bibuilder_test_reader")
        try:
            yield
        finally:
            conn.execute("DROP TABLE supply_chain_products")


async def test_the_fake_provider_answers_the_revenue_question_end_to_end(
    products_table: None, target_database: Details, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "llm_provider", "fake")
    monkeypatch.setattr(settings, "llm_fallback_provider", "")
    async with signed_in_client(create_app(), await add_user("builder")) as client:
        connection_id = await _connect(target_database, is_sample=True)
        response = await _ask(client, connection_id, "What is the total revenue by product type?")

    assert response.status_code == 200, response.text
    body = response.json()
    assert (body["provider"], body["model"], body["error"]) == ("Fake", "fake", None)
    assert body["result"]["rows"] == [
        ["cosmetics", "50"],
        ["haircare", "75"],
        ["skincare", "300.50"],
    ]
    assert body["chart"]["type"] == "bar"
