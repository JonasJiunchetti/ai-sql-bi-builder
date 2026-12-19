"""The fake provider: canned answers must stay valid for the app's own checks."""

import re

import pytest

from bibuilder.core.config import get_settings
from bibuilder.modules.charts import SPEC_JSON_SCHEMA, check
from bibuilder.modules.llm import InvalidAnswer, ProviderChain, SqlAnswer, get_chain
from bibuilder.modules.llm._fake import CANNED_ANSWERS, FakeProvider
from bibuilder.modules.sqlguard import guard

REVENUE_QUESTION = "What is the total revenue by product type?"


class Column:
    def __init__(self, name: str, kind: str) -> None:
        self.name = name
        self.kind = kind


def _columns_of(sql: str, chart: dict[str, object]) -> list[Column]:
    # Stand-in for a result: the chart's own columns, x as text and y as numbers.
    assert re.match(r"(?is)^\s*select\b", sql)
    x = [Column(str(chart["x"]), "text")] if chart["x"] else []
    return x + [Column(str(name), "number") for name in chart["y"]]  # type: ignore[attr-defined]


@pytest.mark.parametrize("question", sorted(CANNED_ANSWERS))
async def test_every_canned_answer_is_valid(question: str) -> None:
    answer = await FakeProvider().write_sql(question, "schema")

    assert SqlAnswer.model_validate(answer.model_dump()) == answer
    assert answer.sql is not None
    guard(answer.sql, row_cap=1000)

    assert isinstance(answer.chart, dict)
    assert set(answer.chart) == set(SPEC_JSON_SCHEMA["required"])
    columns = _columns_of(answer.sql, answer.chart)
    rows: list[list[int | float | bool | str | None]] = [
        [*(["a"] if answer.chart["x"] else []), 1.0]
    ]
    checked = check(answer.chart, columns, rows)
    assert checked.note is None
    assert checked.chart is not None


async def test_the_revenue_question_groups_by_product_type_in_a_bar_chart() -> None:
    answer = await FakeProvider().write_sql(REVENUE_QUESTION, "")
    assert answer.sql is not None
    assert "supply_chain_products" in answer.sql and "GROUP BY product_type" in answer.sql
    assert answer.chart["type"] == "bar"


@pytest.mark.parametrize(
    "variant", ["  WHAT IS THE TOTAL REVENUE BY PRODUCT TYPE?\n", REVENUE_QUESTION]
)
async def test_matching_ignores_case_and_surrounding_whitespace(variant: str) -> None:
    expected = await FakeProvider().write_sql(REVENUE_QUESTION, "")
    assert await FakeProvider().write_sql(variant, "") == expected


async def test_an_unknown_question_is_an_invalid_answer() -> None:
    with pytest.raises(InvalidAnswer, match="Fake"):
        await FakeProvider().write_sql("Who is the best customer?", "")


async def test_answers_are_not_shared_between_calls() -> None:
    first = await FakeProvider().write_sql(REVENUE_QUESTION, "")
    assert isinstance(first.chart, dict)
    first.chart["title"] = "changed"
    assert (await FakeProvider().write_sql(REVENUE_QUESTION, "")).chart["title"] != "changed"


def test_a_fake_main_provider_has_no_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "llm_provider", "fake")
    monkeypatch.setattr(settings, "llm_fallback_provider", "gemini")
    chain = get_chain()
    assert isinstance(chain, ProviderChain)
    assert chain._fallback is None
    assert isinstance(chain._main, FakeProvider)
