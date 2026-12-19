"""A provider with fixed answers, for e2e tests and CI. No network, no key, no AI."""

from typing import Any

from bibuilder.modules.llm._types import SqlAnswer, invalid_answer

NAME = "Fake"
MODEL = "fake"

_BY_PRODUCT_TYPE_CHART: dict[str, Any] = {
    "type": "bar",
    "x": "product_type",
    "y": ["total_revenue"],
    "series": None,
    "title": "Total revenue by product type",
}

# Keys are the question, trimmed and lowercased.
CANNED_ANSWERS: dict[str, SqlAnswer] = {
    "what is the total revenue by product type?": SqlAnswer(
        sql=(
            "SELECT product_type, SUM(revenue_generated) AS total_revenue "
            "FROM supply_chain_products GROUP BY product_type ORDER BY product_type"
        ),
        explanation="Adds up the revenue of every product and groups it by product type.",
        chart=_BY_PRODUCT_TYPE_CHART,
    ),
    "how many products are there?": SqlAnswer(
        sql="SELECT COUNT(*) AS products FROM supply_chain_products",
        explanation="Counts the rows of the products table.",
        chart={
            "type": "kpi",
            "x": None,
            "y": ["products"],
            "series": None,
            "title": "Number of products",
        },
    ),
}


class FakeProvider:
    name = NAME
    model = MODEL

    async def write_sql(self, question: str, schema: str) -> SqlAnswer:
        answer = CANNED_ANSWERS.get(question.strip().lower())
        if answer is None:
            raise invalid_answer(NAME)
        return answer.model_copy(deep=True)
